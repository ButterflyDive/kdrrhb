# Module Documentation — AurumLedger Stock Portfolio Tracker

Every module documented below corresponds directly to the implemented source files in `D:\CodeAlpha\CodeAlpha_StockPortfolio`.

> **Disclaimer:** *Demo Data — Not Live Market Prices. SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES.*

---

## 1. Authentication Module
- **Files:** `app/blueprints/auth/routes.py`, `app/services/auth_service.py`, `app/repositories/user_repo.py`, `app/utils/decorators.py`, `app/templates/auth/login.html`, `app/templates/auth/register.html`
- **Purpose:** Manages secure user registration, sign-in, sign-out, and session lifecycle.
- **Workflow:**
  1. User submits registration form (`GET/POST /auth/register`) with full name, username, email, currency, and password.
  2. Server validates all inputs, confirms password complexity (`8+` chars, upper, lower, digit), checks uniqueness, hashes password via `werkzeug.security.generate_password_hash(..., method="scrypt")`, writes `users` row, logs `USER_REGISTERED` in `audit_logs`, and creates a welcome notification.
  3. On login (`POST /auth/login`), user may provide email or username; password is verified against the stored `scrypt` hash; inactive accounts are blocked (`LOGIN_BLOCKED_INACTIVE`).
  4. On success, `session.clear()` regenerates session state, sets `session.permanent = True` and `session["user_id"]`, updates `last_login_at`, logs `LOGIN_SUCCESS`, and redirects safely (open-redirect protected `_safe_next_url()`).
  5. Logout (`POST /auth/logout`) requires CSRF token and confirmation modal, logs `LOGOUT`, and clears the session.
- **Inputs:** `full_name`, `username`, `email`, `currency`, `identifier`, `password`, `confirm_password`, `csrf_token`.
- **Outputs:** Session cookie (`spt_session`), flash messages, redirects, `audit_logs` records, welcome notification.
- **Key Implementation Details:** `load_current_user()` runs on every request and clears the session immediately if the user is deleted or deactivated. `@admin_required` re-queries `role` and `is_active` directly from SQLite on every admin request.

---

## 2. User Profile and Security Module
- **Files:** `app/blueprints/profile/routes.py`, `app/services/auth_service.py`, `app/repositories/audit_repo.py`, `app/templates/profile/index.html`
- **Purpose:** Enables users to manage personal settings, rotate passwords safely, and inspect their own security activity trail.
- **Workflow:**
  1. `GET /profile/` loads user KPIs and the latest 15 `audit_logs` scoped to `actor_user_id = current_user.id`.
  2. `POST /profile/update` validates full name, bio (`≤ 400` chars), and display currency (`INR`, `USD`, `EUR`, `GBP`), updates `users`, logs `PROFILE_UPDATED`, and emits a `profile` notification.
  3. `POST /profile/password` verifies the current password, enforces strength rules and uniqueness vs. the old password, stores the new `scrypt` hash, logs `PASSWORD_CHANGED`, and emits a `security` notification.
- **Inputs:** `full_name`, `bio`, `currency`, `current_password`, `new_password`, `confirm_password`, `csrf_token`.
- **Outputs:** Updated profile display, password confirmation, account activity table, audit logs, notifications.
- **Key Implementation Details:** Changing display currency alters formatting/symbols only — it does **not** perform live foreign-exchange conversion on INR demo prices.

---

## 3. Portfolio Dashboard Module
- **Files:** `app/blueprints/dashboard/routes.py`, `app/services/portfolio_service.py`, `app/templates/dashboard/index.html`, `app/static/js/live_market.js`
- **Purpose:** Delivers a real-time simulated analytics view summarizing holdings, valuation, gains/losses, spotlights, charts, and activity.
- **Workflow:**
  1. `GET /dashboard/` replays all user transactions chronologically via `compute_portfolio_summary()`.
  2. Renders 5 KPI cards (Total Investment, Current Value, Total P&L, Daily P&L, Returns %), Best/Lowest Performer spotlights, 3 Chart.js visualizations, Top Holdings weight bars, filterable Holdings table, Recent Transactions, Watchlist Preview, and Recent Activity.
  3. `live_market.js` polls `GET /api/market/live-snapshot` every `4s` and updates DOM values, directional flashes, ticker chips, and Chart.js datasets **in place** without full-page reloads.
