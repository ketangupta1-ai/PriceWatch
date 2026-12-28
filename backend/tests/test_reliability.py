from datetime import timedelta

from conftest import register
from test_tracking import add, alerts_sent, check

from app.backup import backup
from app.db import Product, utcnow
from app.scraper import parse_product


def product(app, pid):
    with app.state.sessions() as db:
        return db.get(Product, pid)


def test_availability_is_read_from_the_page():
    page = (
        '<script type="application/ld+json">{"@type":"Product","offers":{"@type":"Offer",'
        '"price":"10","availability":"https://schema.org/%s"}}</script>'
    )
    assert parse_product(page % "InStock", "https://s.example/a").in_stock
    assert not parse_product(page % "OutOfStock", "https://s.example/a").in_stock
    meta = '<meta property="product:availability" content="out of stock"><b class="p">10</b>'
    assert not parse_product(meta, "https://s.example/a", ".p").in_stock


def test_no_alert_while_out_of_stock(app, client, shop, outbox):
    pid = add(client)
    app.state.service.apply_price(pid, 90000, "INR", in_stock=False)
    assert alerts_sent(outbox) == []
    item = client.get(f"/api/products/{pid}").json()
    assert item["out_of_stock"] and item["price"] == 100000
    assert check(app, shop, pid, "₹900") == "sent"


def test_big_drop_needs_a_second_reading(app, client, shop, outbox):
    pid = add(client)
    assert check(app, shop, pid, "₹100") == "confirming"
    assert alerts_sent(outbox) == []
    assert product(app, pid).last_price_cents == 100000
    assert check(app, shop, pid, "₹100") == "sent"
    assert product(app, pid).pending_cents is None


def test_big_drop_that_disappears_is_ignored(app, client, shop, outbox):
    pid = add(client)
    check(app, shop, pid, "₹100")
    check(app, shop, pid, "₹1,000")
    assert alerts_sent(outbox) == [] and product(app, pid).pending_cents is None


def test_failures_back_off_and_mail_once(app, client, shop, outbox):
    pid = add(client)
    shop.broken = True
    waits = []
    for _ in range(7):
        with app.state.sessions.begin() as db:
            db.get(Product, pid).next_check_at = utcnow()
        app.state.service.run_due_checks()
        waits.append(round((product(app, pid).next_check_at - utcnow()) / timedelta(hours=1)))
    assert waits == [1, 2, 4, 8, 16, 24, 24]
    assert sum(subject.startswith("Cannot check") for _, subject, _ in outbox) == 1
    shop.broken = False
    check(app, shop, pid, "₹1,000")
    assert product(app, pid).fail_count == 0


def test_unexpected_error_is_rescheduled(app, client, shop):
    pid = add(client)
    with app.state.sessions.begin() as db:
        db.get(Product, pid).next_check_at = utcnow()
    shop.fetch = lambda url: 1 / 0
    assert app.state.service.run_due_checks() == 1
    assert app.state.service.run_due_checks() == 0
    assert product(app, pid).last_error


def test_edit_name_and_selector(app, client, shop, outbox):
    pid = add(client)
    url = f"/api/products/{pid}"
    assert client.patch(url, json={"name": "My widget"}).status_code == 200
    assert client.patch(url, json={"selector": ".nope"}).status_code == 422
    assert product(app, pid).selector == ".price"
    assert client.patch(url, json={"selector": "span.price"}).status_code == 200
    saved = product(app, pid)
    assert (saved.name, saved.selector) == ("My widget", "span.price")
    other = register(app, outbox, email="other@example.com")
    assert other.patch(url, json={"name": "x"}).status_code == 404


def test_backup_copies_the_database(app, client, database_url):
    add(client)
    if not database_url.startswith("sqlite"):
        assert backup(database_url) is None
        return
    path = backup(database_url)
    assert path.is_file() and path.parent.name == "backups"
