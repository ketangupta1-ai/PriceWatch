from dataclasses import replace

from price_tracker import alerts
from price_tracker.chart import render_chart

from conftest import URL


def check(tracker, shop, product_id, price):
    shop.price = price
    return tracker.check(product_id).alert


def test_alerts_on_each_drop_without_target(tracker, shop):
    pid = tracker.add(URL, ".price")
    assert check(tracker, shop, pid, "₹1,000") == ""
    assert check(tracker, shop, pid, "₹900") == "logged"
    assert check(tracker, shop, pid, "₹900") == ""
    assert check(tracker, shop, pid, "₹1,100") == ""
    assert check(tracker, shop, pid, "₹1,000") == "logged"


def test_target_alerts_once_then_only_on_further_drop(tracker, shop):
    pid = tracker.add(URL, ".price", target_cents=80000)
    assert check(tracker, shop, pid, "₹900") == ""
    assert check(tracker, shop, pid, "₹800") == "logged"
    assert check(tracker, shop, pid, "₹800") == ""
    assert check(tracker, shop, pid, "₹750") == "logged"
    assert check(tracker, shop, pid, "₹1,000") == ""  # re-armed
    assert check(tracker, shop, pid, "₹780") == "logged"


def test_already_below_target_alerts_when_added(tracker):
    pid = tracker.add(URL, ".price", target_cents=200000)
    assert len(tracker.db.alerts()) == 1
    assert len(tracker.db.history(pid)) == 1


def test_failed_email_is_retried(tracker, shop, monkeypatch):
    tracker.settings = replace(tracker.settings, smtp_host="smtp.example", alert_to="a@b.example",
                               alert_from="c@d.example")
    pid = tracker.add(URL, ".price")

    def fail(*args):
        raise OSError("offline")

    monkeypatch.setattr(alerts, "send_email", fail)
    assert check(tracker, shop, pid, "₹900") == "failed"

    sent = []
    monkeypatch.setattr(alerts, "send_email", lambda settings, subject, body: sent.append(body))
    assert check(tracker, shop, pid, "₹900") == "sent"
    assert "Previous price: ₹1,000.00" in sent[0]


def test_scrape_error_is_recorded_and_history_kept(tracker, shop):
    pid = tracker.add(URL, ".price")
    shop.broken = True
    assert tracker.check_all()[0].error == "HTTP 500"
    assert tracker.db.product(pid)["last_error"] == "HTTP 500"
    assert len(tracker.db.history(pid)) == 1


def test_currency_change_does_not_alert(tracker, shop):
    pid = tracker.add(URL, ".price")
    assert check(tracker, shop, pid, "$12") == ""


def test_remove_deletes_history_and_chart_renders(tracker, shop):
    pid = tracker.add(URL, ".price")
    check(tracker, shop, pid, "₹900")
    svg = render_chart(tracker.db.history(pid), "INR", 80000)
    assert svg.startswith("<svg") and "Target ₹800.00" in svg
    assert tracker.db.remove_product(pid)
    assert tracker.db.history(pid) == [] and tracker.db.alerts() == []
