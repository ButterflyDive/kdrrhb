# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Unit tests for Decimal weighted-average cost basis, P&L, and KPI math."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.services.portfolio_service import compute_portfolio_summary, replay_stock_ledger


def test_weighted_average_cost_and_partial_sell():
    txs = [
        {"id": 1, "tx_type": "BUY", "quantity": "10", "price_per_share": "100.00", "fees": "10.00", "tx_date": "2026-01-01"},
        {"id": 2, "tx_type": "BUY", "quantity": "10", "price_per_share": "200.00", "fees": "10.00", "tx_date": "2026-02-01"},
        # Total shares = 20, total cost = 1010 + 2010 = 3020, avg cost = 151.00
        {"id": 3, "tx_type": "SELL", "quantity": "5", "price_per_share": "250.00", "fees": "5.00", "tx_date": "2026-03-01"},
        # Proceeds = 1245, cost removed = 5 * 151 = 755, realized P&L = 490.00
        # Remaining = 15 shares, cost basis = 2265.00, avg cost = 151.00
    ]
    res = replay_stock_ledger(txs)
    assert res["shares"] == Decimal("15.0000")
    assert res["cost_basis"] == Decimal("2265.00")
    assert res["avg_cost"] == Decimal("151.00")
    assert res["realized_pnl"] == Decimal("490.00")
    assert res["total_fees"] == Decimal("25.00")


def test_full_exit_and_rebuy_resets_cost_basis():
    txs = [
        {"id": 1, "tx_type": "BUY", "quantity": "4", "price_per_share": "500.00", "fees": "0", "tx_date": "2026-01-10"},
        {"id": 2, "tx_type": "SELL", "quantity": "4", "price_per_share": "600.00", "fees": "0", "tx_date": "2026-02-10"},
        {"id": 3, "tx_type": "BUY", "quantity": "3", "price_per_share": "700.00", "fees": "0", "tx_date": "2026-03-10"},
    ]
    res = replay_stock_ledger(txs)
    assert res["shares"] == Decimal("3.0000")
    assert res["cost_basis"] == Decimal("2100.00")
    assert res["avg_cost"] == Decimal("700.00")
    assert res["realized_pnl"] == Decimal("400.00")


def test_rejects_oversell_chronologically():
    txs = [
        {"id": 1, "tx_type": "BUY", "quantity": "5", "price_per_share": "100.00", "fees": "0", "tx_date": "2026-01-10"},
        {"id": 2, "tx_type": "SELL", "quantity": "6", "price_per_share": "120.00", "fees": "0", "tx_date": "2026-01-15"},
    ]
    with pytest.raises(ValueError, match="Insufficient shares"):
        replay_stock_ledger(txs)


def test_decimal_fractional_precision_and_allocation():
    txs = [
        {
            "id": 1,
            "stock_id": 1,
            "symbol": "TCS",
            "company_name": "TCS Ltd",
            "sector": "Information Technology",
            "exchange": "NSE",
            "tx_type": "BUY",
            "quantity": "0.1",
            "price_per_share": "1000.00",
            "fees": "0",
            "tx_date": "2026-01-01",
            "current_price": 1200.00,
            "previous_close": 1100.00,
        },
        {
            "id": 2,
            "stock_id": 1,
            "symbol": "TCS",
            "company_name": "TCS Ltd",
            "sector": "Information Technology",
            "exchange": "NSE",
            "tx_type": "BUY",
            "quantity": "0.2",
            "price_per_share": "1000.00",
            "fees": "0",
            "tx_date": "2026-01-02",
            "current_price": 1200.00,
            "previous_close": 1100.00,
        },
        {
            "id": 3,
            "stock_id": 2,
            "symbol": "HDFCBANK",
            "company_name": "HDFC Bank",
            "sector": "Banking & Finance",
            "exchange": "NSE",
            "tx_type": "BUY",
            "quantity": "1",
            "price_per_share": "1000.00",
            "fees": "0",
            "tx_date": "2026-01-03",
            "current_price": 1440.00,
            "previous_close": 1440.00,
        },
    ]
    summary = compute_portfolio_summary(txs)
    kpis = summary["kpis"]
    # TCS: 0.3 shares * 1200 = 360 (cost 300), HDFC: 1 * 1440 = 1440 (cost 1000)
    assert kpis["total_invested"] == Decimal("1300.00")
    assert kpis["current_value"] == Decimal("1800.00")
    assert kpis["unrealized_pnl"] == Decimal("500.00")
    assert kpis["total_pnl"] == Decimal("500.00")
    assert kpis["return_pct"] == Decimal("38.46")
    assert kpis["day_change"] == Decimal("30.00")
    assert kpis["holdings_count"] == 2
    assert sum(item["pct"] for item in summary["stock_allocation"]) == pytest.approx(100.0, abs=0.02)
