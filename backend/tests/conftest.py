import os
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import mail  # noqa: E402
from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.scraper import ScrapeError  # noqa: E402

URL = "https://shop.example/item"
PASSWORD = "correct-horse-battery"
HEADERS = {"X-Requested-With": "price-tracker"}


class FakeShop:
    def __init__(self):
        self.price = "₹1,000"
        self.broken = False

    def fetch(self, url):
        if self.broken:
            raise ScrapeError("HTTP 500")
        return (
            f'<meta property="og:image" content="/w.jpg"><h1>Widget</h1>'
            f'<span class="price">{self.price}</span>'
        ).encode()


@pytest.fixture
def shop():
    return FakeShop()


class Outbox(list):
    status = "sent"  # what the fake mail server reports


@pytest.fixture
def outbox(monkeypatch):
    box = Outbox()

    def send(settings, to, subject, body):
        box.append((to, subject, body))
        return box.status

    monkeypatch.setattr(mail, "send", send)
    return box


@pytest.fixture
def database_url(tmp_path):
    """A fresh SQLite file, or an emptied PostgreSQL database when TEST_DATABASE_URL is set."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    return url


@pytest.fixture
def app(database_url, shop, outbox):
    settings = Settings(_env_file=None, database_url=database_url, run_scheduler=False)
    application = create_app(settings, fetcher=shop)
    yield application
    application.state.sessions.kw["bind"].dispose()  # PostgreSQL has a connection limit


def new_client(app):
    return TestClient(app, base_url="http://127.0.0.1", headers=HEADERS)


def register(app, outbox, email="me@example.com", verify=True):
    client = new_client(app)
    response = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    if verify:
        token = re.search(r"token=(\S+)", outbox[-1][2]).group(1)
        assert client.post("/api/auth/verify", json={"token": token}).status_code == 200
    return client


@pytest.fixture
def client(app, outbox):
    return register(app, outbox)
