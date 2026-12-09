# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
"""Integration tests for live simulated market APIs, consistency, and transaction integrity."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from app.repositories import transaction_repo
from app.services.live_market_engine import LIVE_MARKET_DISCLAIMER, market_engine
from tests.conftest import extract_csrf_token


def test_live_market_apis_require_auth(client):
    assert client.get("/api/market/live").status_code == 401
    assert client.get("/api/market/live-snapshot").status_code == 401


def test_multi_user_consistency_and_transaction_cost_integrity(
    app, auth_client_a, auth_client_b, db_conn, user_a
):
    market_engine.reset_state()
    app.config["LIVE_MARKET_AUTO_TICK"] = True
    app.config["MARKET_TICK_INTERVAL_SECONDS"] = 4.0

    # Record a BUY transaction for user_a.
    tx_date = (date.today() - timedelta(days=30)).isoformat()
    add_page = auth_client_a.get("/transactions/add")
    auth_client_a.post(
        "/transactions/add",
        data={
            "csrf_token": extract_csrf_token(add_page.data),
            "symbol": "RELIANCE",
            "tx_type": "BUY",
            "quantity": "10",
            "price_per_share": "1200.00",
            "fees": "25.00",
            "tx_date": tx_date,
            "notes": "Immutable lot",
        },
        follow_redirects=True,
    )
    orig_tx = transaction_repo.list_all_for_user(db_conn, int(user_a["id"]))[0]
    assert Decimal(str(orig_tx["price_per_share"])) == Decimal("1200.00")

    # Advance multiple simulated ticks.
    for s in range(1, 6):
        market_engine.advance_tick(db_conn, interval_seconds=4.0, force=True, seed=100 + s)

    # Both User A and User B see identical market prices in the same window.
    snap_a = auth_client_a.get("/api/market/live").get_json()
    snap_b = auth_client_b.get("/api/market/live").get_json()
    assert snap_a["is_demo"] is True
    assert snap_a["price_disclaimer"] == LIVE_MARKET_DISCLAIMER
    assert snap_a["tick_seq"] == snap_b["tick_seq"]
    prices_a = {item["symbol"]: item["current_price"] for item in snap_a["stocks"]}
    prices_b = {item["symbol"]: item["current_price"] for item in snap_b["stocks"]}
    assert prices_a == prices_b

    # Live dashboard snapshot updates portfolio valuation while keeping cost basis intact.
    dash_snap = auth_client_a.get("/api/market/live-snapshot").get_json()
    assert dash_snap["is_demo"] is True
    assert dash_snap["price_disclaimer"] == LIVE_MARKET_DISCLAIMER
    kpis = dash_snap["portfolio"]["kpis"]
    assert kpis["total_invested"] == 12025.0  # 10 * 1200 + 25 fees — untouched!
    expected_val = round(10 * prices_a["RELIANCE"], 2)
    assert kpis["current_value"] == expected_val
    assert kpis["unrealized_pnl"] == round(expected_val - 12025.0, 2)

    # Historical transaction record in SQLite is completely unmodified.
    tx_after = transaction_repo.get_by_id_for_user(db_conn, int(orig_tx["id"]), int(user_a["id"]))
    assert tx_after is not None
    assert tx_after["price_per_share"] == orig_tx["price_per_share"]
    assert tx_after["quantity"] == orig_tx["quantity"]
    assert tx_after["fees"] == orig_tx["fees"]


def test_dashboard_renders_ticker_disclaimer_and_live_hooks(auth_client_a):
    res = auth_client_a.get("/dashboard/")
    assert res.status_code == 200
    for marker in [
        b"liveMarketTickerBar",
        b"LIVE DEMO",
        LIVE_MARKET_DISCLAIMER.encode("utf-8"),
        b"tickerPauseBtn",
        b"kpiCurrentValue",
        b"live_market.js",
        b"live_market.css",
    ]:
        assert marker in res.data
