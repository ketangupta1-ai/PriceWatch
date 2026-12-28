"""Flask dashboard. Meant for your own machine; it has no login."""

from __future__ import annotations

import secrets
from datetime import datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from .chart import render_chart
from .money import format_price, parse_price
from .scraper import ScrapeError
from .tracker import Tracker


def _target_from_form() -> int | None:
    text = request.form.get("target", "").strip()
    return parse_price(text) if text else None


def create_app(tracker: Tracker) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Strict",
        # Rejects requests addressed to other host names (DNS rebinding).
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    db = tracker.db
    app.jinja_env.filters["price"] = format_price
    app.jinja_env.filters["local"] = lambda stamp: (
        f"{datetime.fromisoformat(stamp).astimezone():%d %b %Y %H:%M}" if stamp else "-"
    )

    @app.context_processor
    def csrf_context():
        token = session.setdefault("csrf", secrets.token_hex(16))
        return {"csrf_token": token}

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            if not secrets.compare_digest(sent.encode(), session.get("csrf", "-").encode()):
                abort(400, "The form expired. Reload the page and try again.")

    def product_or_404(product_id: int):
        row = db.product(product_id)
        if row is None:
            abort(404)
        return row

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            products=db.products(),
            alerts=db.alerts(),
            email_configured=tracker.settings.email_configured,
        )

    @app.post("/products")
    def add():
        try:
            product_id = tracker.add(
                request.form.get("url", ""),
                request.form.get("selector", ""),
                _target_from_form(),
                request.form.get("name", ""),
            )
        except (ValueError, ScrapeError) as error:
            flash(f"Could not add the product: {error}", "error")
            return redirect(url_for("index"))
        flash("Product added.", "ok")
        return redirect(url_for("product", product_id=product_id))

    @app.get("/products/<int:product_id>")
    def product(product_id: int):
        row = product_or_404(product_id)
        history = db.history(product_id)
        return render_template(
            "product.html",
            product=row,
            history=history[::-1][:100],
            chart=render_chart(history, row["currency"], row["target_cents"]),
            lowest=min((h["price_cents"] for h in history), default=None),
            highest=max((h["price_cents"] for h in history), default=None),
        )

    @app.post("/products/<int:product_id>/check")
    def check(product_id: int):
        product_or_404(product_id)
        result = tracker.check(product_id)
        if result.error:
            flash(f"Check failed: {result.error}", "error")
        else:
            note = {"sent": " Alert email sent.", "failed": " The alert email failed.",
                    "logged": " Price drop logged (email is not set up)."}
            flash(
                f"Price is {format_price(result.price_cents, result.currency)}."
                + note.get(result.alert, ""),
                "ok",
            )
        return redirect(url_for("product", product_id=product_id))

    @app.post("/check-all")
    def check_all():
        results = tracker.check_all()
        failed = sum(1 for result in results if result.error)
        flash(f"Checked {len(results)} product(s), {failed} failed.", "error" if failed else "ok")
        return redirect(url_for("index"))

    @app.post("/products/<int:product_id>/target")
    def target(product_id: int):
        product_or_404(product_id)
        try:
            db.set_target(product_id, _target_from_form())
        except ValueError as error:
            flash(f"Invalid target: {error}", "error")
        else:
            flash("Target updated.", "ok")
        return redirect(url_for("product", product_id=product_id))

    @app.post("/products/<int:product_id>/delete")
    def delete(product_id: int):
        product_or_404(product_id)
        db.remove_product(product_id)
        flash("Product removed.", "ok")
        return redirect(url_for("index"))

    return app
