# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
"""Application configuration classes."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEMO_DISCLAIMER = "Demo Data — Not Live Market Prices."
LIVE_MARKET_DISCLAIMER = "SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES"

SUPPORTED_CURRENCIES: dict[str, dict[str, str]] = {
    "INR": {"symbol": "₹", "name": "Indian Rupee (INR)"},
    "USD": {"symbol": "$", "name": "US Dollar (USD)"},
    "EUR": {"symbol": "€", "name": "Euro (EUR)"},
    "GBP": {"symbol": "£", "name": "British Pound (GBP)"},
}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_db_path(raw_path: str | None) -> str:
    if not raw_path:
        return str(BASE_DIR / "instance" / "portfolio.db")
    path = Path(raw_path)
    if not path.is_absolute():
        path = BASE_DIR / path
    return str(path)


class BaseConfig:
    """Shared base configuration."""

    APP_NAME = "AurumLedger"
    APP_SUBTITLE = "Stock Portfolio Tracker"
    DEMO_DISCLAIMER = DEMO_DISCLAIMER
    LIVE_MARKET_DISCLAIMER = LIVE_MARKET_DISCLAIMER
    LIVE_MARKET_AUTO_TICK = _env_bool("LIVE_MARKET_AUTO_TICK", True)
    MARKET_TICK_INTERVAL_SECONDS = float(os.environ.get("MARKET_TICK_INTERVAL_SECONDS", "4.0"))
    if MARKET_TICK_INTERVAL_SECONDS < 3.0 or MARKET_TICK_INTERVAL_SECONDS > 5.0:
        MARKET_TICK_INTERVAL_SECONDS = 4.0
    DEFAULT_CURRENCY = os.environ.get("DEFAULT_CURRENCY", "INR").upper()
    if DEFAULT_CURRENCY not in SUPPORTED_CURRENCIES:
        DEFAULT_CURRENCY = "INR"

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    DATABASE_PATH = _resolve_db_path(os.environ.get("DATABASE_PATH"))

    # Security & session defaults
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)
    SESSION_COOKIE_NAME = "spt_session"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 hours

    # CSRF protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    WTF_CSRF_HEADERS = ["X-CSRFToken", "X-CSRF-Token"]

    # Pagination
    DEFAULT_PAGE_SIZE = 12
    MAX_PAGE_SIZE = 100

    # Upload / payload limits
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True
    TESTING = False


class TestingConfig(BaseConfig):
    """Isolated automated testing configuration."""

    DEBUG = False
    TESTING = True
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_SECURE = False
    LIVE_MARKET_AUTO_TICK = False
    SECRET_KEY = secrets.token_hex(32)


class ProductionConfig(BaseConfig):
    """Hardened production configuration."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)

    def __init__(self) -> None:
        env_secret = os.environ.get("SECRET_KEY", "").strip()
        if not env_secret or env_secret == "replace-with-a-strong-random-secret-key":
            raise RuntimeError(
                "SECRET_KEY environment variable must be set to a strong random value in production."
            )
        self.SECRET_KEY = env_secret


CONFIG_MAP: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
