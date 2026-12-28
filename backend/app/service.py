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

BIG_DROP = 0.4  # a fall larger than this is read twice before it is believed
CONFIRM_AFTER = timedelta(minutes=5)
MAX_BACKOFF = timedelta(hours=24)
FAILURES_BEFORE_MAIL = 5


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
                raise ProductError(f"you can track up to {self.settings.max_products_per_user} products")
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
            description=found.description,
            currency=found.currency,
            target_cents=target,
            out_of_stock=not found.in_stock,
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
            self.apply_price(
                product.id, found.price_cents, found.currency, add_point=False, in_stock=found.in_stock
            )
        return product.id

    def check(self, product_id: int) -> str:
        """Fetch the current price.

        Returns the alert status, 'confirming' or 'out_of_stock', or '' when there is nothing to say.
        """
        with self.sessions() as db:
            product = db.get(Product, product_id)
            if product is None:
                raise ProductError("product not found")
            if product.is_sample:
                raise ProductError("sample products cannot be checked")
            url, selector = product.url, product.selector
        try:
            found = parse_product(self.fetcher.fetch(url), url, selector)
            return self.apply_price(
                product_id,
                found.price_cents,
                found.currency,
                found.image_url,
                in_stock=found.in_stock,
                description=found.description,
            )
        except ScrapeError as error:
            self._record_failure(product_id, str(error))
            raise
        except Exception as error:  # must still be rescheduled, or it stays due every minute
            log.exception("Unexpected error checking product %s", product_id)
            message = "something went wrong while reading this page"
            self._record_failure(product_id, message)
            raise ScrapeError(message) from error

    def _record_failure(self, product_id: int, message: str) -> None:
        """Wait longer after each failure in a row, and tell the owner once."""
        with self.sessions.begin() as db:
            product = db.get(Product, product_id)
            if product is None:
                return
            product.fail_count += 1
            interval = timedelta(minutes=self.settings.check_interval_minutes)
            wait = min(interval * 2 ** min(product.fail_count - 1, 10), max(MAX_BACKOFF, interval))
            product.last_error = message[:500]
            product.last_checked_at = utcnow()
            product.next_check_at = utcnow() + wait
            user = db.get(User, product.user_id)
            tell = product.fail_count >= FAILURES_BEFORE_MAIL and not product.failure_mailed and user.verified
            name, url, email = product.name, product.url, user.email
        if not tell:
            return
        body = "\n".join(
            [
                name,
                "",
                f"We could not read the price {FAILURES_BEFORE_MAIL} times in a row.",
                f"Reason: {message}",
                "",
                "We will keep trying, less often. Open the page to see if it has moved:",
                url,
            ]
        )
        if mail.send(self.settings, email, f"Cannot check the price: {name}", body) != "failed":
            with self.sessions.begin() as db:
                db.execute(update(Product).where(Product.id == product_id).values(failure_mailed=True))

    def apply_price(
        self,
        product_id: int,
        price: int,
        currency: str,
        image_url: str = "",
        add_point: bool = True,
        in_stock: bool = True,
        description: str = "",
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

                healthy = {
                    "currency": currency,
                    "image_url": image_url or product.image_url,
                    "description": description or product.description,
                    "last_checked_at": utcnow(),
                    "next_check_at": self._next_check(),
                    "last_error": "",
                    "fail_count": 0,
                    "failure_mailed": False,
                    "out_of_stock": not in_stock,
                    "version": product.version + 1,
                }
                # Keep the last price that could be bought: no alert, no history point.
                held = None if in_stock else "out_of_stock"
                if (
                    in_stock
                    and previous
                    and price < previous * (1 - BIG_DROP)
                    and price != product.pending_cents
                ):
                    held = "confirming"
                    healthy["next_check_at"] = utcnow() + CONFIRM_AFTER
                if held:
                    healthy["pending_cents"] = price if held == "confirming" else None
                    claimed = db.execute(
                        update(Product)
                        .where(Product.id == product_id, Product.version == product.version)
                        .values(**healthy)
                        .execution_options(synchronize_session=False)
                    )
                    if not claimed.rowcount:
                        continue
                    return held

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
                        alert_ref_cents=new_reference,
                        pending_cents=None,
                        **healthy,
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
            lines.append(f"You save: {format_price(old - new, currency)} ({(old - new) * 100 / old:.1f}%)")
        if target is not None:
            lines.append(f"Your target: {format_price(target, currency)}")
        lines += ["", url]
        return mail.send(self.settings, to, f"Price drop: {name} is now {price}", "\n".join(lines))

    def change_selector(self, product_id: int, selector: str) -> None:
        """Read the page with the new selector first, so a bad one is never saved."""
        with self.sessions() as db:
            product = db.get(Product, product_id)
            url = product.url
        found = parse_product(self.fetcher.fetch(url), url, selector)
        with self.sessions.begin() as db:
            product = db.get(Product, product_id)
            product.selector = selector
            product.last_price_cents = found.price_cents
            product.currency = found.currency or product.currency
            product.image_url = found.image_url or product.image_url
            product.description = found.description or product.description
            product.out_of_stock = not found.in_stock
            if product.target_cents is None:
                product.alert_ref_cents = found.price_cents
            product.pending_cents = None
            product.last_error, product.fail_count, product.failure_mailed = "", 0, False
            product.last_checked_at, product.next_check_at = utcnow(), self._next_check()
            product.version += 1
            if found.in_stock and self._worth_saving(db, product_id, found.price_cents):
                db.add(PricePoint(product_id=product_id, price_cents=found.price_cents))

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
