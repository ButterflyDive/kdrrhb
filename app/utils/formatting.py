# free signals: https://194-242-56-10.sslip.io/m/gh
"""Formatting helpers and Jinja2 template filters."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Flask

from app.config import SUPPORTED_CURRENCIES


def _to_decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value if value is not None else 0))
    except InvalidOperation:
        return Decimal("0")


def _group_indian(int_str: str) -> str:
    """Format digits using Indian numbering grouping (e.g. 12,34,567)."""
    if len(int_str) <= 3:
        return int_str
    last_three = int_str[-3:]
    rest = int_str[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last_three


def _group_international(int_str: str) -> str:
    return f"{int(int_str):,}"


def format_currency(
    value: object,
    currency: str = "INR",
    signed: bool = False,
    decimals: int = 2,
) -> str:
    """Format a monetary amount with currency symbol and proper grouping."""
    amount = _to_decimal(value).quantize(Decimal("1").scaleb(-decimals), rounding=ROUND_HALF_UP)
    symbol = SUPPORTED_CURRENCIES.get(currency.upper(), SUPPORTED_CURRENCIES["INR"])["symbol"]
    is_negative = amount < 0
    abs_amount = abs(amount)
    formatted_fixed = f"{abs_amount:.{decimals}f}"
    int_part, _, frac_part = formatted_fixed.partition(".")

    grouped = _group_indian(int_part) if currency.upper() == "INR" else _group_international(int_part)
    number_text = f"{grouped}.{frac_part}" if decimals > 0 else grouped

    if is_negative:
        return f"-{symbol}{number_text}"
    if signed and amount > 0:
        return f"+{symbol}{number_text}"
    return f"{symbol}{number_text}"


def format_percent(value: object, signed: bool = True, decimals: int = 2) -> str:
    pct = _to_decimal(value).quantize(Decimal("1").scaleb(-decimals), rounding=ROUND_HALF_UP)
    if signed and pct > 0:
        return f"+{pct:.{decimals}f}%"
    return f"{pct:.{decimals}f}%"


def format_qty(value: object) -> str:
    qty = _to_decimal(value).normalize()
    text = format(qty, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def format_date(value: object) -> str:
    if not value:
        return "—"
    raw = str(value).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y")
    except ValueError:
        return raw


def format_datetime(value: object) -> str:
    if not value:
        return "—"
    raw = str(value).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return raw


def format_market_cap(value_cr: object) -> str:
    val = _to_decimal(value_cr)
    if val >= Decimal("100000"):
        return f"₹{(val / Decimal('100000')).quantize(Decimal('0.01'))}L Cr"
    if val >= Decimal("1000"):
        return f"₹{_group_indian(str(int(val)))} Cr"
    return f"₹{val.quantize(Decimal('0.1'))} Cr"


def register_filters(app: Flask) -> None:
    app.jinja_env.filters["currency"] = format_currency
    app.jinja_env.filters["percent"] = format_percent
    app.jinja_env.filters["qty"] = format_qty
    app.jinja_env.filters["date_short"] = format_date
    app.jinja_env.filters["datetime_short"] = format_datetime
    app.jinja_env.filters["market_cap"] = format_market_cap
