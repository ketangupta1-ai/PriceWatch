"""Price history chart as a standalone SVG, with no plotting dependency."""

from __future__ import annotations

from datetime import datetime
from html import escape

from .money import format_price

WIDTH, HEIGHT = 760, 320
LEFT, RIGHT, TOP, BOTTOM = 90, 20, 20, 40


def _when(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp).astimezone()  # stored as UTC, shown as local


def render_chart(history: list, currency: str = "", target_cents: int | None = None) -> str:
    if not history:
        return ""
    times = [_when(row["checked_at"]) for row in history]
    prices = [row["price_cents"] for row in history]

    values = prices + ([target_cents] if target_cents is not None else [])
    low, high = min(values), max(values)
    pad = (high - low) * 0.1 or high * 0.05 or 100
    low, high = max(0, low - pad), high + pad
    start, end = times[0].timestamp(), times[-1].timestamp()
    plot_width, plot_height = WIDTH - LEFT - RIGHT, HEIGHT - TOP - BOTTOM

    def x(moment: datetime) -> float:
        if end == start:
            return LEFT + plot_width / 2
        return LEFT + (moment.timestamp() - start) / (end - start) * plot_width

    def y(value: float) -> float:
        return TOP + (high - value) / (high - low) * plot_height

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        'aria-label="Price history" font-family="Segoe UI, sans-serif" font-size="12">',
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
    ]
    for step in range(5):
        value = low + (high - low) * step / 4
        parts.append(
            f'<line x1="{LEFT}" y1="{y(value):.1f}" x2="{WIDTH - RIGHT}" y2="{y(value):.1f}" '
            'stroke="#e5e7eb"/>'
            f'<text x="{LEFT - 8}" y="{y(value) + 4:.1f}" text-anchor="end" fill="#6b7280">'
            f"{escape(format_price(round(value), currency))}</text>"
        )

    if target_cents is not None:
        parts.append(
            f'<line x1="{LEFT}" y1="{y(target_cents):.1f}" x2="{WIDTH - RIGHT}" '
            f'y2="{y(target_cents):.1f}" stroke="#16a34a" stroke-dasharray="6 4"/>'
            f'<text x="{WIDTH - RIGHT}" y="{y(target_cents) - 6:.1f}" text-anchor="end" '
            f'fill="#16a34a">Target {escape(format_price(target_cents, currency))}</text>'
        )

    # A price holds until the next check, so draw steps rather than slopes.
    path = f"M{x(times[0]):.1f},{y(prices[0]):.1f}"
    for moment, price in zip(times[1:], prices[1:]):
        path += f" H{x(moment):.1f} V{y(price):.1f}"
    parts.append(f'<path d="{path}" fill="none" stroke="#2563eb" stroke-width="2"/>')

    for moment, price in zip(times, prices):
        label = f"{moment:%d %b %Y %H:%M}: {format_price(price, currency)}"
        parts.append(
            f'<circle cx="{x(moment):.1f}" cy="{y(price):.1f}" r="4" fill="#2563eb">'
            f"<title>{escape(label)}</title></circle>"
        )

    ends = [(times[0], "start"), (times[-1], "end")] if end != start else [(times[0], "middle")]
    for moment, anchor in ends:
        parts.append(
            f'<text x="{x(moment):.1f}" y="{HEIGHT - 14}" text-anchor="{anchor}" fill="#6b7280">'
            f"{moment:%d %b %H:%M}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)
