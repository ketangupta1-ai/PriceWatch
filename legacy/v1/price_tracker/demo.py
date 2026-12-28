"""Offline walkthrough: a tiny local shop drops its price and an alert fires."""

from __future__ import annotations

import tempfile
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import Settings
from .money import format_price
from .scraper import Fetcher
from .tracker import Tracker

PAGE = """<!doctype html><title>Demo shop</title>
<h1>Demo Wireless Headphones</h1><p class="price">₹{price}</p>"""


def run_demo(settings: Settings, send: bool = False) -> None:
    current = {"price": "2,999.00"}

    class Shop(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/product":
                self.send_error(404)  # includes robots.txt: nothing is disallowed
                return
            body = PAGE.format(price=current["price"]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Shop)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as folder:
            changes = {"db_path": Path(folder) / "demo.db"}
            if not send:
                changes["smtp_host"] = ""  # print the alert instead of emailing it
            fetcher = Fetcher(delay_seconds=0)
            fetcher.session.trust_env = False  # never send localhost through a proxy
            tracker = Tracker(replace(settings, **changes), fetcher=fetcher)

            url = f"http://127.0.0.1:{server.server_port}/product"
            product_id = tracker.add(url, selector=".price", target_cents=250_000)
            print(f"Tracking at {format_price(299_900, 'INR')}, target {format_price(250_000, 'INR')}")
            for price in ("2,799.00", "2,399.00", "2,399.00"):
                current["price"] = price
                result = tracker.check(product_id)
                print(
                    f"Shop price ₹{price} -> read {format_price(result.price_cents, result.currency)}"
                    f", alert: {result.alert or 'none'}"
                )
    finally:
        server.shutdown()
        server.server_close()
