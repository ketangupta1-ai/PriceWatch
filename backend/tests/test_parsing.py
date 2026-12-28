import pytest

from app.money import detect_currency, format_price, parse_price
from app.scraper import ScrapeError, parse_product


@pytest.mark.parametrize(
    "text, cents",
    [
        ("£51.77", 5177),
        ("₹1,29,999", 12999900),
        ("$1,299.99", 129999),
        ("1.299,99 €", 129999),
        ("1 299,99 €", 129999),
        ("Rs. 499", 49900),
        ("1,000", 100000),
        ("12.5", 1250),
        ("MRP: 999.00 only", 99900),
    ],
)
def test_parse_price(text, cents):
    assert parse_price(text) == cents


@pytest.mark.parametrize("text", ["", "out of stock", "0.00"])
def test_parse_price_rejects(text):
    with pytest.raises(ValueError):
        parse_price(text)


def test_currency_and_format():
    assert detect_currency("Rs. 499") == "INR"
    assert detect_currency("£5") == "GBP"
    assert detect_currency("499") == ""
    assert format_price(129999, "INR") == "₹1,299.99"
    assert format_price(None) == "-"


def test_books_toscrape_preset():
    html = (
        '<div class="product_main"><h1>A Book</h1><p class="price_color">£51.77</p></div>'
        '<p class="price_color">£1.00</p>'
    ).encode()
    product = parse_product(html, "https://books.toscrape.com/catalogue/a/index.html")
    assert (product.name, product.price_cents, product.currency) == ("A Book", 5177, "GBP")


def test_json_ld_price():
    html = """<h1>Phone</h1><script type="application/ld+json">
    {"@graph": [{"@type": "Product", "offers": {"@type": "Offer", "price": "15999",
    "priceCurrency": "INR"}}]}</script>"""
    product = parse_product(html, "https://shop.example/p")
    assert (product.price_cents, product.currency) == (1599900, "INR")


def test_meta_price():
    html = '<title>Thing</title><meta property="product:price:amount" content="20.50">'
    assert parse_product(html, "https://shop.example/p").price_cents == 2050


@pytest.mark.parametrize("selector", ["", ".missing", "p[["])
def test_unreadable_page(selector):
    with pytest.raises(ScrapeError):
        parse_product("<h1>No price here</h1>", "https://shop.example/p", selector)


def test_electronicscomp_preset():
    html = (
        '<h1>Fuse</h1><span id="price_old">Rs.7.00</span>'
        '<ul class="thumbnails"><li><img src="/image/fuse.jpg"></li></ul>'
    )
    product = parse_product(html, "https://www.electronicscomp.com/fuse")
    assert (product.price_cents, product.currency) == (700, "INR")
    assert product.image_url == "https://www.electronicscomp.com/image/fuse.jpg"


def test_call_for_price_is_not_read_from_hidden_data():
    html = """<h1>RAM</h1><div class="product-details">Call for Price</div>
    <script type="application/ld+json">{"@type": "Offer", "price": "112505"}</script>"""
    with pytest.raises(ScrapeError):
        parse_product(html, "https://www.theitdepot.com/ram")


def test_description_is_read_as_plain_text():
    ld = (
        '<script type="application/ld+json">{"@graph":[{"@type":"Product",'
        '"description":"<p>Fast   <b>SSD</b></p>","offers":{"@type":"Offer","price":"10"}}]}</script>'
    )
    assert parse_product(ld, "https://s.example/a").description == "Fast SSD"
    meta = '<meta name="description" content="A good chair"><b class="p">10</b>'
    assert parse_product(meta, "https://s.example/a", ".p").description == "A good chair"
    long = '<meta property="og:description" content="%s"><b class="p">10</b>' % ("word " * 600)
    assert len(parse_product(long, "https://s.example/a", ".p").description) <= 1501
