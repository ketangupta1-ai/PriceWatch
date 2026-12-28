"""Admin commands: python -m app.cli <command>  (run from the backend folder)."""

import argparse
import random
import sys
from datetime import timedelta

from sqlalchemy import delete, select

from . import mail
from .backup import backup
from .config import get_settings
from .db import PricePoint, Product, User, make_engine, make_session_factory, utcnow
from .main import build_scheduler, create_app, migrate
from .quality import run_checks

DESCRIPTIONS = {
    0: "Over-ear wireless headphones with active noise cancelling, soft cushioned ear cups and about 30 hours of playback on one charge. A made-up product for trying out the app.",
    1: "Compact mechanical keyboard with tactile switches, a white backlight and a detachable USB-C cable. Works wired or over Bluetooth. A made-up product for trying out the app.",
    2: "Smart watch with a bright always-on screen, heart rate and sleep tracking, GPS and water resistance for swimming. A made-up product for trying out the app.",
    3: "27-inch 4K monitor with an IPS panel, accurate colours, a height-adjustable stand and USB-C that charges a laptop. A made-up product for trying out the app.",
}

SAMPLES = [  # name, starting price, final/starting ratio, picture
    ("Wireless Headphones", 299900, 0.80, "headphones"),
    ("Mechanical Keyboard", 549900, 0.90, "keyboard"),
    ("Smart Watch", 1299900, 0.72, "watch"),
    ("4K Monitor", 2499900, 0.95, "monitor"),
]


def seed(sessions, email: str) -> None:
    """Add clearly labelled made-up products so the charts have something to show."""
    rng = random.Random(7)
    with sessions.begin() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            sys.exit("No account with that email. Register in the app first.")
        db.execute(delete(Product).where(Product.user_id == user.id, Product.is_sample.is_(True)))
        now = utcnow()
        for index, (name, start, end_factor, picture) in enumerate(SAMPLES):
            prices = []
            for day in range(60):
                level = start * (1 - (1 - end_factor) * day / 59)
                prices.append(int(level * rng.uniform(0.97, 1.03)) // 100 * 100)
            db.add(
                Product(
                    user_id=user.id,
                    url=f"https://example.com/sample/{index}",
                    name=f"{name} (sample)",
                    currency="INR",
                    image_url=f"/assets/samples/{picture}.svg",
                    description=DESCRIPTIONS[index],
                    target_cents=int(start * 0.8) if index % 2 == 0 else None,
                    alert_ref_cents=None,
                    last_price_cents=prices[-1],
                    next_check_at=now,
                    is_sample=True,
                    points=[
                        PricePoint(price_cents=price, checked_at=now - timedelta(days=59 - day))
                        for day, price in enumerate(prices)
                    ],
                )
            )
    print(f"Added {len(SAMPLES)} sample products for {email}.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("test-email", help="send a test message").add_argument("to")
    commands.add_parser("seed-sample", help="add made-up products to an account").add_argument("email")
    commands.add_parser("worker", help="run scheduled checks in their own process")
    commands.add_parser("backup", help="copy the SQLite database to data/backups")
    commands.add_parser("check-data", help="run the SQL data-quality checks")
    args = parser.parse_args()
    settings = get_settings()

    if args.command == "test-email":
        status = mail.send(settings, args.to, "Price Tracker test", "Email is working.")
        print(status)
        sys.exit(0 if status == "sent" else 1)
    if args.command == "seed-sample":
        engine = make_engine(settings.database_url)
        migrate(settings.database_url)
        seed(make_session_factory(engine), args.email)
    if args.command == "check-data":
        results = run_checks(make_engine(settings.database_url))
        for name, bad in results.items():
            print(f"{'OK  ' if not bad else 'FAIL'} {name}: {bad}")
        sys.exit(1 if any(results.values()) else 0)
    if args.command == "backup":
        path = backup(settings.database_url)
        print(path or "Nothing to copy: not a SQLite file. Use pg_dump for PostgreSQL.")
    if args.command == "worker":
        from apscheduler.schedulers.blocking import BlockingScheduler

        app = create_app(settings)
        scheduler = BlockingScheduler()
        build_scheduler(app.state.service, scheduler)
        scheduler.start()


if __name__ == "__main__":
    main()
