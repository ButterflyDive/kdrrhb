# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
"""Main landing and health check routes."""

from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, url_for

from app.db.connection import get_db
from app.repositories import stock_repo
from app.services import market_service

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if getattr(g, "current_user", None) is not None:
        return redirect(url_for("dashboard.index"))

    conn = get_db()
    rows, _, _, _ = stock_repo.search_stocks(conn, sort_by="market_cap", sort_dir="desc", page=1, per_page=6)
    featured = [market_service.enrich_stock(r) for r in rows]
    total_stocks = stock_repo.count_stocks(conn)
    return render_template("main/index.html", featured_stocks=featured, total_stocks=total_stocks)


@main_bp.route("/health")
def health():
    conn = get_db()
    conn.execute("SELECT 1").fetchone()
    return jsonify(
        {
            "status": "ok",
            "database": "connected",
            "is_demo": True,
            "price_disclaimer": current_app.config["DEMO_DISCLAIMER"],
        }
    )
