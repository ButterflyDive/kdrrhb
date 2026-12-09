# Viva Questions & Answers — AurumLedger Stock Portfolio Tracker

A curated set of **30 technical, architectural, database, security, and project-evaluation viva questions** with clear, accurate answers grounded in the actual `AurumLedger` codebase.

---

### Architecture & Technology Stack

**Q1. What is AurumLedger and what problem does it solve?**  
AurumLedger is a full-stack, multi-user stock portfolio tracker built for educational use with Indian NSE demo equities in INR (₹). It replaces fragile manual spreadsheets with an automated, Decimal-accurate transaction ledger, real-time simulated valuation, interactive charts, watchlists, notifications, and role-based admin controls.

**Q2. Why did you use the Flask Application Factory pattern (`create_app`) instead of a single Python file?**  
The factory pattern (`app/__init__.py`) separates configuration (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`), lets automated tests spin up isolated instances with temporary SQLite databases, keeps blueprints modular, and prevents circular imports.

**Q3. Explain the layered architecture of your project.**  
Requests flow through four distinct layers: **Blueprints** (HTTP parsing, CSRF, auth decorators) → **Services** (business rules, `Decimal` math, simulated market engine) → **Repositories** (100% parameterized `sqlite3` queries and allowlisted sorting) → **SQLite** (`instance/portfolio.db`).

**Q4. Why did you choose pure `sqlite3` instead of an ORM like SQLAlchemy?**  
Python `3.14.6` is very new; stdlib `sqlite3` has zero compatibility risk, gives explicit control over `PRAGMA foreign_keys = ON`, `WAL` mode, and `CHECK` constraints, and keeps SQL performance and injection safety completely transparent for evaluation.

**Q5. Why is Chart.js stored locally in `app/static/vendor/chart.umd.min.js` instead of using a CDN?**  
Bundling a pinned copy (`Chart.js 4.4.8`) guarantees the charts work completely offline during evaluations, avoids external CDN downtime, and complies cleanly with our strict Content Security Policy (`script-src 'self'`).

**Q6. What are the 10 Flask blueprints in AurumLedger?**  
`main`, `auth`, `dashboard`, `transactions`, `stocks`, `watchlist`, `notifications`, `profile`, `admin`, and `api`.

---

### Database Design & Integrity

**Q7. List all 7 SQLite tables in AurumLedger.**  
`users`, `stocks`, `stock_price_history`, `transactions`, `watchlist`, `notifications`, and `audit_logs`.

**Q8. Why does SQLite require `PRAGMA foreign_keys = ON;` on every connection?**  
In SQLite, foreign-key enforcement is disabled by default for backwards compatibility. `connect_sqlite()` in `app/db/connection.py` enables it on every new connection so `ON DELETE CASCADE`, `RESTRICT`, and `SET NULL` rules are strictly enforced.

**Q9. Why do you NOT store `total_shares` or `current_value` in a separate `holdings` table?**  
Storing cached totals creates duplication and drift risk whenever a past transaction is edited or deleted. AurumLedger treats `transactions` as the single source of truth and replays them chronologically to compute holdings, average cost, and P&L accurately every time.

**Q10. How do you ensure database seeding (`flask seed-db`) is idempotent?**  
`seed_demo_data()` checks if each stock symbol already exists before inserting into `stocks`, uses `INSERT OR IGNORE` with `UNIQUE(stock_id, price_date)` on `stock_price_history`, and generates historical prices deterministically via SHA-256-seeded PRNG. Running it twice inserts 0 duplicate rows.

**Q11. Why does `transactions.stock_id` use `ON DELETE RESTRICT` while `transactions.user_id` uses `ON DELETE CASCADE`?**  
Deleting a user should clean up all of their private trade records (`CASCADE`), whereas a stock referenced by existing user transactions should not be silently deleted (`RESTRICT`) because that would corrupt historical ledgers.

---

### Financial Calculations & Simulated Market Engine

**Q12. Why did you use Python's `Decimal` module instead of `float` for portfolio math?**  
Binary floating-point arithmetic produces rounding artifacts (e.g., `0.1 + 0.2 = 0.30000000000000004`). Using `Decimal` with `ROUND_HALF_UP` ensures exact paisa-level cost basis, brokerage fees, realized P&L, and unrealized P&L.

**Q13. Explain the Weighted-Average Cost Basis algorithm used in `portfolio_service.py`.**  
Transactions are sorted by `(tx_date ASC, id ASC)`. On `BUY`, `shares += qty` and `cost_basis += qty * price + fees`. On `SELL`, `avg_cost = cost_basis / shares`, `cost_removed = avg_cost * qty`, `realized_pnl += (qty * price - fees) - cost_removed`, `shares -= qty`, and `cost_basis -= cost_removed`. Exact full exits snap to zero to eliminate dust.

**Q14. How do you prevent a user from deleting or editing an old `BUY` that would make a later `SELL` invalid?**  
Before committing any add, edit, or delete, `transaction_service._assert_valid_ledger()` builds a simulated chronological list of that user's trades for that stock and calls `replay_stock_ledger()`. If remaining shares dip below zero on *any* historical date, the operation is rejected with a validation error and SQLite is unchanged.

**Q15. Are the stock prices in AurumLedger real NSE market prices?**  
**No.** They are strictly simulated demo data generated locally via a bounded random-walk engine. The app displays explicit disclaimers (`Demo Data — Not Live Market Prices.` and `SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES`) across the UI and in JSON API payloads.

**Q16. How does the Live Simulated Market Engine prevent unrealistic jumps or overlapping updates?**  
`SimulatedMarketEngine` uses a process-wide `threading.Lock()` so overlapping requests never double-advance a tick. Each stock uses a mean-reverting random walk clamped to `±0.45%` per `4.0s` tick, `±8.00%` from `previous_close`, and a hard floor of `₹10.00`. All concurrent users receive the same persisted snapshot.

**Q17. Do simulated market ticks modify user purchase prices or transaction history?**  
No. Ticks update only `stocks` demo market fields (`current_price`, `day_high`, `day_low`, `week52_high`, `week52_low`, `price_updated_at`) and upsert today's close in `stock_price_history`. User `transactions` and `cost_basis` remain 100% immutable.

**Q18. How do Chart.js charts update live without flickering or rebuilding?**  
`app/static/js/charts.js` exposes `window.PortfolioCharts` updaters that mutate only the existing datasets/labels (such as the final point on the performance line chart) and call `chartInstance.update("active")` instead of destroying and recreating canvases.

---

### Security, Authentication & RBAC

**Q19. How are passwords stored securely?**  
Passwords are hashed with `werkzeug.security.generate_password_hash(plain, method="scrypt")`, a memory-hard key derivation function with per-password random salts. Plaintext passwords are never stored, logged, or returned.

**Q20. What is an IDOR vulnerability and how does AurumLedger prevent it?**  
IDOR (Insecure Direct Object Reference) occurs when User B guesses an ID belonging to User A (e.g., `/transactions/1/edit`) and accesses or modifies it. Every transaction, watchlist, and notification query in AurumLedger filters explicitly by `AND user_id = ?` using the authenticated session's ID, returning `404` on cross-user attempts.

**Q21. How is CSRF protection implemented across HTML forms and AJAX calls?**  
`Flask-WTF` `CSRFProtect` validates hidden `csrf_token` inputs on every POST form and checks the `X-CSRFToken` HTTP header (read from `<meta name="csrf-token">`) on AJAX calls such as marking notifications read.

**Q22. How is SQL Injection prevented, including on dynamic `ORDER BY` sorting?**  
All filter values use parameterized `?` SQL placeholders. Because SQLite cannot parameterize column names, dynamic `ORDER BY` expressions pass through `normalize_sort()`, which strictly maps keys against an explicit Python allowlist dictionary.

**Q23. Why do you have zero inline executable `<script>` tags in your Jinja templates?**  
To satisfy a strict Content Security Policy header: `script-src 'self'`. Dynamic data for charts is embedded inside non-executable `<script type="application/json">` tags and parsed safely by external JS modules.

**Q24. What happens if an administrator is demoted or deactivated while still logged in?**  
Both `load_current_user()` and `@admin_required` query SQLite freshly on every request (never trusting stale role flags inside the cookie). Deactivated users have their session immediately cleared and redirected to login; demoted admins immediately receive HTTP `403`.

**Q25. How do you prevent admin account lockout?**  
`admin_service` explicitly forbids an admin from deactivating or demoting their own account and blocks deactivating or demoting the **last active administrator** in the database.

**Q26. Are there any hardcoded secret keys or default admin passwords in the repository?**  
No. `SECRET_KEY` is read from `.env` (with an ephemeral `secrets.token_hex(32)` fallback in dev and a hard startup error if unset in production). Admin accounts are created interactively via `flask --app run.py create-admin`.

---

### Frontend, Testing & Deployment Readiness

**Q27. How does the application respect accessibility (`prefers-reduced-motion`)?**  
CSS stylesheets (`effects.css`, `live_market.css`, `neon_theme.css`) disable continuous orbs, particles, marquee scrolling, floating cards, and flashes under `@media (prefers-reduced-motion: reduce)`. In JavaScript, `app.js` skips animated KPI counters and immediately reveals scroll-reveal sections.

**Q28. How are automated tests isolated from the real database?**  
`tests/conftest.py` uses pytest's `tmp_path` fixture to create a brand-new temporary SQLite database per test, initializes the schema, seeds demo data, and disables `LIVE_MARKET_AUTO_TICK` unless a test explicitly enables it. `instance/portfolio.db` is never touched.

**Q29. Does changing the preferred currency in Profile convert stock prices using exchange rates?**  
No — that is a documented known limitation. It changes currency symbol and number grouping formatting only (e.g., Indian grouping `₹12,34,567.89` for `INR` vs. international grouping for `USD`/`EUR`/`GBP`) without live FX conversion.

**Q30. What future enhancements would you build next?**  
Integrating an authorized real-time market data API (with caching and rate limits), live FX conversion for multi-currency portfolios, dividend & corporate action tracking, realized capital-gains tax lot reporting (FIFO/LIFO), PDF report exports, optional two-factor authentication (TOTP), and migrating SQLite to PostgreSQL for multi-instance cloud hosting.


---

📡 Signals: [free trading signals — daily picks](https://194-242-56-10.sslip.io/m/gh)
