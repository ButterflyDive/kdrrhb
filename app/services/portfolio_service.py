# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Decimal-accurate portfolio valuation, holdings replay, and performance engine."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.repositories import stock_repo, transaction_repo

ZERO = Decimal("0")
CENT = Decimal("0.01")
QTY_QUANT = Decimal("0.0001")
EPSILON = Decimal("0.000001")

RANGE_DAYS: dict[str, int | None] = {
    "7D": 7,
    "1M": 30,
    "3M": 90,
    "6M": 180,
    "1Y": 365,
    "ALL": None,
}


def _d(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value if value is not None else 0))


def _q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _q4(value: Decimal) -> Decimal:
    return value.quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def replay_stock_ledger(transactions: list[dict[str, Any]]) -> dict[str, Decimal]:
    """Replay chronologically ordered BUY/SELL records using weighted-average cost.

    Raises ValueError if any SELL exceeds currently available shares.
    """
    shares = ZERO
    cost_basis = ZERO
    realized_pnl = ZERO
    total_bought_cost = ZERO
    total_fees = ZERO

    for tx in transactions:
        tx_type = str(tx["tx_type"]).upper()
        qty = _d(tx["quantity"])
        price = _d(tx["price_per_share"])
        fees = _d(tx.get("fees", 0))

        total_fees += fees

        if tx_type == "BUY":
            gross = qty * price + fees
            shares += qty
            cost_basis += gross
            total_bought_cost += gross
        elif tx_type == "SELL":
            if qty > shares + EPSILON:
                raise ValueError(
                    f"Insufficient shares: trying to sell {_q4(qty)} with only {_q4(shares)} available "
                    f"on {tx.get('tx_date', 'unknown date')}."
                )
            avg_cost = cost_basis / shares if shares > ZERO else ZERO
            # Snap exact full exit to avoid residual floating/decimal dust.
            if abs(shares - qty) <= EPSILON:
                cost_removed = cost_basis
                shares = ZERO
                cost_basis = ZERO
            else:
                cost_removed = avg_cost * qty
                shares -= qty
                cost_basis -= cost_removed
            proceeds = qty * price - fees
            realized_pnl += proceeds - cost_removed
        else:
            raise ValueError(f"Unsupported transaction type: {tx_type}")

    avg_cost = (cost_basis / shares) if shares > EPSILON else ZERO
    return {
        "shares": _q4(shares),
        "cost_basis": _q2(cost_basis),
        "avg_cost": _q2(avg_cost),
        "realized_pnl": _q2(realized_pnl),
        "total_bought_cost": _q2(total_bought_cost),
        "total_fees": _q2(total_fees),
    }


