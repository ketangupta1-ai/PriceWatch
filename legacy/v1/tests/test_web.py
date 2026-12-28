import re

from price_tracker.web import create_app

from conftest import URL


def make_client(tracker):
    client = create_app(tracker).test_client()
    page = client.get("/").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([0-9a-f]+)"', page).group(1)
    return client, token


def test_add_view_check_and_delete(tracker, shop):
    client, token = make_client(tracker)
    form = {"csrf_token": token, "url": URL, "selector": ".price", "target": "800"}
    page = client.post("/products", data=form, follow_redirects=True).get_data(as_text=True)
    assert "Widget" in page and "<svg" in page

    shop.price = "₹700"
    page = client.post("/products/1/check", data={"csrf_token": token}, follow_redirects=True)
    assert "Price drop logged" in page.get_data(as_text=True)
    assert "Recent alerts" in client.get("/").get_data(as_text=True)

    client.post("/products/1/delete", data={"csrf_token": token})
    assert client.get("/products/1").status_code == 404


def test_bad_input_is_reported(tracker):
    client, token = make_client(tracker)
    form = {"csrf_token": token, "url": URL, "selector": ".nope"}
    page = client.post("/products", data=form, follow_redirects=True).get_data(as_text=True)
    assert "matched nothing" in page
    assert tracker.db.products() == []


def test_post_without_token_is_rejected(tracker):
    client, _ = make_client(tracker)
    assert client.post("/products", data={"url": URL}).status_code == 400


def test_foreign_host_header_is_rejected(tracker):
    client, _ = make_client(tracker)
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400
