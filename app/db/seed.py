# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Idempotent demo seed data for Indian NSE stocks and 1-year price history.

All prices are simulated demo values strictly for educational/portfolio tracking use.
"""

from __future__ import annotations

import hashlib
import math
import random
import sqlite3
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

DEMO_NSE_STOCKS: list[dict[str, object]] = [
    {
        "symbol": "RELIANCE",
        "company_name": "Reliance Industries Ltd",
        "sector": "Energy & Conglomerate",
        "exchange": "NSE",
        "base_price": 1295.40,
        "market_cap_cr": 1752000,
        "drift": 0.00045,
        "volatility": 0.015,
        "description": "Diversified Indian conglomerate spanning refining, petrochemicals, telecom, and retail.",
    },
    {
        "symbol": "TCS",
        "company_name": "Tata Consultancy Services Ltd",
        "sector": "Information Technology",
        "exchange": "NSE",
        "base_price": 4120.75,
        "market_cap_cr": 1490000,
        "drift": 0.00038,
        "volatility": 0.014,
        "description": "Global IT services, consulting, and enterprise digital solutions provider.",
    },
    {
        "symbol": "HDFCBANK",
        "company_name": "HDFC Bank Ltd",
        "sector": "Banking & Finance",
        "exchange": "NSE",
        "base_price": 1768.25,
        "market_cap_cr": 1351000,
        "drift": 0.00042,
        "volatility": 0.013,
        "description": "India's largest private sector bank offering retail and wholesale banking services.",
    },
    {
        "symbol": "INFY",
        "company_name": "Infosys Ltd",
        "sector": "Information Technology",
        "exchange": "NSE",
        "base_price": 1886.60,
        "market_cap_cr": 783000,
        "drift": 0.00050,
        "volatility": 0.016,
        "description": "Next-generation digital services and consulting enterprise headquartered in Bengaluru.",
    },
    {
        "symbol": "ICICIBANK",
        "company_name": "ICICI Bank Ltd",
        "sector": "Banking & Finance",
        "exchange": "NSE",
        "base_price": 1312.80,
        "market_cap_cr": 924000,
        "drift": 0.00060,
        "volatility": 0.014,
        "description": "Leading private sector financial institution serving retail and corporate clients.",
    },
    {
        "symbol": "HINDUNILVR",
        "company_name": "Hindustan Unilever Ltd",
        "sector": "Consumer Goods",
        "exchange": "NSE",
        "base_price": 2418.90,
        "market_cap_cr": 568000,
        "drift": 0.00018,
        "volatility": 0.011,
        "description": "Fast-moving consumer goods leader across home care, beauty, and foods.",
    },
    {
        "symbol": "ITC",
        "company_name": "ITC Ltd",
        "sector": "Consumer Goods",
        "exchange": "NSE",
        "base_price": 472.35,
        "market_cap_cr": 591000,
        "drift": 0.00034,
        "volatility": 0.012,
        "description": "Multi-business enterprise spanning FMCG, paperboards, agri-business, and hospitality.",
    },
    {
        "symbol": "SBIN",
        "company_name": "State Bank of India",
        "sector": "Banking & Finance",
        "exchange": "NSE",
        "base_price": 846.50,
        "market_cap_cr": 755000,
        "drift": 0.00052,
        "volatility": 0.018,
        "description": "India's largest public sector bank with a nationwide banking network.",
    },
    {
        "symbol": "BHARTIARTL",
        "company_name": "Bharti Airtel Ltd",
        "sector": "Telecom",
        "exchange": "NSE",
        "base_price": 1612.10,
        "market_cap_cr": 962000,
        "drift": 0.00068,
        "volatility": 0.015,
        "description": "Integrated telecommunications operator serving mobile, broadband, and enterprise segments.",
    },
    {
        "symbol": "LT",
        "company_name": "Larsen & Toubro Ltd",
        "sector": "Infrastructure",
        "exchange": "NSE",
        "base_price": 3648.40,
        "market_cap_cr": 502000,
        "drift": 0.00055,
        "volatility": 0.015,
        "description": "Engineering, procurement, construction, and technology conglomerate.",
    },
    {
        "symbol": "KOTAKBANK",
        "company_name": "Kotak Mahindra Bank Ltd",
        "sector": "Banking & Finance",
        "exchange": "NSE",
        "base_price": 1794.00,
        "market_cap_cr": 356000,
        "drift": 0.00028,
        "volatility": 0.014,
        "description": "Private banking and financial services group covering wealth, lending, and insurance.",
    },
    {
        "symbol": "AXISBANK",
        "company_name": "Axis Bank Ltd",
        "sector": "Banking & Finance",
        "exchange": "NSE",
        "base_price": 1164.75,
        "market_cap_cr": 360000,
        "drift": 0.00040,
        "volatility": 0.016,
        "description": "Major Indian private sector bank focused on retail, SME, and corporate banking.",
    },
    {
        "symbol": "ASIANPAINT",
        "company_name": "Asian Paints Ltd",
        "sector": "Consumer Goods",
        "exchange": "NSE",
        "base_price": 2482.30,
        "market_cap_cr": 238000,
        "drift": -0.00012,
        "volatility": 0.015,
        "description": "India's premier decorative and industrial coatings manufacturer.",
    },
    {
        "symbol": "MARUTI",
        "company_name": "Maruti Suzuki India Ltd",
        "sector": "Automobiles",
        "exchange": "NSE",
        "base_price": 11890.00,
        "market_cap_cr": 374000,
        "drift": 0.00044,
        "volatility": 0.016,
        "description": "India's largest passenger vehicle manufacturer and exporter.",
    },
    {
        "symbol": "SUNPHARMA",
        "company_name": "Sun Pharmaceutical Industries Ltd",
        "sector": "Healthcare & Pharma",
        "exchange": "NSE",
        "base_price": 1824.65,
        "market_cap_cr": 438000,
        "drift": 0.00062,
        "volatility": 0.013,
        "description": "Specialty pharmaceutical company with global manufacturing and R&D operations.",
    },
    {
        "symbol": "TITAN",
        "company_name": "Titan Company Ltd",
        "sector": "Consumer Discretionary",
        "exchange": "NSE",
        "base_price": 3412.20,
        "market_cap_cr": 303000,
        "drift": 0.00032,
        "volatility": 0.016,
        "description": "Lifestyle retailer leading India's jewellery, watches, and eyewear categories.",
    },
    {
        "symbol": "BAJFINANCE",
        "company_name": "Bajaj Finance Ltd",
        "sector": "Banking & Finance",
        "exchange": "NSE",
        "base_price": 7145.50,
        "market_cap_cr": 442000,
        "drift": 0.00036,
        "volatility": 0.019,
        "description": "Diversified non-banking financial company specializing in consumer lending.",
    },
    {
        "symbol": "WIPRO",
        "company_name": "Wipro Ltd",
        "sector": "Information Technology",
        "exchange": "NSE",
        "base_price": 304.80,
        "market_cap_cr": 319000,
        "drift": 0.00030,
        "volatility": 0.017,
        "description": "Global technology services and cloud transformation consulting firm.",
    },
    {
        "symbol": "NTPC",
        "company_name": "NTPC Ltd",
        "sector": "Energy & Utilities",
        "exchange": "NSE",
        "base_price": 388.45,
        "market_cap_cr": 376000,
        "drift": 0.00048,
        "volatility": 0.016,
        "description": "India's largest power generation utility expanding into renewable energy.",
    },
    {
        "symbol": "TATAMOTORS",
        "company_name": "Tata Motors Ltd",
        "sector": "Automobiles",
        "exchange": "NSE",
        "base_price": 842.15,
        "market_cap_cr": 310000,
        "drift": 0.00042,
        "volatility": 0.022,
        "description": "Global automaker manufacturing passenger, electric, and commercial vehicles.",
    },
]


def _round_price(value: float) -> float:
    return float(Decimal(str(max(value, 1.0))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _trading_days(end_date: date, days_back: int = 365) -> list[date]:
    """Generate deterministic weekday dates over the past `days_back` calendar days."""
    start = end_date - timedelta(days=days_back)
    current = start
    result: list[date] = []
    while current <= end_date:
        if current.weekday() < 5:  # Monday–Friday
            result.append(current)
        current += timedelta(days=1)
    if not result:
        result.append(end_date)
    return result


def _deterministic_rng(symbol: str) -> random.Random:
    digest = hashlib.sha256(f"aurumledger-demo-{symbol}-v1".encode("utf-8")).digest()
    seed_int = int.from_bytes(digest[:8], "big")
    return random.Random(seed_int)


def generate_price_series(
    symbol: str,
    target_current_price: float,
    drift: float,
    volatility: float,
    dates: list[date],
) -> list[tuple[str, float]]:
    """Create a deterministic, realistic 1-year price path ending near target_current_price."""
    rng = _deterministic_rng(symbol)
    raw_values: list[float] = [1.0]
    for i in range(1, len(dates)):
        seasonal = 0.0018 * math.sin(i / 18.0)
        shock = rng.gauss(drift + seasonal, volatility)
        next_val = max(0.35, raw_values[-1] * (1.0 + shock))
        raw_values.append(next_val)

    scale = target_current_price / raw_values[-1]
    series: list[tuple[str, float]] = []
    for dt, raw in zip(dates, raw_values):
        series.append((dt.isoformat(), _round_price(raw * scale)))
    return series


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def seed_demo_data(conn: sqlite3.Connection, end_date: date | None = None) -> dict[str, int]:
    """Idempotently seed 20 NSE demo stocks and 1 year of deterministic price history."""
    ref_date = end_date or date.today()
    dates = _trading_days(ref_date, days_back=365)
    now_iso = utc_now_iso()

    stocks_inserted = 0
    history_inserted = 0

    for item in DEMO_NSE_STOCKS:
        symbol = str(item["symbol"])
        base_price = float(item["base_price"])
        drift = float(item["drift"])
        volatility = float(item["volatility"])
        series = generate_price_series(symbol, base_price, drift, volatility, dates)

        closes = [p for _, p in series]
        current_price = closes[-1]
        previous_close = closes[-2] if len(closes) >= 2 else current_price
        week52_high = max(closes)
        week52_low = min(closes)
        day_spread = max(current_price * 0.012, 0.5)
        day_high = _round_price(max(current_price, previous_close) + day_spread * 0.55)
        day_low = _round_price(max(1.0, min(current_price, previous_close) - day_spread * 0.45))

        existing = conn.execute(
            "SELECT id FROM stocks WHERE symbol = ?",
            (symbol,),
        ).fetchone()

        if existing is None:
            cursor = conn.execute(
                """
                INSERT INTO stocks (
                    symbol, company_name, sector, exchange,
                    current_price, previous_close, day_high, day_low,
                    week52_high, week52_low, market_cap_cr, description,
                    is_demo, price_updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    symbol,
                    str(item["company_name"]),
                    str(item["sector"]),
                    str(item["exchange"]),
                    current_price,
                    previous_close,
                    day_high,
                    day_low,
                    week52_high,
                    week52_low,
                    float(item["market_cap_cr"]),
                    str(item["description"]),
                    now_iso,
                ),
            )
            stock_id = int(cursor.lastrowid)
            stocks_inserted += 1
        else:
            stock_id = int(existing["id"])

        before_changes = conn.total_changes
        conn.executemany(
            """
            INSERT OR IGNORE INTO stock_price_history (stock_id, price_date, close_price)
            VALUES (?, ?, ?)
            """,
            [(stock_id, d, p) for d, p in series],
        )
        history_inserted += conn.total_changes - before_changes

    conn.commit()
    return {
        "stocks_inserted": stocks_inserted,
        "history_inserted": history_inserted,
        "total_stocks": len(DEMO_NSE_STOCKS),
    }


