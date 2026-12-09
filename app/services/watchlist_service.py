# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
"""Watchlist service with duplicate guards and target-price analytics."""

from __future__ import annotations

import sqlite3
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.repositories import audit_repo, stock_repo, watchlist_repo
from app.services import notification_service
from app.utils.validators import (
    ValidationError,
    validate_decimal,
    validate_notes,
    validate_symbol,
)


def _enrich_item(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    curr = Decimal(str(item["current_price"]))
    prev = Decimal(str(item["previous_close"]))
    day_change = (curr - prev).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    day_change_pct = (
        ((curr - prev) / prev * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if prev > 0
        else Decimal("0.00")
    )
    item["day_change"] = day_change
    item["day_change_pct"] = day_change_pct

    target_raw = item.get("target_price")
    if target_raw is not None:
        target = Decimal(str(target_raw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        diff = (target - curr).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        diff_pct = (
            ((target - curr) / curr * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if curr > 0
            else Decimal("0.00")
        )
        item["target_price"] = target
        item["target_diff"] = diff
        item["target_diff_pct"] = diff_pct
        item["target_status"] = "reached" if curr >= target else "watching"
    else:
        item["target_diff"] = None
        item["target_diff_pct"] = None
        item["target_status"] = "none"
    return item


def get_user_watchlist(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    query: str = "",
    status: str = "",
    sort_by: str = "symbol",
    sort_dir: str = "asc",
) -> list[dict[str, Any]]:
    rows = watchlist_repo.list_for_user(conn, user_id)
    enriched = [_enrich_item(r) for r in rows]

    q_clean = query.strip().lower()
    if q_clean:
        enriched = [
            i for i in enriched
            if q_clean in str(i["symbol"]).lower()
            or q_clean in str(i["company_name"]).lower()
            or q_clean in str(i["sector"]).lower()
        ]

    st_clean = status.strip().lower()
    if st_clean in {"reached", "watching", "none"}:
        enriched = [i for i in enriched if i["target_status"] == st_clean]

    sort_key = (sort_by or "symbol").strip().lower()
    reverse = (sort_dir or "asc").strip().lower() == "desc"

    def _key(item: dict[str, Any]):
        if sort_key == "price":
            return float(item["current_price"])
        if sort_key == "change":
            return float(item["day_change_pct"])
        if sort_key == "target":
            return float(item["target_price"]) if item["target_price"] is not None else -1.0
        if sort_key == "distance":
            return float(item["target_diff_pct"]) if item["target_diff_pct"] is not None else 999999.0
        return str(item["symbol"])

    enriched.sort(key=_key, reverse=reverse)
    return enriched


def compute_watchlist_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(items)
    reached = sum(1 for i in items if i["target_status"] == "reached")
    watching = sum(1 for i in items if i["target_status"] == "watching")
    no_target = sum(1 for i in items if i["target_status"] == "none")
    avg_day_pct = (
        sum((i["day_change_pct"] for i in items), Decimal("0")) / Decimal(total)
        if total > 0
        else Decimal("0.00")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "total": total,
        "reached": reached,
        "watching": watching,
        "no_target": no_target,
        "avg_day_pct": avg_day_pct,
    }


def add_to_watchlist(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    symbol: str,
    target_price: str | float | Decimal | None = None,
    notes: str | None = "",
    ip_address: str = "",
) -> dict[str, Any]:
    clean_symbol = validate_symbol(symbol)
    stock = stock_repo.get_by_symbol(conn, clean_symbol)
    if stock is None:
        raise ValidationError("symbol", f"Stock symbol '{clean_symbol}' was not found.")

    if watchlist_repo.get_by_user_and_stock(conn, user_id, int(stock["id"])) is not None:
        raise ValidationError("symbol", f"{clean_symbol} is already in your watchlist.")

    parsed_target: float | None = None
    if target_price is not None and str(target_price).strip() != "":
        dec = validate_decimal(
            target_price,
            field="target_price",
            label="Target price",
            strictly_positive=True,
            max_value=Decimal("10000000"),
            places=2,
        )
        parsed_target = float(dec)

    clean_notes = validate_notes(notes, max_len=250, field="notes")
    created = watchlist_repo.add_item(
        conn,
        user_id=user_id,
        stock_id=int(stock["id"]),
        target_price=parsed_target,
        notes=clean_notes,
    )
    audit_repo.record(
        conn,
        action="WATCHLIST_ADDED",
        actor_user_id=user_id,
        target_type="watchlist",
        target_id=int(created["id"]),
        details=f"Added {clean_symbol} to watchlist",
        ip_address=ip_address,
    )
    enriched = _enrich_item(created)
    if enriched["target_status"] == "reached":
        notification_service.check_and_notify_watchlist_targets(conn, user_id=user_id)
    return enriched


def update_watchlist_item(
    conn: sqlite3.Connection,
    item_id: int,
    user_id: int,
    *,
    target_price: str | float | Decimal | None,
    notes: str | None = "",
    ip_address: str = "",
) -> dict[str, Any]:
    existing = watchlist_repo.get_by_id_for_user(conn, item_id, user_id)
    if existing is None:
        raise LookupError("Watchlist item not found.")

    parsed_target: float | None = None
    if target_price is not None and str(target_price).strip() != "":
        dec = validate_decimal(
            target_price,
            field="target_price",
            label="Target price",
            strictly_positive=True,
            max_value=Decimal("10000000"),
            places=2,
        )
        parsed_target = float(dec)

    clean_notes = validate_notes(notes, max_len=250, field="notes")
    updated = watchlist_repo.update_item(
        conn,
        item_id,
        user_id,
        target_price=parsed_target,
        notes=clean_notes,
    )
    if updated is None:
        raise LookupError("Watchlist item not found.")

    audit_repo.record(
        conn,
        action="WATCHLIST_UPDATED",
        actor_user_id=user_id,
        target_type="watchlist",
        target_id=item_id,
        details=f"Updated {existing['symbol']} target={parsed_target}",
        ip_address=ip_address,
    )
    enriched = _enrich_item(updated)
    if enriched["target_status"] == "reached":
        notification_service.check_and_notify_watchlist_targets(conn, user_id=user_id)
    return enriched


def remove_from_watchlist(
    conn: sqlite3.Connection,
    item_id: int,
    user_id: int,
    *,
    ip_address: str = "",
) -> None:
    existing = watchlist_repo.get_by_id_for_user(conn, item_id, user_id)
    if existing is None:
        raise LookupError("Watchlist item not found.")

    deleted = watchlist_repo.delete_item(conn, item_id, user_id)
    if not deleted:
        raise LookupError("Watchlist item not found.")

    audit_repo.record(
        conn,
        action="WATCHLIST_REMOVED",
        actor_user_id=user_id,
        target_type="watchlist",
        target_id=item_id,
        details=f"Removed {existing['symbol']} from watchlist",
        ip_address=ip_address,
    )