- **Inputs:** Authenticated user session, optional range toggles (`7D`, `1M`, `3M`, `6M`, `1Y`, `ALL`), allocation mode (`stock`/`sector`), holdings search input.
- **Outputs:** Responsive dark-fintech dashboard HTML and real-time JSON updates.
- **Key Implementation Details:** Zero cached mutable holding totals in SQLite; all metrics derive authoritatively from `transactions` + `stocks`.

---

## 4. BUY/SELL Transactions Module
- **Files:** `app/blueprints/transactions/routes.py`, `app/services/transaction_service.py`, `app/repositories/transaction_repo.py`, `app/templates/transactions/index.html`, `form.html`, `detail.html`, `app/static/js/transactions.js`
- **Purpose:** Maintains the authoritative ledger of stock trades with strict chronological integrity and `Decimal` precision.
- **Workflow:**
  1. List (`GET /transactions/`): supports symbol search, `BUY`/`SELL` filter, date range (`date_from`/`date_to`), allowlisted sorting, and pagination (`12`/page).
  2. Add/Edit (`GET/POST /transactions/add`, `/<id>/edit`): validates symbol, type, positive `Decimal` quantity (`≤ 10,000,000`, 4 places), positive price (2 places), non-negative fees, non-future ISO date, and notes (`≤ 300` chars).
  3. Before persisting any **add**, **edit**, or **delete**, `_assert_valid_ledger()` simulates the full chronological replay (`tx_date ASC, id ASC`) and rejects any operation that causes holdings to dip below zero.
  4. Detail view (`GET /transactions/<id>`): shows gross/net trade totals, fees, comparison vs. current demo price, and aggregated stock position.
- **Inputs:** `symbol`, `tx_type`, `quantity`, `price_per_share`, `fees`, `tx_date`, `notes`, `csrf_token`.
- **Outputs:** Persisted `transactions` row, recalculated portfolio, `TX_CREATED`/`TX_UPDATED`/`TX_DELETED` audit logs, trade notification on creation.
- **Key Implementation Details:** Strict IDOR isolation via `WHERE t.id = ? AND t.user_id = ?`; `transactions.js` shows live gross/net estimate and optional "Use Demo Price" prefill.

---

## 5. Stock Explorer Module
- **Files:** `app/blueprints/stocks/routes.py`, `app/services/market_service.py`, `app/repositories/stock_repo.py`, `app/templates/stocks/index.html`, `detail.html`
- **Purpose:** Enables discovery and historical analysis across the 20 seeded Indian NSE demo equities.
- **Workflow:**
  1. `GET /stocks/` searches by symbol/company/sector, filters by sector, sorts via strict SQL allowlist (`symbol`, `company`, `sector`, `price`, `change`, `market_cap`), and paginates results.
  2. `GET /stocks/<symbol>` enriches demo price, day change, day range, 52-week range, market cap (₹ Cr), user's current position (if held), watchlist target comparison (if watched), user's trade history for that symbol, and interactive 1Y historical price chart.
  3. Global Quick Search modal (`Ctrl+K`) queries `GET /api/stocks?q=...&per_page=8` with debounced input.
- **Inputs:** `q`, `sector`, `sort_by`, `sort_dir`, `page`, `symbol`, `range`.
- **Outputs:** Catalog table, stock detail page, `/api/stocks` and `/api/stocks/<symbol>/history` JSON.
- **Key Implementation Details:** Every response includes `is_demo: true` and demo disclaimer strings.

---

