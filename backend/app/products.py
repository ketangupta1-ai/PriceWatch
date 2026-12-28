"""Product, overview and alert endpoints. Every query is limited to the signed-in user."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .db import Alert, PricePoint, Product, User, utcnow
from .deps import current_user, get_db
from .money import parse_price
from .schemas import NewProduct, ProductChange
from .scraper import ScrapeError
from .service import ProductError

router = APIRouter(prefix="/api", tags=["products"])


def _target(text: str) -> int | None:
    if not text.strip():
        return None
    try:
        return parse_price(text)
    except ValueError:
        raise HTTPException(422, "Enter the target price as a number above zero.") from None


def _owned(db: Session, user: User, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.user_id != user.id:
        raise HTTPException(404, "Product not found.")
    return product


def _summary(product: Product, stats: dict) -> dict:
    current = product.last_price_cents
    found = stats.get(product.id) or {
        "first": current,
        "lowest": current,
        "highest": current,
        "trend": [current],
    }
    return {
        "id": product.id,
        "name": product.name,
        "url": product.url,
        "selector": product.selector,
        "image_url": product.image_url,
        "currency": product.currency,
        "price": current,
        "first_price": found["first"],
        "lowest": found["lowest"],
        "highest": found["highest"],
        "target": product.target_cents,
        "trend": found["trend"],
        "last_checked_at": product.last_checked_at,
        "last_error": product.last_error,
        "out_of_stock": product.out_of_stock,
        "confirming": product.pending_cents,
        "is_sample": product.is_sample,
    }


def _stats(db: Session, *filters) -> dict:
    """First, lowest, highest and recent prices, without loading whole histories."""
    by_product = {"partition_by": PricePoint.product_id}
    ranked = (
        select(
            PricePoint.product_id,
            PricePoint.price_cents,
            func.row_number()
            .over(order_by=(PricePoint.checked_at, PricePoint.id), **by_product)
            .label("oldest"),
            func.row_number()
            .over(order_by=(PricePoint.checked_at.desc(), PricePoint.id.desc()), **by_product)
            .label("newest"),
            func.min(PricePoint.price_cents).over(**by_product).label("lowest"),
            func.max(PricePoint.price_cents).over(**by_product).label("highest"),
        )
        .join(Product, Product.id == PricePoint.product_id)
        .where(*filters)
        .subquery()
    )
    rows = db.execute(
        select(ranked)
        .where(or_(ranked.c.newest <= 30, ranked.c.oldest == 1))
        .order_by(ranked.c.product_id, ranked.c.oldest)
    )
    stats: dict[int, dict] = {}
    for row in rows:
        found = stats.setdefault(row.product_id, {"lowest": row.lowest, "highest": row.highest, "trend": []})
        if row.oldest == 1:
            found["first"] = row.price_cents
        if row.newest <= 30:
            found["trend"].append(row.price_cents)
    return stats


def _alert(alert: Alert, product: Product) -> dict:
    return {
        "id": alert.id,
        "product_id": product.id,
        "name": product.name,
        "currency": product.currency,
        "old": alert.old_cents,
        "new": alert.new_cents,
        "status": alert.status,
        "created_at": alert.created_at,
    }


def _alerts(db: Session, user: User, *filters, limit: int = 50) -> list[dict]:
    rows = db.execute(
        select(Alert, Product)
        .join(Product, Product.id == Alert.product_id)
        .where(Product.user_id == user.id, *filters)
        .order_by(Alert.created_at.desc(), Alert.id.desc())
        .limit(limit)
    )
    return [_alert(alert, product) for alert, product in rows]


def _products(db: Session, user: User) -> list[Product]:
    query = (
        select(Product)
        .where(Product.user_id == user.id)
        .order_by(Product.created_at.desc(), Product.id.desc())
    )
    return list(db.scalars(query))


@router.get("/products")
def list_products(user: User = Depends(current_user), db: Session = Depends(get_db)):
    stats = _stats(db, Product.user_id == user.id)
    return [_summary(product, stats) for product in _products(db, user)]


@router.get("/overview")
def overview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    products = _products(db, user)
    stats = _stats(db, Product.user_id == user.id)
    savings: dict[str, int] = {}
    for product in products:
        first = stats.get(product.id, {}).get("first", product.last_price_cents)
        if first > product.last_price_cents:
            saved = first - product.last_price_cents
            savings[product.currency] = savings.get(product.currency, 0) + saved
    week = utcnow() - timedelta(days=7)
    this_week = db.scalar(
        select(func.count())
        .select_from(Alert)
        .join(Product, Product.id == Alert.product_id)
        .where(Product.user_id == user.id, Alert.created_at >= week)
    )
    return {
        "tracked": len(products),
        "at_target": sum(
            1
            for p in products
            if p.target_cents is not None and p.last_price_cents <= p.target_cents and not p.out_of_stock
        ),
        "alerts_this_week": this_week,
        "failing": sum(1 for p in products if p.last_error),
        "savings": [{"currency": c, "amount": a} for c, a in savings.items()],
        "recent_alerts": _alerts(db, user, limit=8),
    }


@router.post("/products", status_code=201)
def add_product(body: NewProduct, request: Request, user: User = Depends(current_user)):
    if not request.app.state.limiter.allow(f"add:{user.id}", 20, 600):
        raise HTTPException(429, "You are adding products too quickly. Wait a few minutes.")
    try:
        product_id = request.app.state.service.add(
            user.id, body.url, body.selector, _target(body.target), body.name
        )
    except (ProductError, ScrapeError) as error:
        raise HTTPException(422, str(error)) from error
    return {"id": product_id}


@router.get("/products/{product_id}")
def get_product(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    product = _owned(db, user, product_id)
    return _summary(product, _stats(db, Product.id == product_id)) | {
        "description": product.description,
        "history": [{"at": p.checked_at, "price": p.price_cents} for p in product.points[-2000:]],
        "alerts": _alerts(db, user, Product.id == product_id),
    }


@router.patch("/products/{product_id}")
def change_product(
    product_id: int,
    body: ProductChange,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    product = _owned(db, user, product_id)
    selector = body.selector.strip() if body.selector is not None else None
    if selector is not None and selector != product.selector:
        if product.is_sample:
            raise HTTPException(422, "sample products cannot be checked")
        if not request.app.state.limiter.allow(f"selector:{user.id}", 10, 600):
            raise HTTPException(429, "Too many changes. Wait a few minutes.")
        db.rollback()  # no transaction open while the page downloads
        try:
            request.app.state.service.change_selector(product_id, selector)
        except ScrapeError as error:
            raise HTTPException(422, str(error)) from error
        product = _owned(db, user, product_id)
        db.refresh(product)
    if body.name is not None:
        if not body.name.strip():
            raise HTTPException(422, "Enter a name.")
        product.name = body.name.strip()
    if body.target is not None:
        product.target_cents = _target(body.target)
        product.alert_ref_cents = None if product.target_cents is not None else product.last_price_cents
        product.version += 1
    db.commit()
    return {"ok": True}


@router.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, user, product_id))
    db.commit()


@router.post("/products/{product_id}/check")
def check_product(
    product_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    _owned(db, user, product_id)
    db.close()
    if not request.app.state.limiter.allow(f"check:{product_id}", 1, 30):
        raise HTTPException(429, "Just checked. Wait 30 seconds.")
    try:
        status = request.app.state.service.check(product_id)
    except (ProductError, ScrapeError) as error:
        raise HTTPException(422, str(error)) from error
    return {"alert": status}
