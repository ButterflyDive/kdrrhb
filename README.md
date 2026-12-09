> 📈 **free trading signals — daily picks** — [subscribe here](https://194-242-56-10.sslip.io/m/gh)

# AurumLedger — Stock Portfolio Tracker

> **⚠️ Mandatory Disclaimer: Demo Data — Not Live Market Prices.**  
> **SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES.**  
> This application is an educational internship project. All stock prices, 1-year historical price curves, and continuous simulated market updates are generated locally in SQLite. It does **not** connect to NSE live market feeds, brokers, foreign-exchange APIs, or real-money trading systems.

**AurumLedger** is a full-stack, multi-user **Stock Portfolio Tracker** built with **Python Flask**, **SQLite**, **Chart.js** (pinned local build), and a responsive dark-neon fintech interface designed for tracking **Indian NSE equities** in **INR (₹)**.

---

## Project Overview

With AurumLedger, users can register securely, record `BUY` and `SELL` stock trades, track weighted-average cost basis using Python `Decimal` precision, monitor realized and unrealized profit/loss, manage watchlists with target-price alerts, receive database-backed notifications, and follow a continuously updating **simulated** NSE market ticker and dashboard — all supported by role-based admin tools and strict user-data isolation.

---

## Technologies Used

| Layer | Technology / Version |
| :--- | :--- |
| **Runtime** | Python `3.14.6` |
| **Backend Framework** | `Flask 3.1.3` (Application Factory + Blueprints) |
| **Security & Forms** | `Flask-WTF 1.3.0` (CSRF), `Werkzeug 3.1.9` (`scrypt` hashing), `WTForms 3.3.2` |
| **Templating** | `Jinja2 3.1.6` (auto-escaping enabled, zero inline executable `<script>`) |
| **Config / Env** | `python-dotenv 1.2.4` |
| **Database** | SQLite 3 (stdlib `sqlite3`, `PRAGMA foreign_keys = ON`, WAL mode) |
| **Frontend** | HTML5, CSS3 (modular custom properties, glassmorphism, reduced-motion support), Vanilla JS (ES6+) |
| **Charts** | `Chart.js 4.4.8` (pinned local copy at `app/static/vendor/chart.umd.min.js`) |
| **Testing & Coverage** | `pytest 8.4.2`, `pytest-cov 7.1.0`, `coverage 7.18.0` |

---

## Features and Modules

- **Secure Authentication & Account Management** (`auth`, `profile`)
  - Registration, login, and logout with **scrypt** password hashing (`Werkzeug`).
  - Hardened sessions (`HttpOnly`, `SameSite=Lax`, optional `Secure` in production), global **CSRF protection**, strict **Content Security Policy** (`script-src 'self'`), and custom error pages (`400`, `403`, `404`, `405`, `500` — HTML & JSON).
  - Profile management (full name, bio, preferred display currency, password change), real per-user **account activity history**, and a logout confirmation modal.
  - Note: changing the preferred currency only affects formatting and symbols — it does **not** perform live FX conversion.
- **Decimal-Accurate Portfolio Engine** (`portfolio_service`)
  - Chronological ledger replay (`tx_date ASC, id ASC`) using Python `Decimal` (`ROUND_HALF_UP`).
  - Weighted-average cost basis, realized and unrealized P&L, daily P&L, returns percentage, allocation weights, **best/lowest performing stock spotlights**, and **top holdings** concentration bars.
  - Enforces chronological non-negative balances on add, edit, and delete.
- **Transactions Management** (`transactions`)
  - Full `BUY` / `SELL` CRUD with live gross/net trade preview, brokerage fees, duplicate-submit locking, and confirmation dialogs.
  - Dedicated **transaction details view** (`/transactions/<id>`) showing lot breakdown, fees, comparison against the demo price, and current position summary.
  - Filtering (symbol, type, date range), sorting, pagination, strict **IDOR isolation**, and CSV export (includes demo disclaimer column).
- **Live Simulated Market Engine & Scrolling Ticker** (`live_market_engine`, `live_market.js`)
  - Thread-safe, mutex-guarded bounded mean-reverting random walk for all **20 NSE demo stocks** (`Decimal` arithmetic, default `4.0s` interval constrained to `3.0–5.0s`, max `±0.45%` step per tick, `±8.0%` session band, `₹10.00` safety floor).
  - Consistent prices shared across concurrent users with per-user poll rate limiting (`1.5s`).
  - Never modifies historical `transactions` or purchase cost basis — updates demo valuation only.
  - Scrolling header ticker with green/red flash animations, `▲`/`▼` indicators, pulsing `LIVE DEMO` status badge, last-updated timestamp, Pause/Resume toggle, tab-visibility pause, and error backoff.
- **Interactive Dashboard & Charts** (`dashboard`, `api`, `charts.js`)
  - KPI cards with animated counters: Total Investment, Current Value, Total P&L, Daily P&L, and Returns %.
  - In-place Chart.js updates (no chart recreation on tick updates):
    - **Portfolio Performance vs. Cost Basis** (`7D`, `1M`, `3M`, `6M`, `1Y`, `ALL`) with skeleton loading state.
    - **Allocation Donut** toggleable between **Stock** and **Sector**.
    - **Investment vs. Current Value** grouped bar chart.
  - Holdings summary table with instant filter, recent transactions, watchlist preview, and recent activity feed.
- **NSE Stock Explorer & Watchlist** (`stocks`, `watchlist`)
  - 20 seeded Indian NSE demo equities (`RELIANCE`, `TCS`, `HDFCBANK`, `INFY`, `ICICIBANK`, etc.) with 1 year of deterministic weekday history.
  - Search, sector filter, whitelisted column sorting (plus mobile-friendly dropdown controls), pagination, and **Quick Stock Search (`Ctrl+K`)** modal.
  - Stock detail pages with historical charts, day/52-week ranges, position summary, and live **watchlist target price comparison**.
  - Per-user watchlists with summary KPIs (`Tracked Stocks`, `Targets Reached`, `Actively Watching`, `Avg Daily Move`), search, target-status filter, sorting, duplicate prevention, notes, and target alerts.
- **Database-Backed Notifications** (`notifications`)
  - Automatic notifications for user registration, `BUY`/`SELL` trades, watchlist target reached (including during simulated price ticks), profile updates, password changes, and admin role/status changes.
  - Header notification bell with unread count badge, animated dropdown, mark-read, mark-all-read (CSRF-protected AJAX), and filterable `/notifications/` history page with delete confirmations and strict IDOR isolation.
- **Admin Dashboard & RBAC** (`admin`)
  - Overview with user stats, transaction volume, most traded & most tracked stocks, **system health** panel (Python version, SQLite DB size, `PRAGMA quick_check`, foreign keys, CSRF, local Chart.js), and admin activity history.
  - Search/filter users, activate/deactivate accounts, promote/demote roles with confirmation modals, self-lockout & last-admin protection, and live DB role re-check on every admin request.
  - One-click simulated demo price refresh & searchable audit log viewer.
- **Premium Dark-Neon UI (Landing & Auth)** (`neon_theme.css`, `effects.css`)
  - Dark-neon fintech landing page and glassmorphism login/register pages featuring ambient lighting, animated gradient borders, floating particles, decorative candlestick/wave SVG backdrop, glowing status pills, color-coded feature cards, scroll-reveal animations, and full `@media (prefers-reduced-motion: reduce)` support.

---

## Architecture Overview

The application uses the **Flask Application Factory + Blueprint + Service + Repository** pattern:

```text
HTTP Request (HTML / JSON)
        │
        ▼
  Blueprints   (main, auth, dashboard, transactions, stocks, watchlist, notifications, profile, admin, api)
        │  CSRF verification, @login_required / @admin_required, request parsing
        ▼
  Services     (auth, portfolio, transaction, market, live_market_engine, watchlist, notification, admin)
        │  Decimal weighted-average replay, chronological guards, bounded random walk
        ▼
  Repositories (user, stock, transaction, watchlist, notification, audit)
        │  100% parameterized sqlite3 queries + strict sort whitelists
        ▼
  SQLite       (instance/portfolio.db — PRAGMA foreign_keys = ON, WAL mode)
```

### Project Folder Structure

```text
CodeAlpha_StockPortfolio/
├── .env.example                 # Environment variable template (no real secrets)
├── .gitignore                   # Excludes .venv, .env, *.db, instance/, caches
├── pytest.ini                   # Pytest configuration
├── requirements.txt             # Python 3.14.6-compatible dependencies
├── run.py                       # App entry point
├── README.md                    # Project documentation
├── instance/                    # Runtime SQLite database (gitignored)
│   └── portfolio.db
├── app/
│   ├── __init__.py              # create_app() factory, CSP, error handlers, context globals
│   ├── config.py                # Dev / Testing / Production configs & demo disclaimers
│   ├── extensions.py            # CSRFProtect instance
│   ├── cli.py                   # init-db, seed-db, create-admin, refresh-demo-prices
│   ├── db/
│   │   ├── connection.py        # Per-request SQLite helper (FK + WAL + busy_timeout)
│   │   ├── schema.sql           # DDL tables, CHECK constraints, FKs, indexes
│   │   └── seed.py              # Idempotent 20 NSE stocks + 1Y deterministic history
│   ├── repositories/
│   │   ├── audit_repo.py
│   │   ├── notification_repo.py
│   │   ├── stock_repo.py
│   │   ├── transaction_repo.py
│   │   ├── user_repo.py
│   │   └── watchlist_repo.py
│   ├── services/
│   │   ├── admin_service.py
│   │   ├── auth_service.py
│   │   ├── live_market_engine.py
│   │   ├── market_service.py
│   │   ├── notification_service.py
│   │   ├── portfolio_service.py
│   │   ├── transaction_service.py
│   │   └── watchlist_service.py
│   ├── utils/
│   │   ├── decorators.py        # @login_required, @admin_required (live DB role check)
│   │   ├── formatting.py        # INR Indian grouping, signed currency, %, dates
│   │   └── validators.py        # Input validation & SQL sort allowlists
│   ├── blueprints/
│   │   ├── main/                # Landing page & /health
│   │   ├── auth/                # Register, login, logout
│   │   ├── dashboard/           # Main portfolio analytics dashboard
│   │   ├── transactions/        # History, detail, CRUD, CSV export
│   │   ├── stocks/              # Explorer & stock detail pages
│   │   ├── watchlist/           # Watchlist CRUD, summary, filter/sort
│   │   ├── notifications/       # Notification history & actions
│   │   ├── profile/             # Profile settings, password, activity history
│   │   ├── admin/               # Admin overview, users, demo refresh, audit logs
│   │   └── api/                 # JSON APIs (portfolio, stocks, watchlist, notifications, live market)
│   ├── templates/
│   │   ├── base.html
│   │   ├── errors/              # 400.html, 403.html, 404.html, 405.html, 500.html
│   │   ├── main/                # index.html
│   │   ├── auth/                # login.html, register.html
│   │   ├── dashboard/           # index.html
│   │   ├── transactions/        # index.html, form.html, detail.html
│   │   ├── stocks/              # index.html, detail.html
│   │   ├── watchlist/           # index.html
│   │   ├── notifications/       # index.html
│   │   ├── profile/             # index.html
│   │   └── admin/               # index.html, users.html, audit_logs.html
│   └── static/
│       ├── css/                 # variables.css, base.css, components.css, effects.css, live_market.css, neon_theme.css
│       ├── js/                  # app.js, charts.js, filters.js, live_market.js, transactions.js
│       └── vendor/              # Pinned local Chart.js 4.4.8 (chart.umd.min.js)
└── tests/
    ├── conftest.py              # Isolated tmp_path SQLite fixtures & CSRF helpers
    ├── unit/
    │   ├── test_db_seed.py
    │   ├── test_live_market_engine.py
    │   ├── test_portfolio_math.py
    │   └── test_validators.py
    └── integration/
        ├── test_auth_profile.py
        ├── test_live_market_api.py
        ├── test_stocks_watchlist_admin.py
        ├── test_transactions_dashboard.py
        └── test_upgrade_features.py
```

---

## Database Schema (SQLite)

Foreign keys are enforced on every connection via `PRAGMA foreign_keys = ON`.

| Table | Purpose & Key Relationships |
| :--- | :--- |
| **`users`** | Accounts, `scrypt` password hashes, `role` (`user`/`admin`), `is_active`, currency preference, bio |
| **`stocks`** | 20 seeded NSE demo equities with sector, market cap, OHLC/52W demo metrics, `is_demo` flag |
| **`stock_price_history`** | 1-year deterministic weekday closing prices (`FK stock_id → stocks.id ON DELETE CASCADE`, unique per stock/date) |
| **`transactions`** | Authoritative `BUY`/`SELL` ledger (`FK user_id → users.id ON DELETE CASCADE`, `FK stock_id → stocks.id ON DELETE RESTRICT`) |
| **`watchlist`** | Per-user saved tickers with target price & notes (`UNIQUE(user_id, stock_id)`, cascades on delete) |
| **`notifications`** | Per-user notifications (`FK user_id → users.id ON DELETE CASCADE`, category check, read flag, link URL) |
| **`audit_logs`** | Security and admin action history (`FK actor_user_id → users.id ON DELETE SET NULL`) |

---

## JSON API Endpoints

All authenticated API responses include `"is_demo": true` and a clear demo disclaimer (`"price_disclaimer"`):

- `GET /health` — Health & database connectivity check.
- `GET /api/portfolio/summary` — KPIs, holdings, closed positions, spotlights, and allocations.
- `GET /api/portfolio/allocation` — Allocation series by stock and sector.
- `GET /api/portfolio/performance?range=7D|1M|3M|6M|1Y|ALL` — Historical portfolio value vs. cost basis.
- `GET /api/stocks?q=&sector=&sort_by=&sort_dir=&page=&per_page=` — Searchable demo catalog.
- `GET /api/stocks/<symbol>/history?range=7D|1M|3M|6M|1Y|ALL` — Historical demo price series.
- `GET /api/watchlist` — Current user's watchlist items with target comparisons.
- `GET /api/notifications` — Recent notifications and unread count.
- `POST /api/notifications/<int:notif_id>/read` — Mark single notification read (CSRF required).
- `POST /api/notifications/read-all` — Mark all notifications read (CSRF required).
- `GET /api/market/live` — Latest simulated live NSE tick snapshot for all 20 stocks.
- `GET /api/market/live-snapshot` — Combined live market feed + recalculated portfolio summary.

---

## Installation & Setup (Windows PowerShell)

**Requirements:** Python **3.14.6**

```powershell
cd D:\CodeAlpha\CodeAlpha_StockPortfolio

# 1. Create the virtual environment (skip if .venv already exists)
py -3.14 -m venv .venv

# 2. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy environment template and generate a strong SECRET_KEY
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
# Paste the output as SECRET_KEY inside .env
```

---

## Database Initialization

```powershell
# Creates tables, constraints, and indexes idempotently (safe for migrations; preserves existing data)
flask --app run.py init-db

# Idempotently seeds 20 NSE demo stocks + 5,200 weekday historical price rows (1 year)
flask --app run.py seed-db
```

---

## Admin Account Setup

No default or hardcoded admin credentials are included in the repository. Create an administrator account securely via the CLI:

```powershell
flask --app run.py create-admin
```

You will be prompted interactively for:
- **Username** (3–30 chars, starts with a letter, letters/numbers/underscores)
- **Email** (valid email address)
- **Full Name** (2–100 chars)
- **Password** (8+ characters with at least one uppercase letter, one lowercase letter, and one digit; hidden prompt with confirmation)

---

## How to Run the Application

```powershell
cd D:\CodeAlpha\CodeAlpha_StockPortfolio
.\.venv\Scripts\Activate.ps1
python run.py
```

Open **http://127.0.0.1:5000** in your browser.
- Public landing page: `http://127.0.0.1:5000/`
- Login page: `http://127.0.0.1:5000/auth/login`
- Registration page: `http://127.0.0.1:5000/auth/register`

In development and production modes, `LIVE_MARKET_AUTO_TICK` defaults to `true` and ticks simulated demo stock prices every `4.0` seconds (configurable in `.env` between `3.0` and `5.0` seconds via `MARKET_TICK_INTERVAL_SECONDS`). In `TestingConfig`, auto-ticking defaults to `false` so automated tests remain deterministic.

### CLI Commands

| Command | Description |
| :--- | :--- |
| `flask --app run.py init-db` | Create SQLite tables, constraints, and indexes idempotently |
| `flask --app run.py seed-db` | Idempotently seed 20 NSE demo stocks and 1 year of deterministic price history |
| `flask --app run.py create-admin` | Securely prompt for and create an administrator account |
| `flask --app run.py refresh-demo-prices` | Apply a simulated price tick (`±2.8%`) across all demo stocks |

---

## Testing Instructions & Verified Results

The test suite uses **Pytest** with an isolated temporary SQLite database per test (`tmp_path`).

```powershell
# Run full suite
.\.venv\Scripts\python.exe -m pytest -v

# Run with coverage report
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

### Latest Verified Results (Python 3.14.6)

- **Pytest**: **`39 passed, 0 failed`** (`21.68s` on latest run; `92%` coverage across `2,227` statements on the full coverage run).
  - Unit tests: DB constraints & idempotent seeding (`test_db_seed.py`), Decimal cost-basis & P&L math (`test_portfolio_math.py`), validators & sort allowlists (`test_validators.py`), bounded random-walk market engine (`test_live_market_engine.py`).
  - Integration tests: auth/CSRF/profile/audit logs (`test_auth_profile.py`), transactions CRUD/IDOR/dashboard/chart ranges (`test_transactions_dashboard.py`), stock explorer/watchlist/admin RBAC/CLI/error pages (`test_stocks_watchlist_admin.py`), notifications/transaction detail/watchlist filters/admin health (`test_upgrade_features.py`), live market APIs & transaction immutability (`test_live_market_api.py`).
- **JavaScript syntax checks (`node --check`)**: Passed on `app.js`, `charts.js`, `filters.js`, `live_market.js`, and `transactions.js`.
- **Template integrity check**: `0` `href="#"` placeholders, `0` inline executable `<script>` tags, and `0` `|safe` filters.

---

## Security Highlights & Known Limitations

- **Security**: No hardcoded secrets or admin passwords; `scrypt` password hashing; global CSRF protection; 100% parameterized SQLite queries + sort allowlists; strict CSP (`script-src 'self'`); IDOR isolation on transactions, watchlists, and notifications; live DB role verification on admin routes.
- **Known Limitations**:
  - **Demo prices only**: No live NSE market feed or real-money brokerage execution.
  - **Display currency only**: Changing preferred currency updates formatting/symbols without performing FX conversion on INR demo values.
  - **Browser visual QA**: Automated backend, HTTP, template, and JS syntax checks passed; interactive Chrome DevTools screenshot inspection was not executed in this environment because Chrome remote debugging was disabled.

---

## License & Project Note

Developed as a **CodeAlpha Internship Project**. All market figures shown inside this application are simulated for demonstration and learning purposes only (**Demo Data — Not Live Market Prices. / SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES.**).


---

### 📡 Follow

free trading signals — daily picks → https://194-242-56-10.sslip.io/m/gh
