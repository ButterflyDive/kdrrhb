"""Unit tests for the bounded random-walk simulated live market engine."""

from __future__ import annotations

import random
from decimal import Decimal

from app.services.live_market_engine import (
    MAX_SESSION_BAND_PCT,
    MAX_STEP_PCT,
    MIN_PRICE_FLOOR,
    SimulatedMarketEngine,
)


def test_random_walk_produces_both_up_and_down_movements():
    engine = SimulatedMarketEngine()
    rng = random.Random(12345)
    prev_close = Decimal("1500.00")
    price = prev_close
    ups = 0
    downs = 0

    for _ in range(120):
        next_px = engine.compute_next_price(price, prev_close, rng=rng)
        assert next_px >= MIN_PRICE_FLOOR
        step_ratio = abs(next_px - price) / price
        assert step_ratio <= MAX_STEP_PCT + Decimal("0.0002")
        if next_px > price:
            ups += 1
        elif next_px < price:
            downs += 1
        price = next_px

    assert ups > 15
    assert downs > 15


def test_safety_floor_and_session_band_clamping():
    engine = SimulatedMarketEngine()
    rng = random.Random(7)

    # Low price cannot drop below MIN_PRICE_FLOOR.
    low_prev = Decimal("10.50")
    low_curr = Decimal("10.00")
    for _ in range(25):
        low_curr = engine.compute_next_price(low_curr, low_prev, rng=rng)
        assert low_curr >= MIN_PRICE_FLOOR

    # Extreme out-of-band price snaps strictly inside ±MAX_SESSION_BAND_PCT.
    base = Decimal("1000.00")
    high_clamped = engine.compute_next_price(Decimal("5000.00"), base, rng=rng)
    assert high_clamped <= base * (Decimal("1") + MAX_SESSION_BAND_PCT)

    low_clamped = engine.compute_next_price(Decimal("100.00"), base, rng=rng)
    assert low_clamped >= base * (Decimal("1") - MAX_SESSION_BAND_PCT)


def test_advance_tick_updates_all_20_stocks_and_respects_interval(db_conn):
    engine = SimulatedMarketEngine()
    before = {
        r["symbol"]: float(r["current_price"])
        for r in db_conn.execute("SELECT symbol, current_price FROM stocks").fetchall()
    }

    snap1 = engine.advance_tick(db_conn, interval_seconds=4.0, force=True, seed=99)
    assert snap1["ticked"] is True
    assert snap1["tick_seq"] == 1
    assert snap1["is_demo"] is True
    assert "SIMULATED LIVE MARKET" in snap1["live_disclaimer"]
    assert len(snap1["stocks"]) == 20

    # Immediate call without force respects interval and does NOT mutate prices.
    snap2 = engine.advance_tick(db_conn, interval_seconds=4.0, force=False)
    assert snap2["ticked"] is False
    assert snap2["tick_seq"] == 1
    assert snap2["stocks"] == snap1["stocks"]

    after = {s["symbol"]: s["current_price"] for s in snap1["stocks"]}
    changed = sum(1 for sym in before if before[sym] != after[sym])
    assert changed >= 15  # Independent moves across catalog


def test_rate_limit_blocks_rapid_polling():
    engine = SimulatedMarketEngine()
    assert engine.check_rate_limit("user:1", min_gap_seconds=5.0) is True
    assert engine.check_rate_limit("user:1", min_gap_seconds=5.0) is False
    # Independent user key is allowed.
    assert engine.check_rate_limit("user:2", min_gap_seconds=5.0) is True
