# free signals: https://194-242-56-10.sslip.io/m/gh
"""Unit tests covering edge cases across config, seed, utils, repos, and services."""

from __future__ import annotations

import importlib
import sqlite3
import time
from datetime import date, timedelta
from decimal import Decimal

import pytest

import app.config as config_mod
from app.db.seed import _trading_days, refresh_demo_prices
from app.repositories import (
    notification_repo,
    stock_repo,
    transaction_repo,
    user_repo,
    watchlist_repo,
)
from app.services import (
    admin_service,
    auth_service,
    market_service,
    notification_service,
    portfolio_service,
    transaction_service,
    watchlist_service,
)
from app.services.live_market_engine import SimulatedMarketEngine
from app.utils.formatting import (
    format_currency,
    format_date,
    format_datetime,
    format_market_cap,
    format_percent,
    format_qty,
)
from app.utils.validators import (
    ValidationError,
    parse_positive_int,
    validate_bio,
    validate_currency,
    validate_decimal,
    validate_email,
    validate_full_name,
    validate_iso_date,
    validate_notes,
    validate_password,
    validate_symbol,
    validate_tx_type,
    validate_username,
)


# ---------------------------- Config Edge Cases ----------------------------
def test_config_helpers_and_production_guard(monkeypatch):
    assert config_mod._env_bool("NON_EXISTENT_FLAG_XYZ", True) is True
    assert config_mod._env_bool("NON_EXISTENT_FLAG_XYZ", False) is False
    monkeypatch.setenv("TEST_BOOL_FLAG", "yes")
    assert config_mod._env_bool("TEST_BOOL_FLAG", False) is True

    assert config_mod._resolve_db_path(None).endswith("portfolio.db")
    assert "custom" in config_mod._resolve_db_path("data/custom.db")
    assert config_mod._resolve_db_path(r"D:\tmp\abs.db") == r"D:\tmp\abs.db"

    # Reload with out-of-range tick interval and invalid currency.
    monkeypatch.setenv("MARKET_TICK_INTERVAL_SECONDS", "99.0")
    monkeypatch.setenv("DEFAULT_CURRENCY", "ZZZ")
    monkeypatch.setenv("SECRET_KEY", "replace-with-a-strong-random-secret-key")
    importlib.reload(config_mod)
    assert config_mod.BaseConfig.MARKET_TICK_INTERVAL_SECONDS == 4.0
    assert config_mod.BaseConfig.DEFAULT_CURRENCY == "INR"
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        config_mod.ProductionConfig()

    monkeypatch.setenv("SECRET_KEY", "a-valid-strong-test-secret-key-for-prod-123456")
    prod = config_mod.ProductionConfig()
    assert prod.SECRET_KEY == "a-valid-strong-test-secret-key-for-prod-123456"

    # Restore default module state cleanly.
    monkeypatch.delenv("MARKET_TICK_INTERVAL_SECONDS", raising=False)
    monkeypatch.delenv("DEFAULT_CURRENCY", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    importlib.reload(config_mod)


# ----------------------------- Seed Edge Cases -----------------------------
def test_seed_weekend_trading_days_and_flat_refresh_bump(db_conn, monkeypatch):
    saturday = date(2026, 12, 19)
    assert _trading_days(saturday, days_back=0) == [saturday]

    class _ZeroRng:
        def __init__(self, _seed=None):
            pass

        def uniform(self, _a, _b):
            return 0.0

    monkeypatch.setattr("app.db.seed.random.Random", _ZeroRng)
    res = refresh_demo_prices(db_conn, seed=1)
    assert res["updated_stocks"] == 20


# -------------------------- Validators Edge Cases --------------------------
def test_all_validator_error_branches():
    with pytest.raises(ValidationError):
        validate_username("1bad")
    with pytest.raises(ValidationError):
        validate_email("not-an-email")
    with pytest.raises(ValidationError):
        validate_full_name("A")
    with pytest.raises(ValidationError):
        validate_bio("x" * 401)
    with pytest.raises(ValidationError):
        validate_currency("JPY")
    with pytest.raises(ValidationError):
        validate_password("A1a" * 50)
    with pytest.raises(ValidationError):
        validate_symbol("bad symbol!!")
    with pytest.raises(ValidationError):
        validate_tx_type("HOLD")
    with pytest.raises(ValidationError):
        validate_decimal("   ", field="q", label="Qty")
    with pytest.raises(ValidationError):
        validate_decimal("abc", field="q", label="Qty")
    with pytest.raises(ValidationError):
        validate_decimal("NaN", field="q", label="Qty")
    with pytest.raises(ValidationError):
        validate_decimal("0", field="q", label="Qty", strictly_positive=True)
    with pytest.raises(ValidationError):
        validate_decimal("-1", field="q", label="Qty", min_value=Decimal("0"))
    with pytest.raises(ValidationError):
        validate_decimal("100", field="q", label="Qty", max_value=Decimal("10"))
    with pytest.raises(ValidationError):
        validate_iso_date("")
    with pytest.raises(ValidationError):
        validate_iso_date("not-a-date")
    with pytest.raises(ValidationError):
        validate_iso_date("1899-01-01")
    with pytest.raises(ValidationError):
        validate_notes("n" * 301, max_len=300)

    assert parse_positive_int("abc", default=3) == 3
    assert parse_positive_int(0, default=2) == 2
    assert parse_positive_int(500, default=1, max_value=10) == 10


# -------------------------- Formatting Edge Cases --------------------------
def test_formatting_edge_cases():
    assert format_currency("not-a-number", "INR") == "₹0.00"
    assert format_percent("12.345", signed=True) == "+12.35%"
    assert format_qty("10.5000") == "10.5"
    assert format_qty("0.0000") == "0"
    assert format_date("") == "—"
    assert format_date("bad-date") == "bad-date"
    assert format_datetime("") == "—"
    assert format_datetime("2026-01-05T10:15:00Z") == "05 Jan 2026, 10:15 UTC"
    assert format_datetime("bad-dt") == "bad-dt"
    assert format_market_cap(150000) == "₹1.50L Cr"
    assert format_market_cap(25000) == "₹25,000 Cr"
    assert format_market_cap(450.25) == "₹450.2 Cr"


# ------------------------- Repositories Edge Cases -------------------------
def test_repository_edge_cases(db_conn, user_a, user_b):
    stock = stock_repo.get_by_symbol(db_conn, "TCS")
    assert stock_repo.get_by_id(db_conn, int(stock["id"]))["symbol"] == "TCS"
    assert stock_repo.get_by_id(db_conn, 999999) is None
    assert len(stock_repo.get_price_history(db_conn, int(stock["id"]), since_date=None)) > 100
    assert stock_repo.get_history_for_stocks(db_conn, []) == []

    # Notification category and read-status filters.
    n_tmp = notification_repo.create_notification(
        db_conn, user_id=int(user_a["id"]), category="trade", title="Hi", message="Test msg"
    )
    items, total = notification_repo.list_paginated(db_conn, int(user_a["id"]), category="trade")
    assert total == 1 and items[0]["category"] == "trade"
    notification_repo.mark_read(db_conn, int(n_tmp["id"]), int(user_a["id"]))
    read_items, read_total = notification_repo.list_paginated(db_conn, int(user_a["id"]), status="read")
    assert read_total == 1 and read_items[0]["is_read"] == 1

    # Missing transaction update returns None.
    assert (
        transaction_repo.update_transaction(
            db_conn,
            999999,
            int(user_a["id"]),
            stock_id=int(stock["id"]),
            tx_type="BUY",
            quantity=1.0,
            price_per_share=100.0,
            fees=0.0,
            tx_date="2026-01-01",
            notes="",
        )
        is None
    )

    # Inactive user filter.
    user_repo.set_active_status(db_conn, int(user_b["id"]), False)
    inactive, count = user_repo.list_users(db_conn, status="inactive")
    assert count == 1 and inactive[0]["id"] == user_b["id"]

    # Missing watchlist update & delete return None / False.
    assert watchlist_repo.update_item(db_conn, 999999, int(user_a["id"]), target_price=10.0, notes="") is None
    assert watchlist_repo.delete_item(db_conn, 999999, int(user_a["id"])) is False


# -------------------------- Portfolio Service Edges ------------------------
def test_portfolio_service_edge_cases(db_conn, user_a):
    # Unsupported transaction type.
    with pytest.raises(ValueError, match="Unsupported transaction type"):
        portfolio_service.replay_stock_ledger(
            [{"id": 1, "tx_type": "SPLIT", "quantity": "1", "price_per_share": "10", "tx_date": "2026-01-01"}]
        )

    # Empty performance series & invalid range fallback.
    empty = portfolio_service.build_performance_series(db_conn, int(user_a["id"]), range_key="INVALID")
    assert empty["range"] == "6M" and empty["has_data"] is False

    # compute_available_shares empty and with exclude_tx_id.
    stock = stock_repo.get_by_symbol(db_conn, "RELIANCE")
    sid = int(stock["id"])
    assert portfolio_service.compute_available_shares(db_conn, int(user_a["id"]), sid) == Decimal("0")

    d1 = (date.today() - timedelta(days=40)).isoformat()
    d2 = (date.today() - timedelta(days=20)).isoformat()
    d3 = (date.today() - timedelta(days=10)).isoformat()
    t1 = transaction_service.add_transaction(
        db_conn, int(user_a["id"]), symbol="RELIANCE", tx_type="BUY", quantity="10", price_per_share="1200", tx_date=d1
    )
    transaction_service.add_transaction(
        db_conn, int(user_a["id"]), symbol="RELIANCE", tx_type="SELL", quantity="4", price_per_share="1300", tx_date=d2
    )
    transaction_service.add_transaction(
        db_conn, int(user_a["id"]), symbol="RELIANCE", tx_type="SELL", quantity="6", price_per_share="1350", tx_date=d3
    )
    # Full closed position branch.
    summary = portfolio_service.get_user_portfolio(db_conn, int(user_a["id"]))
    assert len(summary["closed_positions"]) == 1
    assert summary["kpis"]["holdings_count"] == 0

    # Partial + full sell inside performance series AND missing today history fallback.
    db_conn.execute(
        "DELETE FROM stock_price_history WHERE stock_id = ? AND price_date = ?",
        (sid, date.today().isoformat()),
    )
    db_conn.commit()
    series = portfolio_service.build_performance_series(db_conn, int(user_a["id"]), range_key="ALL")
    assert series["has_data"] is True

    # Delete SELLs to test exclude_tx_id branch on active buy.
    txs = transaction_repo.list_all_for_user(db_conn, int(user_a["id"]))
    for tx in reversed(txs[1:]):
        transaction_service.remove_transaction(db_conn, int(tx["id"]), int(user_a["id"]))
    assert portfolio_service.compute_available_shares(db_conn, int(user_a["id"]), sid) == Decimal("10.0000")
    assert portfolio_service.compute_available_shares(
        db_conn, int(user_a["id"]), sid, exclude_tx_id=int(t1["id"])
    ) == Decimal("0")

    # Monkeypatch empty sorted_dates branch defensively.
    import app.services.portfolio_service as ps_mod
    real_sorted = sorted
    calls = {"n": 0}

    def fake_sorted(it, *a, **kw):
        calls["n"] += 1
        if calls["n"] == 2:
            return []
        return real_sorted(it, *a, **kw)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ps_mod, "sorted", fake_sorted, raising=False)
        res = ps_mod.build_performance_series(db_conn, int(user_a["id"]), range_key="1M")
        assert res["has_data"] is False


