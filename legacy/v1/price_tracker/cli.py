"""Command line interface: python -m price_tracker <command>."""

from __future__ import annotations

import argparse
import logging
import smtplib
import sys
from pathlib import Path

from .alerts import send_email
from .chart import render_chart
from .config import load_settings
from .money import format_price, parse_price
from .scraper import ScrapeError
from .tracker import Tracker


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def price_arg(text: str) -> int | None:
    if text.lower() == "none":
        return None
    try:
        return parse_price(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="price_tracker", description="Track product prices.")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="start tracking a product page")
    add.add_argument("url")
    add.add_argument("--selector", default="", help="CSS selector of the price element")
    add.add_argument("--target", type=price_arg, help="alert when the price is at or below this")
    add.add_argument("--name", default="", help="your own name for the product")

    commands.add_parser("list", help="show tracked products")

    check = commands.add_parser("check", help="check prices once")
    check.add_argument("--id", type=int, help="check only this product")

    history = commands.add_parser("history", help="show a product's price history")
    history.add_argument("id", type=int)
    history.add_argument("--chart", type=Path, help="also save an SVG chart to this file")

    target = commands.add_parser("target", help="set or clear a target price")
    target.add_argument("id", type=int)
    target.add_argument("price", type=price_arg, help="a price, or 'none' to clear it")

    remove = commands.add_parser("remove", help="stop tracking a product")
    remove.add_argument("id", type=int)

    run = commands.add_parser("run", help="keep checking on a schedule (Ctrl+C to stop)")
    run.add_argument("--interval", type=positive_int, help="minutes between checks")

    serve = commands.add_parser("serve", help="start the web dashboard")
    serve.add_argument("--port", type=int, default=5000)
    serve.add_argument("--schedule", action="store_true", help="also check prices on a schedule")

    commands.add_parser("test-email", help="send a test email with your settings")

    demo = commands.add_parser("demo", help="offline walkthrough of a price drop")
    demo.add_argument("--send", action="store_true", help="email the demo alert for real")
    return parser


def main(argv: list[str] | None = None) -> int:
    # Windows consoles and redirected output may not be able to print ₹.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    try:
        settings = load_settings()
        return _run(args, settings)
    except (ValueError, ScrapeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.")
        return 0


def _run(args: argparse.Namespace, settings) -> int:
    if args.command == "demo":
        from .demo import run_demo

        run_demo(settings, send=args.send)
        return 0
    if args.command == "test-email":
        if not settings.email_configured:
            print("Email is not set up. Copy .env.example to .env and fill it in.", file=sys.stderr)
            return 1
        try:
            send_email(settings, "Price tracker test", "Your email alerts are working.")
        except (OSError, smtplib.SMTPException) as error:
            print(f"Error: could not send: {error}", file=sys.stderr)
            return 1
        print(f"Test email sent to {settings.alert_to}")
        return 0

    tracker = Tracker(settings)
    db = tracker.db

    if args.command == "add":
        product_id = tracker.add(args.url, args.selector, args.target, args.name)
        row = db.product(product_id)
        price = format_price(row["last_price_cents"], row["currency"])
        print(f"Tracking #{product_id}: {row['name']} at {price}")
    elif args.command == "list":
        rows = db.products()
        if not rows:
            print("Nothing tracked yet. Use: python -m price_tracker add <url>")
        for row in rows:
            line = f"#{row['id']}  {format_price(row['last_price_cents'], row['currency'])}"
            if row["target_cents"] is not None:
                line += f"  (target {format_price(row['target_cents'], row['currency'])})"
            print(f"{line}  {row['name']}")
            if row["last_error"]:
                print(f"     last check failed: {row['last_error']}")
    elif args.command == "check":
        results = [tracker.check(args.id)] if args.id is not None else tracker.check_all()
        for result in results:
            outcome = result.error or format_price(result.price_cents, result.currency)
            alert = f"  [alert {result.alert}]" if result.alert else ""
            print(f"#{result.product_id}  {result.name}: {outcome}{alert}")
        if any(result.error or result.alert == "failed" for result in results):
            return 1
    elif args.command == "history":
        row = db.product(args.id)
        if row is None:
            raise ValueError(f"no product with id {args.id}")
        history = db.history(args.id)
        print(row["name"])
        for entry in history:
            price = format_price(entry["price_cents"], row["currency"])
            print(f"  {entry['checked_at']}  {price}")
        if args.chart:
            svg = render_chart(history, row["currency"], row["target_cents"])
            args.chart.write_text(svg, encoding="utf-8")
            print(f"Chart saved to {args.chart.resolve()}")
    elif args.command == "target":
        if not db.set_target(args.id, args.price):
            raise ValueError(f"no product with id {args.id}")
        print("Target updated.")
    elif args.command == "remove":
        if not db.remove_product(args.id):
            raise ValueError(f"no product with id {args.id}")
        print("Removed.")
    elif args.command == "run":
        from apscheduler.schedulers.blocking import BlockingScheduler

        from .scheduler import schedule_checks

        minutes = args.interval or settings.check_interval_minutes
        print(f"Checking every {minutes} minute(s). Press Ctrl+C to stop.")
        schedule_checks(BlockingScheduler(), tracker, minutes).start()
    elif args.command == "serve":
        from .web import create_app

        if args.schedule:
            from apscheduler.schedulers.background import BackgroundScheduler

            from .scheduler import schedule_checks

            schedule_checks(
                BackgroundScheduler(), tracker, settings.check_interval_minutes
            ).start()
        create_app(tracker).run(host="127.0.0.1", port=args.port, debug=False)
    return 0
