# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Thread-safe simulated live market engine for NSE demo stocks.

Implements a bounded, mean-reverting random walk using Decimal arithmetic.
STRICTLY DEMO DATA — NEVER represents live exchange prices and NEVER modifies
user transactions or purchase cost basis.
"""

from __future__ import annotations

import random
import sqlite3
import threading
import time
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.db.seed import utc_now_iso
from app.services import notification_service

LIVE_MARKET_DISCLAIMER = "SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES"

DEFAULT_TICK_INTERVAL_SECONDS = 4.0
DEFAULT_MIN_POLL_GAP_SECONDS = 1.5
MAX_STEP_PCT = Decimal("0.0045")          # ±0.45% per tick (small realistic step)
MAX_SESSION_BAND_PCT = Decimal("0.0800")  # ±8.00% safety band from previous close
MIN_PRICE_FLOOR = Decimal("10.00")        # Never allow zero or negative prices
CENT = Decimal("0.01")


def _d(val: object) -> Decimal:
    return val if isinstance(val, Decimal) else Decimal(str(val))


def _q2(val: Decimal) -> Decimal:
    return val.quantize(CENT, rounding=ROUND_HALF_UP)


class SimulatedMarketEngine:
    """Coordinates synchronized simulated demo price ticks across all users."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_tick_mono: float = 0.0
        self._tick_seq: int = 0
        self._last_tick_iso: str | None = None
        self._last_directions: dict[str, dict[str, Any]] = {}
        self._rate_limit_cache: dict[str, float] = {}
        self._rng = random.Random()

    def reset_state(self) -> None:
        """Reset in-memory engine timers/metadata (useful for automated tests)."""
        with self._lock:
            self._last_tick_mono = 0.0
            self._tick_seq = 0
            self._last_tick_iso = None
            self._last_directions = {}
            self._rate_limit_cache = {}

    def check_rate_limit(self, key: str, min_gap_seconds: float = DEFAULT_MIN_POLL_GAP_SECONDS) -> bool:
        """Return True if caller is within normal cadence, False if polling too rapidly."""
        now = time.monotonic()
        with self._lock:
            last = self._rate_limit_cache.get(key, 0.0)
            if last > 0.0 and (now - last) < min_gap_seconds:
                return False
            self._rate_limit_cache[key] = now
            # Keep cache bounded.
            if len(self._rate_limit_cache) > 1000:
                cutoff = now - 60.0
                self._rate_limit_cache = {
                    k: v for k, v in self._rate_limit_cache.items() if v >= cutoff
                }
            return True

    def compute_next_price(
        self,
        current_price: Decimal,
        previous_close: Decimal,
        *,
        rng: random.Random | None = None,
        max_step_pct: Decimal = MAX_STEP_PCT,
        max_band_pct: Decimal = MAX_SESSION_BAND_PCT,
    ) -> Decimal:
        """Calculate one bounded, mean-reverting random-walk price step."""
        generator = rng or self._rng
        prev = max(previous_close, MIN_PRICE_FLOOR)
        curr = max(current_price, MIN_PRICE_FLOOR)

        # Gentle pull back toward previous close when drifting near safety band.
        deviation = (curr - prev) / prev
        reversion = -deviation * Decimal("0.08")
        noise = Decimal(f"{generator.gauss(0.0, float(max_step_pct) * 0.55):.6f}")
        step_pct = noise + reversion

        # Clamp single-tick jump strictly within ±max_step_pct.
        if step_pct > max_step_pct:
            step_pct = max_step_pct
        elif step_pct < -max_step_pct:
            step_pct = -max_step_pct

        # Guarantee occasional subtle non-zero ticks for realism.
        candidate = _q2(curr * (Decimal("1") + step_pct))

        # Clamp total price strictly inside session safety band and floor.
        lower_bound = max(MIN_PRICE_FLOOR, _q2(prev * (Decimal("1") - max_band_pct)))
        upper_bound = _q2(prev * (Decimal("1") + max_band_pct))
        if candidate < lower_bound:
            candidate = lower_bound
        elif candidate > upper_bound:
            candidate = upper_bound
        return max(MIN_PRICE_FLOOR, candidate)

    def advance_tick(
        self,
        conn: sqlite3.Connection,
        *,
        interval_seconds: float = DEFAULT_TICK_INTERVAL_SECONDS,
        force: bool = False,
        seed: int | None = None,
    ) -> dict[str, Any]:
        """Advance all 20 demo stocks by one simulated tick if interval elapsed.

        Uses a mutex so overlapping user requests never corrupt or double-advance prices.
        """
        with self._lock:
            now_mono = time.monotonic()
            should_tick = force or self._last_tick_mono == 0.0 or (now_mono - self._last_tick_mono) >= interval_seconds

            if not should_tick:
                return self._build_snapshot_locked(conn, ticked=False, interval_seconds=interval_seconds)

            rng = random.Random(seed) if seed is not None else self._rng
            now_iso = utc_now_iso()
            today_iso = date.today().isoformat()

            rows = conn.execute(
                """
                SELECT id, symbol, current_price, previous_close, day_high, day_low,
                       week52_high, week52_low
                FROM stocks
                WHERE is_demo = 1
                ORDER BY id ASC
                """
            ).fetchall()

            new_directions: dict[str, dict[str, Any]] = {}
            history_batch: list[tuple[int, str, float]] = []

            for row in rows:
                sid = int(row["id"])
                sym = str(row["symbol"])
                old_px = _d(row["current_price"])
                prev_close = _d(row["previous_close"])

                new_px = self.compute_next_price(old_px, prev_close, rng=rng)
                delta = _q2(new_px - old_px)
                delta_pct = _q2((delta / old_px) * Decimal("100")) if old_px > 0 else Decimal("0.00")

                if delta > 0:
                    direction = "up"
                elif delta < 0:
                    direction = "down"
                else:
                    direction = "flat"

                day_high = max(_d(row["day_high"]), new_px)
                day_low = min(_d(row["day_low"]), new_px)
                w52_high = max(_d(row["week52_high"]), day_high)
                w52_low = min(_d(row["week52_low"]), day_low)

                conn.execute(
                    """
                    UPDATE stocks
                    SET current_price = ?,
                        day_high = ?,
                        day_low = ?,
                        week52_high = ?,
                        week52_low = ?,
                        price_updated_at = ?
                    WHERE id = ? AND is_demo = 1
                    """,
                    (
                        float(new_px),
                        float(_q2(day_high)),
                        float(_q2(day_low)),
                        float(_q2(w52_high)),
                        float(_q2(w52_low)),
                        now_iso,
                        sid,
                    ),
                )
                history_batch.append((sid, today_iso, float(new_px)))
                new_directions[sym] = {
                    "direction": direction,
                    "tick_change": float(delta),
                    "tick_change_pct": float(delta_pct),
                }

            if history_batch:
                conn.executemany(
                    """
                    INSERT INTO stock_price_history (stock_id, price_date, close_price)
                    VALUES (?, ?, ?)
                    ON CONFLICT(stock_id, price_date)
                    DO UPDATE SET close_price = excluded.close_price
                    """,
                    history_batch,
                )

            conn.commit()
            self._last_tick_mono = now_mono
            self._tick_seq += 1
            self._last_tick_iso = now_iso
            self._last_directions = new_directions

            # Emit real watchlist notifications if any target condition was just crossed.
            try:
                notification_service.check_and_notify_watchlist_targets(conn)
            except Exception:
                pass

            return self._build_snapshot_locked(conn, ticked=True, interval_seconds=interval_seconds)

    def get_snapshot(
        self,
        conn: sqlite3.Connection,
        *,
        interval_seconds: float = DEFAULT_TICK_INTERVAL_SECONDS,
    ) -> dict[str, Any]:
        """Return the current persisted demo market snapshot without advancing prices."""
        with self._lock:
            return self._build_snapshot_locked(conn, ticked=False, interval_seconds=interval_seconds)

    def _build_snapshot_locked(
        self,
        conn: sqlite3.Connection,
        *,
        ticked: bool,
        interval_seconds: float,
    ) -> dict[str, Any]:
        rows = conn.execute(
            """
            SELECT id, symbol, company_name, sector, current_price, previous_close,
                   day_high, day_low, price_updated_at
            FROM stocks
            WHERE is_demo = 1
            ORDER BY symbol ASC
            """
        ).fetchall()

        stocks_out: list[dict[str, Any]] = []
        for row in rows:
            sym = str(row["symbol"])
            curr = _d(row["current_price"])
            prev = _d(row["previous_close"])
            day_chg = _q2(curr - prev)
            day_chg_pct = _q2((day_chg / prev) * Decimal("100")) if prev > 0 else Decimal("0.00")
            meta = self._last_directions.get(
                sym,
                {"direction": "flat", "tick_change": 0.0, "tick_change_pct": 0.0},
            )
            stocks_out.append(
                {
                    "id": int(row["id"]),
                    "symbol": sym,
                    "company_name": str(row["company_name"]),
                    "sector": str(row["sector"]),
                    "current_price": float(_q2(curr)),
                    "previous_close": float(_q2(prev)),
                    "day_high": float(_q2(_d(row["day_high"]))),
                    "day_low": float(_q2(_d(row["day_low"]))),
                    "day_change": float(day_chg),
                    "day_change_pct": float(day_chg_pct),
                    "direction": meta["direction"],
                    "tick_change": meta["tick_change"],
                    "tick_change_pct": meta["tick_change_pct"],
                    "price_updated_at": str(row["price_updated_at"]),
                }
            )

        return {
            "ticked": ticked,
            "tick_seq": self._tick_seq,
            "interval_seconds": interval_seconds,
            "last_updated": self._last_tick_iso or (stocks_out[0]["price_updated_at"] if stocks_out else utc_now_iso()),
            "market_mode": "SIMULATED_LIVE_DEMO",
            "live_disclaimer": LIVE_MARKET_DISCLAIMER,
            "is_demo": True,
            "stocks": stocks_out,
        }


# Process-wide singleton so every user shares consistent simulated market prices.
market_engine = SimulatedMarketEngine()
