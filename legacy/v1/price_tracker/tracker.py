"""Core actions: add a product, check prices, decide when to alert."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

from .alerts import send_drop_alert
from .config import Settings
from .db import Database
from .money import format_price
from .scraper import Fetcher, ScrapeError, parse_product

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CheckResult:
    product_id: int
    name: str
    price_cents: int | None = None
    currency: str = ""
    alert: str = ""  # '', 'sent', 'logged' or 'failed'
    error: str = ""


def should_alert(price: int, target: int | None, reference: int | None) -> bool:
    """With a target: alert once at or below it, and again only if it falls further.
    Without a target: alert on any fall below the reference price.
    """
    if target is not None:
        return price <= target and (reference is None or price < reference)
    return reference is not None and price < reference


class Tracker:
    def __init__(self, settings: Settings, db: Database | None = None, fetcher: Fetcher | None = None):
        self.settings = settings
        self.db = db or Database(settings.db_path)
        self.fetcher = fetcher or Fetcher(settings.request_delay_seconds)
        # Stops the scheduler and a "check now" click from sending the same alert twice.
        self._lock = threading.Lock()

    def add(self, url: str, selector: str = "", target_cents: int | None = None, name: str = "") -> int:
        url, selector = url.strip(), selector.strip()
        if self.db.product_by_url(url):
            raise ValueError("this URL is already being tracked")
        product = parse_product(self.fetcher.fetch(url), url, selector)
        product_id = self.db.add_product(
            url,
            name.strip() or product.name,
            selector,
            product.currency,
            product.price_cents,
            target_cents,
        )
        # Already at or below the target: say so now.
        if target_cents is not None and product.price_cents <= target_cents:
            # add_product has already saved this price to the history.
            self._apply(product_id, product.price_cents, product.currency, add_history=False)
        return product_id

    def check(self, product_id: int) -> CheckResult:
        row = self.db.product(product_id)
        if row is None:
            raise ValueError(f"no product with id {product_id}")
        try:
            product = parse_product(self.fetcher.fetch(row["url"]), row["url"], row["selector"])
        except ScrapeError as error:
            self.db.record_error(product_id, str(error))
            log.warning("Product %s (%s): %s", product_id, row["name"], error)
            return CheckResult(product_id, row["name"], error=str(error))
        alert = self._apply(product_id, product.price_cents, product.currency)
        log.info(
            "Product %s (%s): %s",
            product_id,
            row["name"],
            format_price(product.price_cents, product.currency),
        )
        return CheckResult(product_id, row["name"], product.price_cents, product.currency, alert)

    def check_all(self) -> list[CheckResult]:
        results = []
        for row in self.db.products():
            try:
                results.append(self.check(row["id"]))
            except Exception:  # one bad product must not stop the rest
                log.exception("Unexpected error while checking product %s", row["id"])
                results.append(CheckResult(row["id"], row["name"], error="unexpected error, see log"))
        return results

    def _apply(self, product_id: int, price: int, currency: str, add_history: bool = True) -> str:
        """Save a new price and send an alert if it qualifies."""
        with self._lock:
            row = self.db.product(product_id)
            if row is None:
                return ""
            target, reference = row["target_cents"], row["alert_ref_cents"]
            previous = row["last_price_cents"]
            if row["currency"] and currency and currency != row["currency"]:
                # Prices in different currencies cannot be compared.
                reference = None if target is not None else price
                previous = None
            currency = currency or row["currency"]

            status = ""
            if should_alert(price, target, reference):
                old = previous if previous is not None and previous > price else reference
                status = send_drop_alert(
                    self.settings, row["name"], row["url"], currency, old, price, target
                )
                self.db.record_alert(product_id, old, price, status)

            if status != "failed":  # after a failure, keep the reference so we retry
                if status:
                    reference = price
                elif target is not None:
                    if price > target:
                        reference = None  # re-arm for the next time it reaches the target
                else:
                    reference = price
            self.db.record_price(product_id, price, currency, reference, add_history)
            return status
