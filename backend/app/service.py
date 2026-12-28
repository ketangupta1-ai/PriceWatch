"""Tracking products and deciding when to alert."""

import logging
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from . import mail
from .config import Settings
from .db import Alert, PricePoint, Product, User, utcnow
from .money import format_price
from .scraper import Fetcher, ScrapeError, parse_product

log = logging.getLogger("app.service")


class ProductError(Exception):
    """A request that cannot be done; the message is shown to the user."""


def should_alert(price: int, target: int | None, reference: int | None) -> bool:
    """With a target: alert once at or below it, and again only if it falls further.
    Without a target: alert on any fall below the reference price.
    """
    if target is not None:
        return price <= target and (reference is None or price < reference)
    return reference is not None and price < reference


class TrackerService:
    def __init__(self, settings: Settings, sessions: sessionmaker, fetcher: Fetcher | None = None):
        self.settings = settings
        self.sessions = sessions
        self.fetcher = fetcher or Fetcher(
            settings.request_delay_seconds, allow_private=settings.allow_private_urls
        )

    def _next_check(self):
        return utcnow() + timedelta(minutes=self.settings.check_interval_minutes)

    def add(self, user_id: int, url: str, selector: str, target: int | None, name: str) -> int:
        url, selector = url.strip(), selector.strip()
        with self.sessions() as db:
            owned = select(func.count()).select_from(Product).where(Product.user_id == user_id)
            if db.scalar(owned) >= self.settings.max_products_per_user:
                raise ProductError(
                    f"you can track up to {self.settings.max_products_per_user} products"
                )
            if db.scalar(select(Product.id).where(Product.user_id == user_id, Product.url == url)):
                raise ProductError("you are already tracking this URL")
        # No database transaction is open while the page downloads.
        found = parse_product(self.fetcher.fetch(url), url, selector)
        product = Product(
            user_id=user_id,
            url=url,
            selector=selector,
            name=name.strip() or found.name,
            image_url=found.image_url,
            currency=found.currency,
            target_cents=target,
            alert_ref_cents=found.price_cents if target is None else None,
            last_price_cents=found.price_cents,
            next_check_at=self._next_check(),
            points=[PricePoint(price_cents=found.price_cents)],
        )
        try:
            with self.sessions.begin() as db:
                db.add(product)
        except IntegrityError as error:
            raise ProductError("you are already tracking this URL") from error
        if target is not None and found.price_cents <= target:
            self.apply_price(product.id, found.price_cents, found.currency, add_point=False)
        return product.id

    def check(self, product_id: int) -> str:
        """Fetch the current price. Returns the alert status, '' when none was due."""
        with self.sessions() as db:
            product = db.get(Product, product_id)
            if product is None:
                raise ProductError("product not found")
            if product.is_sample:
                raise ProductError("sample products cannot be checked")
            url, selector = product.url, product.selector
        try:
            found = parse_product(self.fetcher.fetch(url), url, selector)
        except ScrapeError as error:
            with self.sessions.begin() as db:
                db.execute(
                    update(Product).where(Product.id == product_id).values(
                        last_error=str(error)[:500],
                        last_checked_at=utcnow(),
                        next_check_at=self._next_check(),
                    )
                )
            raise
        return self.apply_price(product_id, found.price_cents, found.currency, found.image_url)

    def apply_price(
        self, product_id: int, price: int, currency: str, image_url: str = "", add_point: bool = True
    ) -> str:
        for _ in range(3):  # retry if another process changed the product meanwhile
            with self.sessions.begin() as db:
                product = db.get(Product, product_id)
                if product is None:
                    return ""
                user = db.get(User, product.user_id)
                target, reference = product.target_cents, product.alert_ref_cents
                previous = product.last_price_cents
                if product.currency and currency and currency != product.currency:
                    # Prices in different currencies cannot be compared.
                    reference = None if target is not None else price
                    previous = None
                currency = currency or product.currency

                due = should_alert(price, target, reference)
                # Only confirmed addresses get mail; keep the reference until then.
                sending = due and user.verified
                new_reference = reference
                if sending or (target is None and not due):
                    new_reference = price
                elif target is not None and price > target:
                    new_reference = None  # re-arm for the next time it reaches the target

                claimed = db.execute(
                    update(Product)
                    .where(Product.id == product_id, Product.version == product.version)
                    .values(
                        last_price_cents=price,
                        currency=currency,
                        image_url=image_url or product.image_url,
                        alert_ref_cents=new_reference,
                        last_checked_at=utcnow(),
                        next_check_at=self._next_check(),
                        last_error="",
                        version=product.version + 1,
                    )
                    .execution_options(synchronize_session=False)
                )
                if not claimed.rowcount:
                    continue
                if add_point and self._worth_saving(db, product_id, price):
                    db.add(PricePoint(product_id=product_id, price_cents=price))
                version = product.version + 1
                name, url, email = product.name, product.url, user.email

            if not sending:
                return ""
            old = previous if previous is not None and previous > price else reference
            status = self._send_alert(email, name, url, currency, old, price, target)
            with self.sessions.begin() as db:
                if status == "failed":  # restore the reference so the next check retries
                    db.execute(
                        update(Product)
                        .where(Product.id == product_id, Product.version == version)
                        .values(alert_ref_cents=reference)
                    )
                if db.get(Product, product_id):
                    db.add(Alert(product_id=product_id, old_cents=old, new_cents=price, status=status))
            return status
        log.warning("Product %s kept changing; price not saved", product_id)
        return ""

    @staticmethod
    def _worth_saving(db, product_id: int, price: int) -> bool:
        """Keep history small: save changes, plus one point a day while the price holds."""
        last = db.scalar(
            select(PricePoint)
            .where(PricePoint.product_id == product_id)
            .order_by(PricePoint.checked_at.desc(), PricePoint.id.desc())
            .limit(1)
        )
        return last is None or last.price_cents != price or utcnow() - last.checked_at >= timedelta(days=1)

    def _send_alert(self, to, name, url, currency, old, new, target) -> str:
        price = format_price(new, currency)
        lines = [name, "", f"Current price: {price}"]
        if old is not None and old > new:
            lines.append(f"Previous price: {format_price(old, currency)}")
            lines.append(
                f"You save: {format_price(old - new, currency)} ({(old - new) * 100 / old:.1f}%)"
            )
        if target is not None:
            lines.append(f"Your target: {format_price(target, currency)}")
        lines += ["", url]
        return mail.send(self.settings, to, f"Price drop: {name} is now {price}", "\n".join(lines))

    def run_due_checks(self, limit: int = 100) -> int:
        with self.sessions() as db:
            due = db.scalars(
                select(Product.id)
                .where(Product.next_check_at <= utcnow(), Product.is_sample.is_(False))
                .order_by(Product.next_check_at)
                .limit(limit)
            ).all()
        for product_id in due:
            try:
                self.check(product_id)
            except (ScrapeError, ProductError) as error:
                log.warning("Product %s: %s", product_id, error)
            except Exception:  # one bad product must not stop the rest
                log.exception("Unexpected error checking product %s", product_id)
        return len(due)
