# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Market catalog service for demo NSE stock exploration and history."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.repositories import stock_repo

STOCK_RANGE_DAYS: dict[str, int | None] = {
    "7D": 7,
    "1M": 30,
    "3M": 90,
    "6M": 180,
    "1Y": 365,
    "ALL": None,
}


def enrich_stock(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    curr = Decimal(str(item["current_price"]))
    prev = Decimal(str(item["previous_close"]))
    change = (curr - prev).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    change_pct = (
        ((curr - prev) / prev * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if prev > 0
        else Decimal("0.00")
    )
    item["day_change"] = change
    item["day_change_pct"] = change_pct
    item["is_demo"] = bool(item.get("is_demo", 1))
    return item


def browse_stocks(
    conn: sqlite3.Connection,
    *,
    query: str = "",
    sector: str = "",
    sort_by: str = "symbol",
    sort_dir: str = "asc",
    page: int = 1,
    per_page: int = 12,
) -> dict[str, Any]:
    rows, total, safe_key, safe_dir = stock_repo.search_stocks(
        conn,
        query=query,
        sector=sector,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        per_page=per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {
        "stocks": [enrich_stock(r) for r in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
        "sort_by": safe_key,
        "sort_dir": safe_dir,
        "sectors": stock_repo.list_sectors(conn),
    }


def get_stock_detail(conn: sqlite3.Connection, symbol: str) -> dict[str, Any] | None:
    row = stock_repo.get_by_symbol(conn, symbol)
    if row is None:
        return None
    return enrich_stock(row)


def get_stock_history_series(
    conn: sqlite3.Connection,
    stock_id: int,
    range_key: str = "6M",
) -> dict[str, Any]:
    normalized = (range_key or "6M").strip().upper()
    if normalized not in STOCK_RANGE_DAYS:
        normalized = "6M"
    days_back = STOCK_RANGE_DAYS[normalized]
    since_date = (
        (date.today() - timedelta(days=days_back)).isoformat()
        if days_back is not None
        else None
    )
    rows = stock_repo.get_price_history(conn, stock_id, since_date=since_date)
    labels = [str(r["price_date"]) for r in rows]
    prices = [float(r["close_price"]) for r in rows]
    pct_change = 0.0
    if len(prices) >= 2 and prices[0] > 0:
        pct_change = round(((prices[-1] - prices[0]) / prices[0]) * 100.0, 2)

    return {
        "range": normalized,
        "labels": labels,
        "prices": prices,
        "period_change_pct": pct_change,
        "has_data": len(labels) > 0,
    }
