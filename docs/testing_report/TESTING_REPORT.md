# Testing Documentation & Quality Report — AurumLedger Stock Portfolio Tracker

> **Disclaimer:** *Demo Data — Not Live Market Prices.* All automated tests run against isolated temporary SQLite databases created per test via Pytest's `tmp_path` fixture. `instance/portfolio.db` is never touched.  
> **Coverage Note:** Reported `100%` coverage strictly refers to **application line/statement coverage** (`2,227 / 2,227` statements, `0` missed). **Branch coverage was NOT measured** (`--cov-branch` was not enabled).

---

## 1. Test Plan & Strategy

- **Objective:** Verify functional accuracy, Decimal financial integrity, database constraints, security controls (`scrypt` hashing, CSRF, IDOR isolation, live-DB RBAC), simulated live market boundaries, JSON API contracts, CLI commands, error handlers, and defensive edge cases on **Python 3.14.6**.
- **Framework:** `pytest 8.4.2`, `pytest-cov 7.1.0`, `coverage 7.18.0`, Flask test client.
- **Execution Command:** `.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing --cov-report=html`
- **Isolation Policy:** Every test spins up a fresh `tmp_path/test_portfolio.db`, applies `schema.sql`, seeds 20 NSE demo stocks deterministically, and sets `LIVE_MARKET_AUTO_TICK = False` unless explicitly testing live ticks.

---

## 2. Automated Test Cases (52 Collected · 52 Passed · 0 Failed · 0 Skipped)

### A. Unit Tests (`tests/unit/` — 29 tests)

| Test ID | Test File & Function | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :---: |
| UT-01 | `test_db_seed.py::test_seed_is_idempotent_and_populates_20_nse_stocks` | 20 NSE demo stocks & >4,000 history rows on 1st run; 0 new on 2nd run | Matched exactly | **PASS** |
| UT-02 | `test_db_seed.py::test_foreign_keys_and_check_constraints_enforced` | `PRAGMA foreign_keys=1`; invalid role, missing FK, negative qty raise `IntegrityError` | Matched exactly | **PASS** |
| UT-03 | `test_db_seed.py::test_watchlist_unique_constraint_and_cascade_delete` | Duplicate `(user_id, stock_id)` fails; user delete cascades watchlist | Matched exactly | **PASS** |
| UT-04 | `test_db_seed.py::test_refresh_demo_prices_updates_stocks_and_today_history` | All 20 demo stocks update price & upsert today's history | Matched exactly | **PASS** |
| UT-05 | `test_live_market_engine.py::test_random_walk_produces_both_up_and_down_movements` | 120 steps produce >15 ups & >15 downs; step ≤ ±0.45%; price ≥ ₹10 | Matched exactly | **PASS** |
| UT-06 | `test_live_market_engine.py::test_safety_floor_and_session_band_clamping` | Extreme prices clamp inside `[₹10, prev×1.08]` and `[prev×0.92, prev×1.08]` | Matched exactly | **PASS** |
| UT-07 | `test_live_market_engine.py::test_advance_tick_updates_all_20_stocks_and_respects_interval` | Force tick updates ≥15/20 stocks; immediate repeat respects 4s interval | Matched exactly | **PASS** |
| UT-08 | `test_live_market_engine.py::test_rate_limit_blocks_rapid_polling` | Rapid repeat call for same user blocked; separate user allowed | Matched exactly | **PASS** |
| UT-09 | `test_portfolio_math.py::test_weighted_average_cost_and_partial_sell` | Remaining 15 sh, avg ₹151.00, basis ₹2,265.00, realized P&L ₹490.00 | Matched exactly | **PASS** |
| UT-10 | `test_portfolio_math.py::test_full_exit_and_rebuy_resets_cost_basis` | Re-buy resets avg cost to ₹700.00; realized P&L ₹400.00 | Matched exactly | **PASS** |
| UT-11 | `test_portfolio_math.py::test_rejects_oversell_chronologically` | Selling 6 with 5 available raises `ValueError("Insufficient shares")` | Matched exactly | **PASS** |
| UT-12 | `test_portfolio_math.py::test_decimal_fractional_precision_and_allocation` | Exact Decimal sum on `0.1 + 0.2`, KPIs & allocation ≈ `100.0%` | Matched exactly | **PASS** |
| UT-13 | `test_validators.py::test_password_hashing_uses_scrypt_and_verifies` | Hash starts with `scrypt:`, verifies right password, rejects wrong | Matched exactly | **PASS** |
| UT-14 | `test_validators.py::test_validators_accept_valid_inputs` | Valid username, email, currency, tx_type, Decimal, ISO date accepted | Matched exactly | **PASS** |
| UT-15–18 | `test_validators.py::test_password_validator_rejects_weak_passwords` (4 cases) | Rejects short, all-lower, all-upper, and digit-less passwords | Matched exactly | **PASS** |
| UT-19 | `test_validators.py::test_date_validator_rejects_future_date` | Future date `2099-01-01` raises `ValidationError` | Matched exactly | **PASS** |
| UT-20 | `test_validators.py::test_sort_whitelist_blocks_sql_injection` | Malicious `ORDER BY` string falls back safely to allowlisted column | Matched exactly | **PASS** |
| UT-21 | `test_validators.py::test_indian_currency_formatting` | `₹12,34,567.89`, `-₹5,000.00`, `+₹250.50`, `$1,234,567.89` | Matched exactly | **PASS** |
| UT-22 | `test_edge_cases_unit.py::test_config_helpers_and_production_guard` | `_env_bool`, `_resolve_db_path`, tick/currency fallbacks, `ProductionConfig` secret guard | Matched exactly | **PASS** |
| UT-23 | `test_edge_cases_unit.py::test_seed_weekend_trading_days_and_flat_refresh_bump` | Weekend-only `_trading_days` fallback & zero-delta `+0.50` bump | Matched exactly | **PASS** |
| UT-24 | `test_edge_cases_unit.py::test_all_validator_error_branches` | Every validator failure branch & `parse_positive_int` bounds | Matched exactly | **PASS** |
| UT-25 | `test_edge_cases_unit.py::test_formatting_edge_cases` | Invalid decimal, qty trimming/zero, empty/invalid dates, market cap tiers | Matched exactly | **PASS** |
| UT-26 | `test_edge_cases_unit.py::test_repository_edge_cases` | Missing IDs, category/`read` filters, inactive filter, empty stock list | Matched exactly | **PASS** |
| UT-27 | `test_edge_cases_unit.py::test_portfolio_service_edge_cases` | Unsupported tx_type, closed positions, `exclude_tx_id`, empty series, missing today history | Matched exactly | **PASS** |
| UT-28 | `test_edge_cases_unit.py::test_market_service_and_live_engine_edges` | Invalid range fallback, cache pruning `>1000`, flat direction, swallowed alert error | Matched exactly | **PASS** |
| UT-29 | `test_edge_cases_unit.py::test_auth_admin_transaction_watchlist_service_edges` | Duplicates, `IntegrityError` race, last-admin guard, cross-stock edit, sort/alert edge paths | Matched exactly | **PASS** |

