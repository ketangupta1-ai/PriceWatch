"""Polite fetching (robots.txt, rate limit) and product page parsing."""

from __future__ import annotations

import json
import re
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from http.cookiejar import DefaultCookiePolicy
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from protego import Protego

from .money import detect_currency, parse_price
from .net import BlockedAddress, PublicOnlyAdapter

USER_AGENT = "PriceTrackerBot/1.0"
TIMEOUT_SECONDS = 20
MAX_PAGE_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5
MAX_DOWNLOAD_SECONDS = 60
ROBOTS_CACHE_SECONDS = 3600

# Known sites: hostname -> (price selector, name selector)
SITE_PRESETS = {
    "books.toscrape.com": (".product_main .price_color", ".product_main h1"),
    # "Call for Price" pages carry a hidden figure the store does not offer: read only what is shown.
    "www.theitdepot.com": (
        ".product-details .product-price-group .product-price-new, .product-details .product-price-group .product-price",
        "h1",
    ),
    "theitdepot.com": (
        ".product-details .product-price-group .product-price-new, .product-details .product-price-group .product-price",
        "h1",
    ),
    # Shows prices without GST.
    "www.electronicscomp.com": ("#price_old", "h1"),
    "electronicscomp.com": ("#price_old", "h1"),
}


class ScrapeError(Exception):
    """The page could not be fetched or no price could be read from it."""


class RobotsDisallowed(ScrapeError):
    """The site's robots.txt does not allow this page to be fetched."""


@dataclass(frozen=True)
class Product:
    name: str
    price_cents: int
    currency: str
    image_url: str = ""
    in_stock: bool = True
    description: str = ""