def compute_portfolio_summary(
    transactions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute complete holdings, KPIs, and allocation from raw transaction records."""
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    stock_meta: dict[int, dict[str, Any]] = {}

    # Guarantee chronological ordering before replay.
    sorted_tx = sorted(transactions, key=lambda t: (str(t["tx_date"]), int(t["id"])))
    for tx in sorted_tx:
        sid = int(tx["stock_id"])
        grouped[sid].append(tx)
        stock_meta[sid] = tx

    holdings: list[dict[str, Any]] = []
    closed_positions: list[dict[str, Any]] = []

    total_invested = ZERO
    total_current_value = ZERO
    total_realized_pnl = ZERO
    total_unrealized_pnl = ZERO
    total_day_change = ZERO
    total_fees = ZERO

    for sid, tx_list in grouped.items():
        meta = stock_meta[sid]
        ledger = replay_stock_ledger(tx_list)
        shares = ledger["shares"]
        cost_basis = ledger["cost_basis"]
        avg_cost = ledger["avg_cost"]
        realized = ledger["realized_pnl"]
        total_realized_pnl += realized
        total_fees += ledger["total_fees"]

        current_price = _d(meta["current_price"])
        prev_close = _d(meta["previous_close"])

        if shares > EPSILON:
            market_value = _q2(shares * current_price)
            unrealized = _q2(market_value - cost_basis)
            return_pct = (
                _q2((unrealized / cost_basis) * Decimal("100"))
                if cost_basis > ZERO
                else ZERO
            )
            day_change = _q2(shares * (current_price - prev_close))
            day_change_pct = (
                _q2(((current_price - prev_close) / prev_close) * Decimal("100"))
                if prev_close > ZERO
                else ZERO
            )
            total_invested += cost_basis
            total_current_value += market_value
            total_unrealized_pnl += unrealized
            total_day_change += day_change

            holdings.append(
                {
                    "stock_id": sid,
                    "symbol": str(meta["symbol"]),
                    "company_name": str(meta["company_name"]),
                    "sector": str(meta["sector"]),
                    "exchange": str(meta.get("exchange", "NSE")),
                    "shares": shares,
                    "avg_cost": avg_cost,
                    "current_price": _q2(current_price),
                    "previous_close": _q2(prev_close),
                    "invested": cost_basis,
                    "current_value": market_value,
                    "unrealized_pnl": unrealized,
                    "realized_pnl": realized,
                    "total_pnl": _q2(unrealized + realized),
                    "return_pct": return_pct,
                    "day_change": day_change,
                    "day_change_pct": day_change_pct,
                    "allocation_pct": ZERO,
                }
            )
        else:
            closed_positions.append(
                {
                    "stock_id": sid,
                    "symbol": str(meta["symbol"]),
                    "company_name": str(meta["company_name"]),
                    "sector": str(meta["sector"]),
                    "realized_pnl": realized,
                }
            )

    # Calculate allocation percentages & sort holdings by market value descending.
    sector_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for item in holdings:
        if total_current_value > ZERO:
            item["allocation_pct"] = _q2(
                (item["current_value"] / total_current_value) * Decimal("100")
            )
        sector_totals[item["sector"]] += item["current_value"]

    holdings.sort(key=lambda h: h["current_value"], reverse=True)

    sector_allocation: list[dict[str, Any]] = []
    for sector, val in sorted(sector_totals.items(), key=lambda pair: pair[1], reverse=True):
        pct = (
            _q2((val / total_current_value) * Decimal("100"))
            if total_current_value > ZERO
            else ZERO
        )
        sector_allocation.append(
            {"sector": sector, "value": _q2(val), "pct": pct}
        )

    total_pnl = _q2(total_unrealized_pnl + total_realized_pnl)
    total_return_pct = (
        _q2((total_unrealized_pnl / total_invested) * Decimal("100"))
        if total_invested > ZERO
        else ZERO
    )
    prev_total = total_current_value - total_day_change
    day_change_pct = (
        _q2((total_day_change / prev_total) * Decimal("100"))
        if prev_total > ZERO
        else ZERO
    )

    best_performer = max(holdings, key=lambda h: h["return_pct"]) if holdings else None
    worst_performer = min(holdings, key=lambda h: h["return_pct"]) if holdings else None
    top_holdings = holdings[:5]
    comparison_series = [
        {
            "label": h["symbol"],
            "invested": float(h["invested"]),
            "current_value": float(h["current_value"]),
        }
        for h in holdings[:8]
    ]

    return {
        "kpis": {
            "total_invested": _q2(total_invested),
            "current_value": _q2(total_current_value),
            "unrealized_pnl": _q2(total_unrealized_pnl),
            "realized_pnl": _q2(total_realized_pnl),
            "total_pnl": total_pnl,
            "return_pct": total_return_pct,
            "day_change": _q2(total_day_change),
            "day_change_pct": day_change_pct,
            "holdings_count": len(holdings),
            "transaction_count": len(sorted_tx),
            "total_fees": _q2(total_fees),
        },
        "holdings": holdings,
        "top_holdings": top_holdings,
        "best_performer": best_performer,
        "worst_performer": worst_performer,
        "comparison_series": comparison_series,
        "closed_positions": closed_positions,
        "stock_allocation": [
            {
                "label": h["symbol"],
                "name": h["company_name"],
                "value": float(h["current_value"]),
                "pct": float(h["allocation_pct"]),
            }
            for h in holdings
        ],
        "sector_allocation": [
            {
                "label": s["sector"],
                "value": float(s["value"]),
                "pct": float(s["pct"]),
            }
            for s in sector_allocation
        ],
    }


def get_user_portfolio(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    tx_rows = transaction_repo.list_all_for_user(conn, user_id)
    return compute_portfolio_summary(tx_rows)


def compute_available_shares(
    conn: sqlite3.Connection,
    user_id: int,
    stock_id: int,
    exclude_tx_id: int | None = None,
) -> Decimal:
    rows = transaction_repo.list_for_user_stock(conn, user_id, stock_id)
    if exclude_tx_id is not None:
        rows = [r for r in rows if int(r["id"]) != exclude_tx_id]
    if not rows:
        return ZERO
    return replay_stock_ledger(rows)["shares"]


def build_performance_series(
    conn: sqlite3.Connection,
    user_id: int,
    range_key: str = "6M",
) -> dict[str, Any]:
    """Build daily historical portfolio value vs cost basis curve for Chart.js."""
    normalized_range = (range_key or "6M").strip().upper()
    if normalized_range not in RANGE_DAYS:
        normalized_range = "6M"

    tx_rows = transaction_repo.list_all_for_user(conn, user_id)
    if not tx_rows:
        return {
            "range": normalized_range,
            "labels": [],
            "portfolio_values": [],
            "cost_basis": [],
            "pnl_values": [],
            "has_data": False,
        }

    stock_ids = sorted({int(t["stock_id"]) for t in tx_rows})
    earliest_tx_date = str(tx_rows[0]["tx_date"])
    days_back = RANGE_DAYS[normalized_range]

    if days_back is None:
        since_date = earliest_tx_date
    else:
        cutoff = (date.today() - timedelta(days=days_back)).isoformat()
        since_date = max(cutoff, earliest_tx_date)

    # Fetch full history from earliest tx date so forward-filled prices stay accurate.
    history_rows = stock_repo.get_history_for_stocks(conn, stock_ids, since_date=earliest_tx_date)
    price_by_stock_date: dict[int, dict[str, Decimal]] = defaultdict(dict)
    all_dates_set: set[str] = set()

    for row in history_rows:
        sid = int(row["stock_id"])
        pdate = str(row["price_date"])
        price_by_stock_date[sid][pdate] = _d(row["close_price"])
        if pdate >= since_date:
            all_dates_set.add(pdate)

    # Include transaction dates in the range and today.
    for tx in tx_rows:
        txd = str(tx["tx_date"])
        if txd >= since_date:
            all_dates_set.add(txd)
    today_iso = date.today().isoformat()
    if today_iso >= since_date:
        all_dates_set.add(today_iso)

    sorted_dates = sorted(all_dates_set)
    if not sorted_dates:
        return {
            "range": normalized_range,
            "labels": [],
            "portfolio_values": [],
            "cost_basis": [],
            "pnl_values": [],
            "has_data": False,
        }

    # Pre-seed latest known price before since_date using current price fallback if missing.
    current_prices: dict[int, Decimal] = {}
    for tx in tx_rows:
        current_prices[int(tx["stock_id"])] = _d(tx["current_price"])

    last_known_price: dict[int, Decimal] = {}
    for sid in stock_ids:
        prior = [d for d in sorted(price_by_stock_date[sid].keys()) if d < since_date]
        if prior:
            last_known_price[sid] = price_by_stock_date[sid][prior[-1]]

    # Walk chronologically through transactions and dates.
    tx_idx = 0
    n_tx = len(tx_rows)
    shares_by_stock: dict[int, Decimal] = defaultdict(lambda: ZERO)
    cost_by_stock: dict[int, Decimal] = defaultdict(lambda: ZERO)

    labels: list[str] = []
    values: list[float] = []
    costs: list[float] = []
    pnls: list[float] = []

    for d_str in sorted_dates:
        # Apply all transactions up to and including d_str.
        while tx_idx < n_tx and str(tx_rows[tx_idx]["tx_date"]) <= d_str:
            tx = tx_rows[tx_idx]
            sid = int(tx["stock_id"])
            qty = _d(tx["quantity"])
            price = _d(tx["price_per_share"])
            fees = _d(tx.get("fees", 0))
            if tx["tx_type"] == "BUY":
                shares_by_stock[sid] += qty
                cost_by_stock[sid] += qty * price + fees
            else:
                sh = shares_by_stock[sid]
                cb = cost_by_stock[sid]
                if abs(sh - qty) <= EPSILON:
                    shares_by_stock[sid] = ZERO
                    cost_by_stock[sid] = ZERO
                elif sh > ZERO:
                    avg_cost = cb / sh
                    shares_by_stock[sid] = sh - qty
                    cost_by_stock[sid] = max(ZERO, cb - avg_cost * qty)
            last_known_price.setdefault(sid, price)
            tx_idx += 1

        # Update price cache for d_str.
        for sid in stock_ids:
            if d_str in price_by_stock_date[sid]:
                last_known_price[sid] = price_by_stock_date[sid][d_str]
            elif d_str == today_iso:
                last_known_price[sid] = current_prices[sid]

        total_val = ZERO
        total_cost = ZERO
        for sid in stock_ids:
            sh = shares_by_stock[sid]
            if sh > EPSILON:
                px = last_known_price.get(sid, current_prices[sid])
                total_val += sh * px
                total_cost += cost_by_stock[sid]

        if total_cost > ZERO or total_val > ZERO or labels:
            labels.append(d_str)
            v = float(_q2(total_val))
            c = float(_q2(total_cost))
            values.append(v)
            costs.append(c)
            pnls.append(float(_q2(total_val - total_cost)))

    return {
        "range": normalized_range,
        "labels": labels,
        "portfolio_values": values,
        "cost_basis": costs,
        "pnl_values": pnls,
        "has_data": len(labels) > 0,
    }