## 6. Watchlist and Alerts Module
- **Files:** `app/blueprints/watchlist/routes.py`, `app/services/watchlist_service.py`, `app/repositories/watchlist_repo.py`, `app/templates/watchlist/index.html`
- **Purpose:** Allows each user to monitor favorite NSE demo symbols, configure target prices, and receive alerts when simulated prices reach or exceed targets.
- **Workflow:**
  1. `GET /watchlist/` computes summary KPIs (`total`, `reached`, `watching`, `no_target`, `avg_day_pct`) and supports search, status filter, and sorting (`symbol`, `price`, `change`, `target`, `distance`).
  2. `POST /watchlist/add` enforces `UNIQUE(user_id, stock_id)` duplicate prevention and validates optional target price and notes (`≤ 250` chars).
  3. `POST /watchlist/<id>/update` and `/<id>/delete` enforce strict ownership (`user_id`).
  4. When `target_price` is met on add/update or during a market tick, `notification_service.check_and_notify_watchlist_targets()` creates an unread `watchlist` notification (deduplicated via `has_recent_alert()`).
- **Inputs:** `symbol`, `target_price`, `notes`, `q`, `status`, `sort_by`, `sort_dir`.
- **Outputs:** Watchlist table with target deltas and `Target Hit` badges, `/api/watchlist` JSON, DB notifications.

---

## 7. Simulated Live Market Engine Module
- **Files:** `app/services/live_market_engine.py`, `app/blueprints/api/routes.py`, `app/config.py`, `app/static/js/live_market.js`, `app/static/css/live_market.css`
- **Purpose:** Simulates continuous, realistic, synchronized movement across all 20 NSE demo stocks without external market APIs.
- **Workflow:**
  1. Protected by a process-wide `threading.Lock()` so concurrent user polls never double-tick or corrupt prices.
  2. When elapsed monotonic time ≥ `MARKET_TICK_INTERVAL_SECONDS` (default `4.0s`, clamped `3.0–5.0s`), each stock takes an independent bounded mean-reverting random-walk step using `Decimal`.
  3. Single-tick step clamped within `±0.45%`; total drift clamped within `±8.00%` of `previous_close`; hard minimum floor `₹10.00`.
  4. Updates `stocks` and upserts today's close in `stock_price_history`, increments `tick_seq`, records direction (`up`/`down`/`flat`), and checks watchlist target alerts.
  5. Clients poll `/api/market/live-snapshot` (dashboard) or `/api/market/live` (other pages) with `1.5s` per-user rate limit, tab-visibility pause, Pause/Resume button, and exponential retry backoff.
- **Inputs:** `LIVE_MARKET_AUTO_TICK`, `MARKET_TICK_INTERVAL_SECONDS`, authenticated HTTP GET requests.
- **Outputs:** Synchronized market tick JSON, header scrolling marquee ticker, green/red flash animations, updated dashboard DOM & charts.
- **Key Implementation Details:** `LIVE_MARKET_AUTO_TICK` is `False` in `TestingConfig` to keep non-market tests deterministic. Never touches `transactions`.

---

## 8. Portfolio Analytics and Charts Module
- **Files:** `app/services/portfolio_service.py`, `app/blueprints/api/routes.py`, `app/static/js/charts.js`, `app/static/vendor/chart.umd.min.js`
- **Purpose:** Renders responsive, offline-ready interactive financial charts powered by pinned local Chart.js `4.4.8`.
- **Workflow:**
  1. `build_performance_series()` walks chronological transactions across daily `stock_price_history` closes (forward-filling missing weekend/prior prices) to return aligned `labels`, `portfolio_values`, `cost_basis`, and `pnl_values` for `7D`, `1M`, `3M`, `6M`, `1Y`, and `ALL`.
  2. `charts.js` exposes `window.PortfolioCharts` (`updatePerformanceLatest`, `updateAllocation`, `updateComparison`) so live ticks update existing Chart.js instances efficiently in place without recreating them.
