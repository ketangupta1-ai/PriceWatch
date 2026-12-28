"""Accounts: register, sign in, confirm email, reset password."""

from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import mail
from .db import EmailToken, LoginSession, User, utcnow
from .deps import COOKIE, current_user, get_db
from .schemas import Credentials, EmailOnly, PasswordReset, Registration, TokenOnly
from .security import DUMMY_HASH, hash_password, hash_token, new_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
SESSION_DAYS = 14


def _limit(request: Request, key: str, limit: int, seconds: int) -> None:
    client = request.client.host if request.client else "unknown"
    if not request.app.state.limiter.allow(f"{key}:{client}", limit, seconds):
        raise HTTPException(429, "Too many attempts. Try again later.")


def _public(user: User, request: Request) -> dict:
    return {
        "email": user.email,
        "verified": user.verified,
        "email_configured": request.app.state.settings.email_configured,
    }


def _start_session(db: Session, response: Response, request: Request, user: User) -> None:
    token, digest = new_token()
    expires = utcnow() + timedelta(days=SESSION_DAYS)
    db.add(LoginSession(token_hash=digest, user_id=user.id, expires_at=expires))
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.app_url.startswith("https://"),
    )


def _email_link(db, request, tasks: BackgroundTasks, user: User, purpose: str) -> None:
    settings = request.app.state.settings
    token, digest = new_token()
    db.execute(delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose))
    hours = 24 if purpose == "verify" else 1
    db.add(
        EmailToken(
            token_hash=digest, user_id=user.id, purpose=purpose, expires_at=utcnow() + timedelta(hours=hours)
        )
    )
    subject = "Confirm your email" if purpose == "verify" else "Reset your password"
    link = f"{settings.app_url.rstrip('/')}/{purpose}?token={token}"
    body = f"{subject} for Price Tracker:\n\n{link}\n\nThe link works for {hours} hour(s)."
    tasks.add_task(mail.send, settings, user.email, subject, body)


def _use_token(db: Session, token: str, purpose: str) -> User:
    row = db.get(EmailToken, hash_token(token))
    if row is None or row.purpose != purpose or row.expires_at < utcnow():
        raise HTTPException(400, "This link is invalid or has expired.")
    user = db.get(User, row.user_id)
    db.delete(row)
    return user


@router.post("/register", status_code=201)
def register(
    body: Registration,
    request: Request,
    response: Response,
    tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    if not request.app.state.settings.allow_registration:
        raise HTTPException(403, "Registration is closed.")
    _limit(request, "register", 10, 3600)
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists.") from None
    _email_link(db, request, tasks, user, "verify")
    _start_session(db, response, request, user)
    db.commit()
    return _public(user, request)


@router.post("/login")
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    _limit(request, f"login:{email}", 8, 900)
    user = db.scalar(select(User).where(User.email == email))
    valid = verify_password(user.password_hash if user else DUMMY_HASH, body.password)
    if not user or not valid:
        raise HTTPException(401, "Wrong email or password.")
    _start_session(db, response, request, user)
    db.commit()
    return _public(user, request)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE, "")
    db.execute(delete(LoginSession).where(LoginSession.token_hash == hash_token(token)))
    db.commit()
    response.delete_cookie(COOKIE)


@router.get("/me")
def me(request: Request, user: User = Depends(current_user)):
    return _public(user, request)


@router.post("/verify")
def verify(body: TokenOnly, db: Session = Depends(get_db)):
    _use_token(db, body.token, "verify").verified = True
    db.commit()
    return {"ok": True}


@router.post("/resend")
def resend(
    request: Request,
    tasks: BackgroundTasks,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    _limit(request, f"resend:{user.id}", 3, 3600)
    if not user.verified:
        _email_link(db, request, tasks, user, "verify")
        db.commit()
    return {"ok": True}


@router.post("/forgot")
def forgot(body: EmailOnly, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    _limit(request, "forgot", 5, 3600)
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user:
        _email_link(db, request, tasks, user, "reset")
        db.commit()
    return {"ok": True}  # same answer either way


@router.post("/reset")
def reset(body: PasswordReset, db: Session = Depends(get_db)):
    user = _use_token(db, body.token, "reset")
    user.password_hash = hash_password(body.password)
    user.verified = True  # they received the mail, so the address is theirs
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.commit()
    return {"ok": True}