# --------------------- Market Service & Live Engine Edges ------------------
def test_market_service_and_live_engine_edges(db_conn, monkeypatch):
    stock = stock_repo.get_by_symbol(db_conn, "TCS")
    hist = market_service.get_stock_history_series(db_conn, int(stock["id"]), range_key="BAD_RANGE")
    assert hist["range"] == "6M"

    engine = SimulatedMarketEngine()
    # Prune rate-limit cache when > 1000 entries.
    old_ts = time.monotonic() - 120.0
    engine._rate_limit_cache = {f"old:{i}": old_ts for i in range(1001)}
    assert engine.check_rate_limit("fresh:user") is True
    assert "fresh:user" in engine._rate_limit_cache
    assert len(engine._rate_limit_cache) == 1

    # Flat direction branch & swallowed notification exception branch.
    monkeypatch.setattr(engine, "compute_next_price", lambda curr, prev, rng=None: curr)

    def boom(_conn):
        raise RuntimeError("notif outage")

    monkeypatch.setattr(notification_service, "check_and_notify_watchlist_targets", boom)
    snap = engine.advance_tick(db_conn, interval_seconds=4.0, force=True)
    assert snap["ticked"] is True
    assert all(s["direction"] == "flat" for s in snap["stocks"])


# --------------------- Auth, Admin, Tx, Watchlist Services -----------------
def test_auth_admin_transaction_watchlist_service_edges(app, db_conn, user_a, admin_user, monkeypatch):
    # Auth service edge errors.
    with pytest.raises(ValidationError):
        auth_service.register_user(
            db_conn,
            username="mismatch_u",
            email="mis@example.com",
            full_name="Mis Match",
            password="StrongPass1",
            confirm_password="DifferentPass2",
        )
    with pytest.raises(ValidationError):
        auth_service.register_user(
            db_conn,
            username=user_a["username"],
            email="unique@example.com",
            full_name="Dup User",
            password="StrongPass1",
            confirm_password="StrongPass1",
        )
    with pytest.raises(ValidationError):
        auth_service.register_user(
            db_conn,
            username="unique_u",
            email=user_a["email"],
            full_name="Dup Email",
            password="StrongPass1",
            confirm_password="StrongPass1",
        )
    with pytest.raises(ValidationError):
        auth_service.authenticate_user(db_conn, identifier="", password="")
    with pytest.raises(ValidationError):
        auth_service.authenticate_user(db_conn, identifier=user_a["username"], password="WrongPassword1")
    with pytest.raises(ValidationError):
        auth_service.update_user_profile(db_conn, 999999, full_name="Ghost User", bio="", currency="INR")
    with pytest.raises(ValidationError):
        auth_service.change_user_password(
            db_conn, 999999, current_password="x", new_password="StrongPass9", confirm_password="StrongPass9"
        )
    with pytest.raises(ValidationError):
        auth_service.change_user_password(
            db_conn, int(user_a["id"]), current_password="StrongPass1", new_password="NewPass1", confirm_password="OtherPass2"
        )
    with pytest.raises(ValidationError):
        auth_service.change_user_password(
            db_conn, int(user_a["id"]), current_password="StrongPass1", new_password="StrongPass1", confirm_password="StrongPass1"
        )

    # Simulate IntegrityError race on create_user.
    def raise_integrity(*_a, **_kw):
        raise sqlite3.IntegrityError("UNIQUE constraint failed")

    with monkeypatch.context() as mp:
        mp.setattr(user_repo, "create_user", raise_integrity)
        with pytest.raises(ValidationError):
            auth_service.register_user(
                db_conn,
                username="race_u",
                email="race@example.com",
                full_name="Race User",
                password="StrongPass1",
                confirm_password="StrongPass1",
            )

    # Admin service edge errors.
    with app.app_context():
        with pytest.raises(LookupError):
            admin_service.toggle_user_active(db_conn, actor_user_id=int(admin_user["id"]), target_user_id=999999)
        with pytest.raises(ValidationError):
            admin_service.change_user_role(
                db_conn, actor_user_id=int(admin_user["id"]), target_user_id=int(user_a["id"]), new_role="owner"
            )
        with pytest.raises(LookupError):
            admin_service.change_user_role(
                db_conn, actor_user_id=int(admin_user["id"]), target_user_id=999999, new_role="admin"
            )
        # Last active admin protection (called directly with another actor id).
        with pytest.raises(ValidationError, match="last active administrator"):
            admin_service.toggle_user_active(db_conn, actor_user_id=int(user_a["id"]), target_user_id=int(admin_user["id"]))
        with pytest.raises(ValidationError, match="last active administrator"):
            admin_service.change_user_role(
                db_conn, actor_user_id=int(user_a["id"]), target_user_id=int(admin_user["id"]), new_role="user"
            )

    # Transaction service edge errors & stock-change edit.
    d1 = (date.today() - timedelta(days=10)).isoformat()
    with pytest.raises(ValidationError):
        transaction_service.add_transaction(
            db_conn, int(user_a["id"]), symbol="NOPE", tx_type="BUY", quantity="1", price_per_share="100", tx_date=d1
        )
    with pytest.raises(LookupError):
        transaction_service.edit_transaction(
            db_conn, 999999, int(user_a["id"]), symbol="TCS", tx_type="BUY", quantity="1", price_per_share="100", tx_date=d1
        )
    with pytest.raises(LookupError):
        transaction_service.remove_transaction(db_conn, 999999, int(user_a["id"]))

    tx = transaction_service.add_transaction(
        db_conn, int(user_a["id"]), symbol="TCS", tx_type="BUY", quantity="2", price_per_share="4000", tx_date=d1
    )
    edited = transaction_service.edit_transaction(
        db_conn, int(tx["id"]), int(user_a["id"]), symbol="INFY", tx_type="BUY", quantity="2", price_per_share="1800", tx_date=d1
    )
    assert edited["symbol"] == "INFY"

    with monkeypatch.context() as mp:
        mp.setattr(transaction_repo, "update_transaction", lambda *_a, **_kw: None)
        with pytest.raises(LookupError):
            transaction_service.edit_transaction(
                db_conn, int(tx["id"]), int(user_a["id"]), symbol="INFY", tx_type="BUY", quantity="2", price_per_share="1800", tx_date=d1
            )
    with monkeypatch.context() as mp:
        mp.setattr(transaction_repo, "delete_transaction", lambda *_a, **_kw: False)
        with pytest.raises(LookupError):
            transaction_service.remove_transaction(db_conn, int(tx["id"]), int(user_a["id"]))

    # Watchlist service edge cases.
    with pytest.raises(ValidationError):
        watchlist_service.add_to_watchlist(db_conn, int(user_a["id"]), symbol="NOPE")
    w1 = watchlist_service.add_to_watchlist(db_conn, int(user_a["id"]), symbol="TCS", target_price=None)
    watchlist_service.add_to_watchlist(db_conn, int(user_a["id"]), symbol="WIPRO", target_price="100")
    assert w1["target_status"] == "none"
    assert len(watchlist_service.get_user_watchlist(db_conn, int(user_a["id"]), query="wip")) == 1
    assert len(watchlist_service.get_user_watchlist(db_conn, int(user_a["id"]), sort_by="change")) == 2
    assert len(watchlist_service.get_user_watchlist(db_conn, int(user_a["id"]), sort_by="target")) == 2
    assert len(watchlist_service.get_user_watchlist(db_conn, int(user_a["id"]), sort_by="distance")) == 2

    # Updating target to a reached price triggers notification alert check.
    reached_upd = watchlist_service.update_watchlist_item(db_conn, int(w1["id"]), int(user_a["id"]), target_price="10.00")
    assert reached_upd["target_status"] == "reached"

    with monkeypatch.context() as mp:
        mp.setattr(watchlist_repo, "update_item", lambda *_a, **_kw: None)
        with pytest.raises(LookupError):
            watchlist_service.update_watchlist_item(db_conn, int(w1["id"]), int(user_a["id"]), target_price="5000")
    with monkeypatch.context() as mp:
        mp.setattr(watchlist_repo, "delete_item", lambda *_a, **_kw: False)
        with pytest.raises(LookupError):
            watchlist_service.remove_from_watchlist(db_conn, int(w1["id"]), int(user_a["id"]))
