from sqlalchemy import update
from test_tracking import add, check

from app.db import PricePoint, Product
from app.quality import run_checks


def test_checks_pass_on_real_activity(app, client, shop):
    pid = add(client)
    for price in ("\u20b9900", "\u20b9900", "\u20b91,100"):
        check(app, shop, pid, price)
    results = run_checks(app.state.sessions.kw["bind"])
    assert len(results) == 6 and not any(results.values()), results


def test_reconciliation_and_range_checks_catch_bad_data(app, client):
    pid = add(client)
    with app.state.sessions.begin() as db:
        db.execute(update(Product).where(Product.id == pid).values(last_price_cents=1))
        db.add(PricePoint(product_id=pid, price_cents=-5))
    results = run_checks(app.state.sessions.kw["bind"])
    assert results["latest_price_reconciliation"] == 1
    assert results["non_positive_prices"] == 1
