from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .db import LoginSession, User, utcnow
from .security import hash_token

COOKIE = "pt_session"


def get_db(request: Request):
    with request.app.state.sessions() as db:
        yield db


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    row = db.get(LoginSession, hash_token(token)) if token else None
    if row is None or row.expires_at < utcnow():
        raise HTTPException(401, "Please sign in.")
    return db.get(User, row.user_id)