### B. Integration Tests (`tests/integration/` — 23 tests)

| Test ID | Test File & Function | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :---: |
| IT-01 | `test_auth_profile.py::test_registration_login_logout_and_audit_logs` | Register sets `scrypt` hash, headers present, logout clears session, logs recorded | Matched exactly | **PASS** |
| IT-02 | `test_auth_profile.py::test_csrf_protection_rejects_missing_token` | POST without CSRF returns `400 Security Token Invalid` | Matched exactly | **PASS** |
| IT-03 | `test_auth_profile.py::test_inactive_user_cannot_login` | Deactivated account blocked with clear message | Matched exactly | **PASS** |
| IT-04 | `test_auth_profile.py::test_profile_update_and_password_change` | Updates name/bio/currency; wrong old pw rejected; valid change succeeds | Matched exactly | **PASS** |
| IT-05 | `test_live_market_api.py::test_live_market_apis_require_auth` | Anonymous `/api/market/live` & `/live-snapshot` return `401` | Matched exactly | **PASS** |
| IT-06 | `test_live_market_api.py::test_multi_user_consistency_and_transaction_cost_integrity` | User A & B see identical prices; 5 ticks never modify BUY row or cost basis | Matched exactly | **PASS** |
| IT-07 | `test_live_market_api.py::test_dashboard_renders_ticker_disclaimer_and_live_hooks` | Ticker, `LIVE DEMO`, disclaimer, Pause button, JS/CSS hooks rendered | Matched exactly | **PASS** |
| IT-08 | `test_stocks_watchlist_admin.py::test_stock_explorer_search_filter_sort_and_history_api` | Search, sector filter, detail page, API sorting, history & 404 JSON work | Matched exactly | **PASS** |
| IT-09 | `test_stocks_watchlist_admin.py::test_watchlist_crud_duplicate_guard_and_idor` | Add, duplicate block, User B 404 IDOR block, update, API, delete work | Matched exactly | **PASS** |
| IT-10 | `test_stocks_watchlist_admin.py::test_admin_rbac_self_protection_and_immediate_revocation` | 403 for user; self-lockout blocked; demote/deactivate revoke live session; logs & refresh work | Matched exactly | **PASS** |
| IT-11 | `test_stocks_watchlist_admin.py::test_custom_error_pages_and_cli_commands` | HTML/JSON 404; `init-db`, `seed-db`, `create-admin` exit code 0 | Matched exactly | **PASS** |
| IT-12 | `test_stocks_watchlist_admin.py::test_landing_and_health_routes` | `/` shows AurumLedger & disclaimer; `/health` returns `ok` + `is_demo: true` | Matched exactly | **PASS** |
| IT-13 | `test_transactions_dashboard.py::test_transaction_crud_chronological_validation_and_csv` | Buy, oversell reject, sell, invalid buy edit/delete reject, valid edit, filter, CSV, delete | Matched exactly | **PASS** |
| IT-14 | `test_transactions_dashboard.py::test_idor_isolation_between_users` | User B gets `404` viewing/editing/deleting User A's tx; empty summary | Matched exactly | **PASS** |
| IT-15 | `test_transactions_dashboard.py::test_dashboard_and_chart_apis_all_ranges` | Dashboard renders; allocation & performance APIs succeed for all 6 ranges | Matched exactly | **PASS** |
| IT-16 | `test_upgrade_features.py::test_notifications_lifecycle_triggers_and_idor` | Auto triggers (trade, target, profile, admin), IDOR 404, CSRF API mark-read/all, delete | Matched exactly | **PASS** |
| IT-17 | `test_upgrade_features.py::test_transaction_detail_dashboard_spotlights_and_watchlist_filters` | `/transactions/<id>` + IDOR; spotlights, comparison chart, watchlist filters, profile history | Matched exactly | **PASS** |
| IT-18 | `test_upgrade_features.py::test_admin_overview_system_health_and_most_tracked` | Admin renders System Health, Most Tracked Stocks, Admin Activity History | Matched exactly | **PASS** |
| IT-19 | `test_edge_cases_integration.py::test_production_app_factory_and_api_error_handlers` | `create_app("production")`, HTML & JSON `400`/`404`/`405`/`500` handlers | Matched exactly | **PASS** |
| IT-20 | `test_edge_cases_integration.py::test_context_processor_exception_branch_with_active_user` | Header context processor degrades safely on snapshot exception | Matched exactly | **PASS** |
| IT-21 | `test_edge_cases_integration.py::test_decorators_api_and_admin_inactive_branches` | API `401`/`403`, HTML redirects & mid-request inactive user revocation | Matched exactly | **PASS** |
| IT-22 | `test_edge_cases_integration.py::test_cli_refresh_and_create_admin_error_paths` | `refresh-demo-prices` & `create-admin` invalid/duplicate errors | Matched exactly | **PASS** |
| IT-23 | `test_edge_cases_integration.py::test_blueprint_edge_paths` | Auth redirects, open-redirect block, admin `404`, HTML notif actions, profile/stock/tx/watchlist edge paths | Matched exactly | **PASS** |

