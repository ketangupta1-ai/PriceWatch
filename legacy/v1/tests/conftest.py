import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from price_tracker.config import Settings  # noqa: E402
from price_tracker.scraper import ScrapeError  # noqa: E402
from price_tracker.tracker import Tracker  # noqa: E402

URL = "https://shop.example/item"


class FakeShop:
    """Stands in for the network: serves whatever price the test sets."""

    def __init__(self):
        self.price = "₹1,000"
        self.broken = False

    def fetch(self, url):
        if self.broken:
            raise ScrapeError("HTTP 500")
        return f'<h1>Widget</h1><span class="price">{self.price}</span>'.encode()


@pytest.fixture
def shop():
    return FakeShop()


@pytest.fixture
def tracker(tmp_path, shop):
    return Tracker(Settings(db_path=tmp_path / "test.db"), fetcher=shop)