- **Inputs:** `range` query parameter, toggle mode (`stock`/`sector`), live snapshot JSON.
- **Outputs:** Line/area performance chart, stock/sector allocation donut + legend, grouped bar comparison chart, stock detail history chart.
- **Key Implementation Details:** Includes graceful empty states, skeleton shimmer loaders, error fallback banners, and INR formatted tooltips.

---

## 9. Notifications Module
- **Files:** `app/blueprints/notifications/routes.py`, `app/services/notification_service.py`, `app/repositories/notification_repo.py`, `app/templates/notifications/index.html`, `app/templates/base.html`
- **Purpose:** Persists and delivers real user-scoped event notifications in the topbar bell dropdown and dedicated history page.
- **Workflow:**
  1. Triggered automatically by real backend events across categories: `trade`, `watchlist`, `security`, `profile`, `admin`, `system`, `info`.
  2. Header context processor injects unread count and latest 6 notifications into authenticated pages.
  3. Dropdown actions call `POST /api/notifications/<int:notif_id>/read` and `POST /api/notifications/read-all` with `X-CSRFToken`.
  4. Full page `/notifications/` supports category/status filters, pagination, open link, mark read, mark all read, and delete with confirmation modal.
- **Inputs:** `category`, `status`, `page`, `notif_id`, `csrf_token`.
- **Outputs:** Unread badges (header bell + sidebar), animated dropdown, `/notifications/` history list, JSON responses.

---

## 10. Admin Dashboard Module
- **Files:** `app/blueprints/admin/routes.py`, `app/services/admin_service.py`, `app/repositories/user_repo.py`, `app/repositories/audit_repo.py`, `app/templates/admin/index.html`, `users.html`, `audit_logs.html`
- **Purpose:** Provides privileged platform monitoring, user lifecycle management, simulated price refresh, and audit inspection.
- **Workflow:**
  1. Protected by `@admin_required`, verifying live DB `role == 'admin'` and `is_active == 1` on every request.
  2. Overview (`/admin/`): total/active/inactive/admin users, transaction counts & simulated volume, most traded stocks, most tracked stocks, admin activity history, recent audit events, and **System Health** (`python_version`, `db_size_kb`, `PRAGMA foreign_keys`, `PRAGMA quick_check`, CSRF, local Chart.js).
  3. Manage Users (`/admin/users`): search/filter by role & status, activate/deactivate accounts, promote/demote roles — with confirmation modals and strict **self-deactivation**, **self-demotion**, and **last-active-admin** guards.
  4. `POST /admin/refresh-demo-prices` runs a controlled `±2.8%` tick, scans watchlist alerts, and logs `DEMO_PRICES_REFRESHED`.
  5. Audit Logs (`/admin/audit-logs`): searchable, paginated log viewer.
- **Inputs:** `q`, `role`, `status`, `action`, `page`, `user_id`, `csrf_token`.
- **Outputs:** Admin views, role/status updates, target user notifications, audit records.

---

## 11. CSV Export Module
- **Files:** `app/blueprints/transactions/routes.py` (`export_csv`), `app/services/transaction_service.py` (`export_transactions_csv`)
- **Purpose:** Allows authenticated users to export their complete personal transaction ledger for offline record-keeping or spreadsheet review.
- **Workflow:**
  1. Authenticated user requests `GET /transactions/export`.
  2. Queries strictly `user_id`-scoped transactions ordered chronologically via `list_all_for_user()`.
  3. Streams `text/csv; charset=utf-8` using Python's stdlib `csv.writer` and `io.StringIO` with `Content-Disposition: attachment; filename="portfolio_transactions_demo.csv"`.
- **Inputs:** Authenticated session cookie.
- **Outputs:** Downloadable CSV containing columns: `Date`, `Symbol`, `Company`, `Type`, `Quantity`, `Price Per Share`, `Fees`, `Total Amount`, `Notes`, and `Disclaimer` (`Demo Data — Not Live Market Prices.`).
- **Key Implementation Details:** Uses `Decimal` to compute net `Total Amount` (`qty * price + fees` for BUY, `qty * price - fees` for SELL) and never exposes other users' records.


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