class Fetcher:
    def __init__(
        self,
        delay_seconds: float = 2.0,
        session: requests.Session | None = None,
        allow_private: bool = False,
    ):
        self.delay_seconds = delay_seconds
        if session is None:
            session = requests.Session()
            session.trust_env = False  # a proxy would bypass the address check
            # Never keep cookies: one user's visit must not affect another's.
            session.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))
            if not allow_private:
                session.mount("http://", PublicOnlyAdapter())
                session.mount("https://", PublicOnlyAdapter())
        self.session = session
        self.session.headers["User-Agent"] = USER_AGENT
        self._robots: dict[str, tuple[float, Protego]] = {}
        self._last_request: dict[str, float] = {}
        # One lock per site, so a slow site does not stall the others.
        self._locks: defaultdict[str, threading.RLock] = defaultdict(threading.RLock)

    def fetch(self, url: str) -> bytes:
        """Download a page, checking robots.txt for it and for every redirect."""
        for _ in range(MAX_REDIRECTS + 1):
            self._validate(url)
            with self._locks[urlsplit(url).netloc]:
                robots = self._robots_for(url)
                if not robots.can_fetch(url, USER_AGENT):
                    raise RobotsDisallowed(f"robots.txt does not allow scraping {url}")
                response = self._get(url, robots.crawl_delay(USER_AGENT))
                with response:
                    if response.is_redirect:
                        url = urljoin(url, response.headers["location"])
                        continue
                    if response.status_code != 200:
                        raise ScrapeError(f"HTTP {response.status_code} for {url}")
                    return self._read(response)
        raise ScrapeError("too many redirects")

    @staticmethod
    def _validate(url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ScrapeError(f"not a valid http(s) URL: {url}")

    def _get(self, url: str, crawl_delay: float | None = None) -> requests.Response:
        host = urlsplit(url).netloc
        delay = max(self.delay_seconds, float(crawl_delay or 0))
        if delay > 60:
            raise ScrapeError("the site asks for more than a minute between requests")
        wait = self._last_request.get(host, float("-inf")) + delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            return self.session.get(url, timeout=TIMEOUT_SECONDS, allow_redirects=False, stream=True)
        except BlockedAddress as error:
            raise ScrapeError(str(error)) from error
        except requests.RequestException as error:
            raise ScrapeError("could not connect to the site") from error
        finally:
            self._last_request[host] = time.monotonic()

    @staticmethod
    def _read(response: requests.Response) -> bytes:
        body = bytearray()
        deadline = time.monotonic() + MAX_DOWNLOAD_SECONDS
        try:
            for chunk in response.iter_content(64 * 1024):
                body.extend(chunk)
                if len(body) > MAX_PAGE_BYTES:
                    raise ScrapeError("page is larger than 5 MB")
                if time.monotonic() > deadline:
                    raise ScrapeError("the page took too long to download")
        except requests.RequestException as error:
            raise ScrapeError(f"download failed: {error}") from error
        return bytes(body)

    def _robots_for(self, url: str) -> Protego:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        cached = self._robots.get(origin)
        if cached and time.monotonic() - cached[0] < ROBOTS_CACHE_SECONDS:
            return cached[1]
        robots = self._load_robots(f"{origin}/robots.txt")
        self._robots[origin] = (time.monotonic(), robots)
        return robots

    def _load_robots(self, url: str) -> Protego:
        for _ in range(MAX_REDIRECTS + 1):
            with self._get(url) as response:
                status = response.status_code
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                if status == 200:
                    return Protego.parse(self._read(response).decode("utf-8", "replace"))
                if status in (401, 403):
                    raise RobotsDisallowed(f"the site refuses access to {url} (HTTP {status})")
                if 400 <= status < 500 and status != 429:
                    return Protego.parse("")  # no robots.txt: nothing is disallowed
                # Server trouble: we cannot know the rules, so do not scrape now.
                raise ScrapeError(f"could not read {url} (HTTP {status})")
        raise ScrapeError("too many redirects for robots.txt")


def parse_product(html: bytes | str, url: str, selector: str = "") -> Product:
    """Read the product name and price.

    Order: the user's CSS selector, a site preset, then structured data.
    """
    soup = BeautifulSoup(html, "html.parser")
    preset_price, preset_name = SITE_PRESETS.get(urlsplit(url).hostname or "", ("", ""))
    name = _text(soup, preset_name) if preset_name else ""
    name = name or _meta(soup, "og:title") or _text(soup, "h1") or _text(soup, "title")

    currency = _meta(soup, "product:price:currency") or _meta(soup, "og:price:currency")
    wanted = selector or preset_price
    if wanted:
        try:
            element = soup.select_one(wanted)
        except Exception as error:  # soupsieve raises its own syntax error type
            raise ScrapeError(f"invalid CSS selector {wanted!r}: {error}") from error
        if element is None:
            raise ScrapeError(f"selector {wanted!r} matched nothing on the page")
        raw = element.get("content") or element.get_text(" ", strip=True)
        currency = detect_currency(raw) or currency
    else:
        raw, found_currency = _structured_price(soup)
        currency = found_currency or currency
        if not raw:
            raise ScrapeError("could not find a price on this page")

    try:
        cents = parse_price(str(raw))
    except ValueError as error:
        raise ScrapeError(str(error)) from error
    return Product(
        name=(name or url)[:200],
        price_cents=cents,
        currency=currency.upper()[:3],
        image_url=_image(soup, url),
        in_stock=_in_stock(soup),
        description=_description(soup),
    )


MAX_DESCRIPTION = 1500


def _description(soup: BeautifulSoup) -> str:
    """The store's own words about the product, as plain text."""
    raw = ""
    for data in _json_ld(soup):
        raw = _product_description(data)
        if raw:
            break
    if not raw:
        element = soup.find("meta", attrs={"name": "description"})
        raw = _meta(soup, "og:description") or (element.get("content") if element else "") or ""
    # Some stores put HTML, sometimes escaped, inside these fields.
    for _ in range(2):
        if "<" in raw or "&" in raw:
            raw = BeautifulSoup(raw, "html.parser").get_text(" ")
    text = " ".join(raw.split())
    if len(text) <= MAX_DESCRIPTION:
        return text
    return text[:MAX_DESCRIPTION].rsplit(" ", 1)[0] + "\u2026"


def _product_description(node: object) -> str:
    if isinstance(node, dict):
        if node.get("@type") == "Product" and isinstance(node.get("description"), str):
            return node["description"]
        node = [node[key] for key in ("@graph", "mainEntity") if key in node]
    if isinstance(node, list):
        for child in node:
            found = _product_description(child)
            if found:
                return found
    return ""


_UNAVAILABLE = ("outofstock", "soldout", "discontinued", "oos")


def _in_stock(soup: BeautifulSoup) -> bool:
    """False only when the page's structured data says the item cannot be bought."""
    value = ""
    for data in _json_ld(soup):
        offer = _offer_in(data)
        if offer:
            value = str(offer.get("availability") or "")
            break
    if not value:
        element = soup.select_one('[itemprop="availability"]')
        if element:
            value = element.get("href") or element.get("content") or element.get_text(strip=True)
        value = value or _meta(soup, "product:availability") or _meta(soup, "og:availability")
    value = re.sub(r"[^a-z]", "", value.rsplit("/", 1)[-1].lower())
    return value not in _UNAVAILABLE


def _image(soup: BeautifulSoup, url: str) -> str:
    source = _meta(soup, "og:image")
    if not source:
        element = soup.select_one('#product_gallery img, [itemprop="image"], .thumbnails img')
        source = (element.get("src") or element.get("content") or "") if element else ""
    full = urljoin(url, source) if source else ""
    return full if urlsplit(full).scheme in ("http", "https") and len(full) <= 2000 else ""


def _text(soup: BeautifulSoup, selector: str) -> str:
    element = soup.select_one(selector)
    return element.get_text(" ", strip=True) if element else ""


def _meta(soup: BeautifulSoup, prop: str) -> str:
    element = soup.find("meta", attrs={"property": prop})
    return (element.get("content") or "").strip() if element else ""


def _json_ld(soup: BeautifulSoup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            yield json.loads(script.string or "")
        except ValueError:
            continue


def _structured_price(soup: BeautifulSoup) -> tuple[str, str]:
    for data in _json_ld(soup):
        offer = _offer_in(data)
        if offer:
            price = offer.get("price", offer.get("lowPrice"))
            return str(price), str(offer.get("priceCurrency") or "")

    amount = _meta(soup, "product:price:amount") or _meta(soup, "og:price:amount")
    if amount:
        return amount, ""

    element = soup.select_one('[itemprop="price"]')
    if element:
        currency = soup.select_one('[itemprop="priceCurrency"]')
        return (
            element.get("content") or element.get_text(" ", strip=True),
            (currency.get("content") or currency.get_text(strip=True)) if currency else "",
        )
    return "", ""


def _offer_in(node: object) -> dict | None:
    """Search JSON-LD for the first offer that carries a price."""
    if isinstance(node, list):
        children = node
    elif isinstance(node, dict):
        kind = node.get("@type")
        if kind in ("Offer", "AggregateOffer"):
            price = node.get("price", node.get("lowPrice"))
            if price not in (None, ""):
                return node
        children = [node[key] for key in ("@graph", "mainEntity", "offers") if key in node]
    else:
        return None
    for child in children:
        found = _offer_in(child)
        if found:
            return found
    return None