---

## 3. Pass / Fail Summary

- **Python Version:** `3.14.6`
- **Total Tests Collected:** `52` (`29` unit + `23` integration)
- **Passed:** `52`
- **Failed:** `0`
- **Errors / Skipped:** `0`
- **Execution Duration:** `31.46s`

---

## 4. Application Line Coverage Summary (`pytest --cov=app`)

- **Total Statements:** `2,227`
- **Missed Statements:** `0`
- **Application Line Coverage:** **`100%`** across all **33 non-empty application modules** *(plus 15 empty `__init__.py` files)*
- **Branch Coverage:** **Not measured** (`--cov-branch` was not enabled)
- **HTML Coverage Report:** `htmlcov/index.html` *(generated locally, gitignored)*

| Module | Stmts | Miss | Line Cover |
| :--- | ---: | ---: | :---: |
| `app/__init__.py` | 108 | 0 | **100%** |
| `app/blueprints/admin/routes.py` | 62 | 0 | **100%** |
| `app/blueprints/api/routes.py` | 105 | 0 | **100%** |
| `app/blueprints/auth/routes.py` | 65 | 0 | **100%** |
| `app/blueprints/dashboard/routes.py` | 18 | 0 | **100%** |
| `app/blueprints/main/routes.py` | 20 | 0 | **100%** |
| `app/blueprints/notifications/routes.py` | 42 | 0 | **100%** |
| `app/blueprints/profile/routes.py` | 38 | 0 | **100%** |
| `app/blueprints/stocks/routes.py` | 38 | 0 | **100%** |
| `app/blueprints/transactions/routes.py` | 114 | 0 | **100%** |
| `app/blueprints/watchlist/routes.py` | 69 | 0 | **100%** |
| `app/cli.py` | 60 | 0 | **100%** |
| `app/config.py` | 65 | 0 | **100%** |
| `app/db/connection.py` | 33 | 0 | **100%** |
| `app/db/seed.py` | 92 | 0 | **100%** |
| `app/extensions.py` | 3 | 0 | **100%** |
| `app/repositories/audit_repo.py` | 25 | 0 | **100%** |
| `app/repositories/notification_repo.py` | 48 | 0 | **100%** |
| `app/repositories/stock_repo.py` | 57 | 0 | **100%** |
| `app/repositories/transaction_repo.py` | 64 | 0 | **100%** |
| `app/repositories/user_repo.py` | 79 | 0 | **100%** |
| `app/repositories/watchlist_repo.py` | 40 | 0 | **100%** |
| `app/services/admin_service.py` | 62 | 0 | **100%** |
| `app/services/auth_service.py` | 71 | 0 | **100%** |
| `app/services/live_market_engine.py` | 128 | 0 | **100%** |
| `app/services/market_service.py` | 39 | 0 | **100%** |
| `app/services/notification_service.py` | 24 | 0 | **100%** |
| `app/services/portfolio_service.py` | 212 | 0 | **100%** |
| `app/services/transaction_service.py` | 89 | 0 | **100%** |
| `app/services/watchlist_service.py` | 101 | 0 | **100%** |
| `app/utils/decorators.py` | 56 | 0 | **100%** |
| `app/utils/formatting.py` | 84 | 0 | **100%** |
| `app/utils/validators.py` | 116 | 0 | **100%** |
| **TOTAL** *(incl. 15 empty `__init__.py`)* | **2,227** | **0** | **100%** |