def refresh_demo_prices(
    conn: sqlite3.Connection,
    seed: int | None = None,
) -> dict[str, object]:
    """Simulate a controlled demo market tick (-2.8% to +2.8%) on all demo stocks."""
    rng = random.Random(seed)
    today_iso = date.today().isoformat()
    now_iso = utc_now_iso()

    rows = conn.execute(
        """
        SELECT id, symbol, current_price, week52_high, week52_low
        FROM stocks
        WHERE is_demo = 1
        ORDER BY id ASC
        """
    ).fetchall()

    updated_count = 0
    for row in rows:
        old_price = float(row["current_price"])
        delta_pct = rng.uniform(-0.028, 0.028)
        new_price = _round_price(max(10.0, old_price * (1.0 + delta_pct)))
        if new_price == old_price:
            new_price = _round_price(old_price + 0.50)

        high = _round_price(max(old_price, new_price) * rng.uniform(1.001, 1.012))
        low = _round_price(max(1.0, min(old_price, new_price) * rng.uniform(0.988, 0.999)))
        w52_high = max(float(row["week52_high"]), high)
        w52_low = min(float(row["week52_low"]), low)

        conn.execute(
            """
            UPDATE stocks
            SET previous_close = ?,
                current_price = ?,
                day_high = ?,
                day_low = ?,
                week52_high = ?,
                week52_low = ?,
                price_updated_at = ?
            WHERE id = ?
            """,
            (old_price, new_price, high, low, w52_high, w52_low, now_iso, int(row["id"])),
        )
        conn.execute(
            """
            INSERT INTO stock_price_history (stock_id, price_date, close_price)
            VALUES (?, ?, ?)
            ON CONFLICT(stock_id, price_date)
            DO UPDATE SET close_price = excluded.close_price
            """,
            (int(row["id"]), today_iso, new_price),
        )
        updated_count += 1

    conn.commit()
    return {
        "updated_stocks": updated_count,
        "price_date": today_iso,
        "price_updated_at": now_iso,
    }
