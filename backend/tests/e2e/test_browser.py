"""The built front end against a real server, in a real browser. Run: pytest -m e2e"""

import os
import threading
import time

import pytest
import uvicorn

from app.main import DIST

pytestmark = pytest.mark.e2e
BASE = "http://127.0.0.1:8017"


@pytest.fixture
def server(app):
    if not (DIST / "index.html").is_file():
        pytest.fail("Build the front end first: npm run build")
    instance = uvicorn.Server(uvicorn.Config(app, port=8017, log_level="warning"))
    thread = threading.Thread(target=instance.run, daemon=True)
    thread.start()
    while not instance.started:
        time.sleep(0.05)
    yield BASE
    instance.should_exit = True
    thread.join(timeout=5)


def test_register_add_and_open_a_product(server):
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("E2E_BROWSER_CHANNEL") or None)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{server}/register")
        page.fill("input[type=email]", "e2e@example.com")
        page.fill("input[type=password]", "correct-horse-battery")
        page.click("form button")
        page.get_by_role("button", name="+ Add your first product").click()
        page.get_by_label("1. Paste the product link").fill("https://shop.example/item")
        page.get_by_role("button", name="+ More options").click()
        page.get_by_label("Price selector").fill(".price")
        page.get_by_role("button", name="Start tracking").click()
        page.get_by_role("heading", name="Widget").wait_for()
        page.get_by_text("About this product").wait_for()
        page.get_by_role("link", name="Products", exact=True).click()
        page.get_by_text("You are tracking 1.").wait_for()
        assert errors == []
        browser.close()
