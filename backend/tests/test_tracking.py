from conftest import URL, register


def add(client, **extra):
    response = client.post("/api/products", json={"url": URL, "selector": ".price"} | extra)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def check(app, shop, product_id, price):
    shop.price = price
    return app.state.service.check(product_id)


def alerts_sent(outbox):
    return [subject for _, subject, _ in outbox if subject.startswith("Price drop")]


def test_add_reads_name_price_and_image(client):
    pid = add(client)
    product = client.get(f"/api/products/{pid}").json()
    assert (product["name"], product["price"], product["currency"]) == ("Widget", 100000, "INR")
    assert product["image_url"] == "https://shop.example/w.jpg"
    assert len(product["history"]) == 1


def test_alert_on_each_drop_without_target(app, client, shop, outbox):
    pid = add(client)
    assert check(app, shop, pid, "₹900") == "sent"
    assert check(app, shop, pid, "₹900") == ""
    assert check(app, shop, pid, "₹1,100") == ""
    assert check(app, shop, pid, "₹1,000") == "sent"
    assert len(alerts_sent(outbox)) == 2


def test_target_alerts_once_then_on_further_drop(app, client, shop):
    pid = add(client, target="800")
    assert check(app, shop, pid, "₹900") == ""
    assert check(app, shop, pid, "₹800") == "sent"
    assert check(app, shop, pid, "₹800") == ""
    assert check(app, shop, pid, "₹750") == "sent"
    assert check(app, shop, pid, "₹1,000") == ""
    assert check(app, shop, pid, "₹780") == "sent"


def test_already_below_target_alerts_once_on_add(client, outbox):
    pid = add(client, target="2000")
    assert len(alerts_sent(outbox)) == 1
    assert len(client.get(f"/api/products/{pid}").json()["history"]) == 1


def test_failed_email_is_retried(app, client, shop, outbox):
    pid = add(client)
    outbox.status = "failed"
    assert check(app, shop, pid, "₹900") == "failed"
    outbox.status = "sent"
    assert check(app, shop, pid, "₹900") == "sent"


def test_unverified_address_gets_no_alert_until_confirmed(app, shop, outbox):
    client = register(app, outbox, verify=False)
    pid = add(client)
    assert check(app, shop, pid, "₹900") == ""
    assert alerts_sent(outbox) == []
    token = outbox[0][2].split("token=")[1].split()[0]
    client.post("/api/auth/verify", json={"token": token})
    assert check(app, shop, pid, "₹900") == "sent"


def test_due_checks_record_errors(app, client, shop):
    pid = add(client)
    with app.state.sessions.begin() as db:
        from app.db import Product, utcnow

        db.get(Product, pid).next_check_at = utcnow()
    shop.broken = True
    assert app.state.service.run_due_checks() == 1
    assert client.get("/api/overview").json()["failing"] == 1
    assert app.state.service.run_due_checks() == 0


def test_overview_target_change_and_delete(app, client, shop):
    pid = add(client)
    check(app, shop, pid, "₹900")
    overview = client.get("/api/overview").json()
    assert overview["tracked"] == 1 and overview["alerts_this_week"] == 1
    assert overview["savings"] == [{"currency": "INR", "amount": 10000}]
    assert client.patch(f"/api/products/{pid}", json={"target": "950"}).status_code == 200
    assert client.get("/api/overview").json()["at_target"] == 1
    assert client.patch(f"/api/products/{pid}", json={"target": "abc"}).status_code == 422
    assert client.delete(f"/api/products/{pid}").status_code == 204
    assert client.get("/api/products").json() == []


def test_bad_selector_and_duplicate_are_reported(client):
    response = client.post("/api/products", json={"url": URL, "selector": ".nope"})
    assert response.status_code == 422 and "matched nothing" in response.json()["detail"]
    add(client)
    response = client.post("/api/products", json={"url": URL, "selector": ".price"})
    assert "already tracking" in response.json()["detail"]


def test_history_grows_only_when_price_changes(app, client, shop):
    pid = add(client)
    for price in ("₹1,000", "₹1,000", "₹900", "₹900"):
        check(app, shop, pid, price)
    history = client.get(f"/api/products/{pid}").json()["history"]
    assert [point["price"] for point in history] == [100000, 90000]
