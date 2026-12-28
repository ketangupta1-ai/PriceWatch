"""Price text parsing and formatting. Prices are stored as integer hundredths."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

# A number with optional grouping: 1,299.99 / 1.299,99 / 1,29,999 / 1 299,99
_NUMBER = re.compile(r"\d+(?:[.,']\d+|[ \u00a0\u202f]\d{3}(?!\d))*")

_CURRENCIES = (
    ("₹", "INR"),
    ("£", "GBP"),
    ("€", "EUR"),
    ("¥", "JPY"),
    ("$", "USD"),
)
_SYMBOLS = {code: symbol for symbol, code in _CURRENCIES}


def to_cents(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_price(text: str) -> int:
    """Return the first price found in ``text`` in hundredths.

    Raises ValueError when there is no positive number in the text.
    """
    match = _NUMBER.search(text or "")
    if not match:
        raise ValueError(f"no price found in {text!r}")
    number = re.sub(r"['\s]", "", match.group())

    last_dot, last_comma = number.rfind("."), number.rfind(",")
    decimal_at = -1
    if last_dot >= 0 and last_comma >= 0:
        decimal_at = max(last_dot, last_comma)
    else:
        position = max(last_dot, last_comma)
        # A single separator followed by 1 or 2 digits is a decimal point;
        # otherwise it groups thousands.
        single = position >= 0 and number.count(number[position]) == 1
        if single and len(number) - position - 1 in (1, 2):
            decimal_at = position

    if decimal_at >= 0:
        whole = re.sub(r"[.,]", "", number[:decimal_at])
        number = f"{whole}.{number[decimal_at + 1 :]}"
    else:
        number = re.sub(r"[.,]", "", number)

    cents = to_cents(Decimal(number))
    if cents <= 0:
        raise ValueError(f"price must be greater than zero: {text!r}")
    return cents


def detect_currency(text: str) -> str:
    for symbol, code in _CURRENCIES:
        if symbol in text:
            return code
    if re.search(r"\b(?:Rs\.?|INR)(?=\W|\d|$)", text):
        return "INR"
    return ""


def format_price(cents: int | None, currency: str = "") -> str:
    if cents is None:
        return "-"
    amount = f"{cents / 100:,.2f}"
    if currency in _SYMBOLS:
        return f"{_SYMBOLS[currency]}{amount}"
    return f"{currency} {amount}".strip()
