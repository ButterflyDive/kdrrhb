"""SQLite database connection and schema initialization helpers."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import Flask, current_app, g

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


def connect_sqlite(db_path: str) -> sqlite3.Connection:
    """Open a configured SQLite connection with foreign keys enabled."""
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, detect_types=0, check_same_thread=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def get_db() -> sqlite3.Connection:
    """Return the per-request SQLite connection, creating it if needed."""
    if "db" not in g:
        g.db = connect_sqlite(current_app.config["DATABASE_PATH"])
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    """Close the per-request SQLite connection during app context teardown."""
    conn: sqlite3.Connection | None = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    """Execute schema.sql idempotently against the given connection."""
    schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.commit()


def init_db(app: Flask) -> None:
    """Initialize database schema using the app's configured database path."""
    conn = connect_sqlite(app.config["DATABASE_PATH"])
    try:
        init_schema(conn)
    finally:
        conn.close()
