import socket

import pytest

from app.net import is_public
from app.scraper import Fetcher, RobotsDisallowed, ScrapeError


class Response:
    def __init__(self, status=200, body=b"", location=None):
        self.status_code = status
        self.body = body
        self.headers = {"location": location} if location else {}
        self.is_redirect = location is not None

    def iter_content(self, size):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class Session:
    def __init__(self, pages):
        self.pages, self.headers, self.requested = pages, {}, []

    def get(self, url, **kwargs):
        self.requested.append(url)
        return self.pages.get(url, Response(404))


def fetcher(pages):
    return Fetcher(delay_seconds=0, session=Session(pages))


ROBOTS = "https://a.example/robots.txt"


def test_allowed_page_when_no_robots_file():
    client = fetcher({"https://a.example/p": Response(body=b"ok")})
    assert client.fetch("https://a.example/p") == b"ok"


def test_disallowed_page_is_never_requested():
    client = fetcher({ROBOTS: Response(body=b"User-agent: *\nDisallow: /private*/")})
    with pytest.raises(RobotsDisallowed):
        client.fetch("https://a.example/private1/p")
    assert client.session.requested == [ROBOTS]


def test_redirect_target_is_checked_too():
    client = fetcher(
        {
            "https://a.example/p": Response(302, location="https://b.example/p"),
            "https://b.example/robots.txt": Response(body=b"User-agent: *\nDisallow: /"),
        }
    )
    with pytest.raises(RobotsDisallowed):
        client.fetch("https://a.example/p")


@pytest.mark.parametrize("status", [401, 403, 429, 503])
def test_unreadable_robots_blocks_scraping(status):
    client = fetcher({ROBOTS: Response(status)})
    with pytest.raises(ScrapeError):
        client.fetch("https://a.example/p")
    assert client.session.requested == [ROBOTS]


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://a.example/x", "not a url"])
def test_only_http_urls(url):
    with pytest.raises(ScrapeError):
        fetcher({}).fetch(url)


@pytest.mark.parametrize(
    "address", ["127.0.0.1", "10.1.2.3", "192.168.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1"]
)
def test_private_addresses_are_not_public(address):
    assert not is_public(address)


def test_real_connection_to_private_address_is_blocked():
    with socket.create_server(("127.0.0.1", 0)) as server:
        url = f"http://127.0.0.1:{server.getsockname()[1]}/p"
        with pytest.raises(ScrapeError, match="private network"):
            Fetcher(delay_seconds=0).fetch(url)
