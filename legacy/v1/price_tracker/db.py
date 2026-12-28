"""SQLite storage."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    url              TEXT NOT NULL UNIQUE,
    name             TEXT NOT NULL,
    selector         TEXT NOT NULL DEFAULT '',
    currency         TEXT NOT NULL DEFAULT '',
    target_cents     INTEGER,
    -- With a target: price of the last alert. Without: price a drop is measured from.
    alert_ref_cents  INTEGER,
    last_price_cents INTEGER,
    last_checked_at  TEXT,
    last_error       TEXT NOT NULL DEFAULT '',
    created_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS price_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    price_cents INTEGER NOT NULL,
    checked_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_product ON price_history(product_id, id);
CREATE TABLE IF NOT EXISTS alerts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    old_cents  INTEGER,
    new_cents  INTEGER NOT NULL,
    status     TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:  # commit on success, roll back on error
                yield conn
        finally:
            conn.close()

    def _all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self.connect() as conn:
            return conn.execute(sql, params).fetchall()

    def products(self) -> list[sqlite3.Row]:
        return self._all("SELECT * FROM products ORDER BY id")

    def product(self, product_id: int) -> sqlite3.Row | None:
        rows = self._all("SELECT * FROM products WHERE id = ?", (product_id,))
        return rows[0] if rows else None

    def product_by_url(self, url: str) -> sqlite3.Row | None:
        rows = self._all("SELECT * FROM products WHERE url = ?", (url,))
        return rows[0] if rows else None

    def history(self, product_id: int) -> list[sqlite3.Row]:
        return self._all(
            "SELECT price_cents, checked_at FROM price_history WHERE product_id = ? ORDER BY id",
            (product_id,),
        )

    def alerts(self, limit: int = 20) -> list[sqlite3.Row]:
        return self._all(
            "SELECT a.*, p.name, p.currency FROM alerts a JOIN products p ON p.id = a.product_id "
            "ORDER BY a.id DESC LIMIT ?",
            (limit,),
        )

    def add_product(
        self,
        url: str,
        name: str,
        selector: str,
        currency: str,
        price_cents: int,
        target_cents: int | None,
    ) -> int:
        stamp = now()
        # Without a target, later drops are measured from today's price.
        reference = price_cents if target_cents is None else None
        with self.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO products (url, name, selector, currency, target_cents, "
                "alert_ref_cents, last_price_cents, last_checked_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (url, name, selector, currency, target_cents, reference, price_cents, stamp, stamp),
            )
            conn.execute(
                "INSERT INTO price_history (product_id, price_cents, checked_at) VALUES (?, ?, ?)",
                (cursor.lastrowid, price_cents, stamp),
            )
            return cursor.lastrowid

    def record_price(
        self,
        product_id: int,
        price_cents: int,
        currency: str,
        alert_ref_cents: int | None,
        add_history: bool = True,
    ) -> None:
        stamp = now()
        with self.connect() as conn:
            updated = conn.execute(
                "UPDATE products SET last_price_cents = ?, currency = ?, alert_ref_cents = ?, "
                "last_checked_at = ?, last_error = '' WHERE id = ?",
                (price_cents, currency, alert_ref_cents, stamp, product_id),
            )
            if add_history and updated.rowcount:  # the product may have been removed meanwhile
                conn.execute(
                    "INSERT INTO price_history (product_id, price_cents, checked_at) "
                    "VALUES (?, ?, ?)",
                    (product_id, price_cents, stamp),
                )

    def record_error(self, product_id: int, message: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE products SET last_error = ?, last_checked_at = ? WHERE id = ?",
                (message[:500], now(), product_id),
            )

    def record_alert(
        self, product_id: int, old_cents: int | None, new_cents: int, status: str
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO alerts (product_id, old_cents, new_cents, status, created_at) "
                "SELECT ?, ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM products WHERE id = ?)",
                (product_id, old_cents, new_cents, status, now(), product_id),
            )

    def set_target(self, product_id: int, target_cents: int | None) -> bool:
        reference = "NULL" if target_cents is not None else "last_price_cents"
        with self.connect() as conn:
            cursor = conn.execute(
                f"UPDATE products SET target_cents = ?, alert_ref_cents = {reference} WHERE id = ?",
                (target_cents, product_id),
            )
            return cursor.rowcount > 0

    def remove_product(self, product_id: int) -> bool:
        with self.connect() as conn:
            cursor = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
            return cursor.rowcount > 0
