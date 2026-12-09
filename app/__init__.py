# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
"""Flask application factory for the Stock Portfolio Tracker."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from flask import Flask, g, jsonify, render_template, request
from flask_wtf.csrf import CSRFError

from app.blueprints.admin.routes import admin_bp
from app.blueprints.api.routes import api_bp
from app.blueprints.auth.routes import auth_bp
from app.blueprints.dashboard.routes import dashboard_bp
from app.blueprints.main.routes import main_bp
from app.blueprints.notifications.routes import notifications_bp
from app.blueprints.profile.routes import profile_bp
from app.blueprints.stocks.routes import stocks_bp
from app.blueprints.transactions.routes import transactions_bp
from app.blueprints.watchlist.routes import watchlist_bp
from app.cli import register_cli
from app.config import CONFIG_MAP, DEMO_DISCLAIMER, LIVE_MARKET_DISCLAIMER, SUPPORTED_CURRENCIES
from app.db.connection import close_db, get_db, init_db
from app.extensions import csrf
from app.services import market_service, notification_service
from app.services.live_market_engine import market_engine
from app.utils.decorators import load_current_user
from app.utils.formatting import register_filters

load_dotenv()


def _is_api_path() -> bool:
    return request.path.startswith("/api/")


def create_app(
    config_name: str | None = None,
    config_overrides: dict[str, Any] | None = None,
) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)

    env_name = (config_name or os.environ.get("FLASK_ENV") or "development").strip().lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    if env_name == "production":
        app.config.from_object(config_cls())
    else:
        app.config.from_object(config_cls)

    if config_overrides:
        app.config.update(config_overrides)

    # Ensure instance folder exists for SQLite.
    os.makedirs(app.instance_path, exist_ok=True)

    # Initialize extensions & filters.
    csrf.init_app(app)
    register_filters(app)
    register_cli(app)

    # Ensure schema exists when app starts against a fresh DB file (skip if explicitly deferred).
    if app.config.get("AUTO_INIT_DB", True):
        init_db(app)

    # Request lifecycle hooks.
    app.teardown_appcontext(close_db)

    @app.before_request
    def _attach_user() -> None:
        load_current_user()

    @app.after_request
    def _apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';",
        )
        return response

    @app.context_processor
    def _inject_globals() -> dict[str, Any]:
        user = getattr(g, "current_user", None)
        active_currency = user["currency"] if user else app.config["DEFAULT_CURRENCY"]
        currency_symbol = SUPPORTED_CURRENCIES.get(active_currency, SUPPORTED_CURRENCIES["INR"])["symbol"]
        notif_unread = 0
        notif_recent: list[dict[str, Any]] = []
        ticker_stocks: list[dict[str, Any]] = []
        if user is not None:
            try:
                conn = get_db()
                snap = notification_service.get_header_snapshot(conn, int(user["id"]))
                notif_unread = int(snap["unread_count"])
                notif_recent = snap["recent"]
                ticker_stocks = market_engine.get_snapshot(
                    conn,
                    interval_seconds=float(app.config.get("MARKET_TICK_INTERVAL_SECONDS", 4.0)),
                )["stocks"]
            except Exception:
                notif_unread = 0
                notif_recent = []
                ticker_stocks = []
        return {
            "app_name": app.config["APP_NAME"],
            "app_subtitle": app.config["APP_SUBTITLE"],
            "demo_disclaimer": DEMO_DISCLAIMER,
            "live_market_disclaimer": LIVE_MARKET_DISCLAIMER,
            "market_tick_interval_ms": int(float(app.config.get("MARKET_TICK_INTERVAL_SECONDS", 4.0)) * 1000),
            "ticker_stocks": ticker_stocks,
            "current_user": user,
            "active_currency": active_currency,
            "currency_symbol": currency_symbol,
            "current_year": datetime.now(timezone.utc).year,
            "notif_unread_count": notif_unread,
            "notif_recent": notif_recent,
        }

    # Register blueprints.
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(stocks_bp)
    app.register_blueprint(watchlist_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    # Error handlers (HTML for pages, JSON for API endpoints).
    def _error_response(code: int, title: str, message: str):
        if _is_api_path():
            return (
                jsonify(
                    {
                        "error": title.lower().replace(" ", "_"),
                        "message": message,
                        "status_code": code,
                        "is_demo": True,
                        "price_disclaimer": DEMO_DISCLAIMER,
                    }
                ),
                code,
            )
        return (
            render_template(
                f"errors/{code}.html",
                error_code=code,
                error_title=title,
                error_message=message,
            ),
            code,
        )

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error: CSRFError):
        return _error_response(
            400,
            "Security Token Invalid",
            error.description or "The form security token was missing or expired. Please refresh and try again.",
        )

    @app.errorhandler(400)
    def handle_400(_error):
        return _error_response(400, "Bad Request", "The request could not be understood.")

    @app.errorhandler(403)
    def handle_403(_error):
        return _error_response(403, "Access Denied", "You do not have permission to access this resource.")

    @app.errorhandler(404)
    def handle_404(_error):
        return _error_response(404, "Page Not Found", "The page or record you requested does not exist.")

    @app.errorhandler(405)
    def handle_405(_error):
        return _error_response(405, "Method Not Allowed", "This action is not supported on that URL.")

    @app.errorhandler(500)
    def handle_500(_error):
        return _error_response(
            500,
            "Server Error",
            "An unexpected error occurred while processing your request. Please try again shortly.",
        )

    return app