---

## 5. Security, JavaScript & Database Verification Summary

- **Password Storage:** Verified `scrypt` hashing (`Werkzeug`) — zero plaintext storage.
- **CSRF Protection:** Verified missing CSRF token returns HTTP `400` on form POSTs; AJAX endpoints enforce `X-CSRFToken`.
- **SQL Injection Safety:** 100% bound `?` parameters; dynamic `ORDER BY` verified against strict allowlist (`UT-20`).
- **IDOR Isolation:** Verified cross-user `404` responses on transactions (`IT-14`, `IT-17`), watchlists (`IT-09`), and notifications (`IT-16`).
- **RBAC & Immediate Revocation:** Verified non-admin `403`, mid-request inactive revocation, self-lockout protection, and immediate privilege revocation on demotion (`IT-10`, `IT-21`).
- **Content Security Policy & XSS:** Template scan confirmed `0` inline executable `<script>` tags, `0` `|safe` filters, and `0` `href="#"` placeholders.
- **JavaScript Syntax:** `node --check` passed on all 5 JS files (`app.js`, `charts.js`, `filters.js`, `live_market.js`, `transactions.js`).
- **SQLite Integrity:** `PRAGMA quick_check` on `instance/portfolio.db` returned **`ok`**.

---

## 6. Automated vs. Manually Verified Distinction

- **Automated Verification:** All `52` Pytest unit & integration tests, `100%` application line coverage (`2,227 / 2,227`, `0` missed; branch coverage not measured), schema/constraint checks, static template/secret scans, JS syntax checks (`node --check`), and SQLite `PRAGMA quick_check`.
- **Manual UI Verification (Reported by Project Author — *not* re-run by agent browser):** Main dashboard, login/register pages, animations, live ticker, charts, and navigation were manually verified by the project author prior to documentation updates.


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
