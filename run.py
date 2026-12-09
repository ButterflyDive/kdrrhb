# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
"""Development & WSGI entry point for Stock Portfolio Tracker."""

from __future__ import annotations

import os

from app import create_app

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_ENV", "development").lower() == "development"
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=debug_mode)
