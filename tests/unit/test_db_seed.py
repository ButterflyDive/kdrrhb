# free signals: https://194-242-56-10.sslip.io/m/gh
"""Unit tests for SQLite constraints, foreign keys, and idempotent NSE demo seeding."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from app.db.connection import connect_sqlite, init_schema
from app.db.seed import DEMO_NSE_STOCKS, refresh_demo_prices, seed_demo_data


def test_seed_is_idempotent_and_populates_20_nse_stocks(tmp_path):
    db_file = tmp_path / "seed_test.db"
    conn = connect_sqlite(str(db_file))
    try:
        init_schema(conn)
        ref = date(2026, 12, 18)

        first = seed_demo_data(conn, end_date=ref)
        second = seed_demo_data(conn, end_date=ref)

        assert first["stocks_inserted"] == len(DEMO_NSE_STOCKS) == 20
        assert first["history_inserted"] > 4000  # ~260 weekdays * 20 stocks
        assert second["stocks_inserted"] == 0
        assert second["history_inserted"] == 0

        # Ensure all seeded stocks are NSE and marked demo.
        bad = conn.execute(
            "SELECT COUNT(*) AS cnt FROM stocks WHERE exchange != 'NSE' OR is_demo != 1"
        ).fetchone()
        assert int(bad["cnt"]) == 0
    finally:
        conn.close()


def test_foreign_keys_and_check_constraints_enforced(db_conn):
    fk_state = db_conn.execute("PRAGMA foreign_keys;").fetchone()
    assert int(fk_state[0]) == 1

    # Invalid role violates CHECK constraint.
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO users (username, email, full_name, password_hash, role)
            VALUES ('badrole', 'bad@example.com', 'Bad Role', 'hash', 'superadmin')
            """
        )

    # Transaction referencing non-existent user violates FK constraint.
    stock = db_conn.execute("SELECT id FROM stocks LIMIT 1").fetchone()
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO transactions (user_id, stock_id, tx_type, quantity, price_per_share, fees, tx_date)
            VALUES (9999, ?, 'BUY', 10, 100.0, 0.0, '2026-01-10')
            """,
            (int(stock["id"]),),
        )

    # Negative quantity violates CHECK constraint.
    db_conn.execute(
        """
        INSERT INTO users (username, email, full_name, password_hash)
        VALUES ('validu', 'validu@example.com', 'Valid User', 'hash')
        """
    )
    uid = int(db_conn.execute("SELECT id FROM users WHERE username = 'validu'").fetchone()["id"])
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            """
            INSERT INTO transactions (user_id, stock_id, tx_type, quantity, price_per_share, fees, tx_date)
            VALUES (?, ?, 'BUY', -5, 100.0, 0.0, '2026-01-10')
            """,
            (uid, int(stock["id"])),
        )


def test_watchlist_unique_constraint_and_cascade_delete(db_conn):
    db_conn.execute(
        """
        INSERT INTO users (username, email, full_name, password_hash)
        VALUES ('cascuser', 'casc@example.com', 'Cascade User', 'hash')
        """
    )
    uid = int(db_conn.execute("SELECT id FROM users WHERE username = 'cascuser'").fetchone()["id"])
    sid = int(db_conn.execute("SELECT id FROM stocks LIMIT 1").fetchone()["id"])

    db_conn.execute(
        "INSERT INTO watchlist (user_id, stock_id, target_price) VALUES (?, ?, 1500.0)",
        (uid, sid),
    )
    with pytest.raises(sqlite3.IntegrityError):
        db_conn.execute(
            "INSERT INTO watchlist (user_id, stock_id, target_price) VALUES (?, ?, 1600.0)",
            (uid, sid),
        )

    db_conn.execute("DELETE FROM users WHERE id = ?", (uid,))
    leftover = int(
        db_conn.execute("SELECT COUNT(*) AS cnt FROM watchlist WHERE user_id = ?", (uid,)).fetchone()["cnt"]
    )
    assert leftover == 0


def test_refresh_demo_prices_updates_stocks_and_today_history(db_conn):
    before = {
        r["symbol"]: float(r["current_price"])
        for r in db_conn.execute("SELECT symbol, current_price FROM stocks").fetchall()
    }
    result = refresh_demo_prices(db_conn, seed=42)
    assert result["updated_stocks"] == 20

    after = {
        r["symbol"]: float(r["current_price"])
        for r in db_conn.execute("SELECT symbol, current_price FROM stocks").fetchall()
    }
    changed = sum(1 for sym in before if before[sym] != after[sym])
    assert changed == 20
