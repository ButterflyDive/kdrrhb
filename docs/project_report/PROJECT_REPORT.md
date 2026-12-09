# AurumLedger — Stock Portfolio Tracker (Internship Project Report)

> **Editable Academic Submission Draft** — Replace bracketed placeholders (`[...]`) with your personal and institutional details before submission.  
> **Project Repository:** https://github.com/loki2909-hub/AurumLedger-Stock-Portfolio  
> **Disclaimer:** *Demo Data — Not Live Market Prices. SIMULATED LIVE MARKET — DEMO DATA, NOT REAL MARKET PRICES.*

---

## 1. Title Page

- **Title:** AurumLedger — Stock Portfolio Tracker
- **Subtitle:** Full-Stack Multi-User Portfolio Analytics Platform with Simulated Live NSE Market Engine
- **Submitted By:** `[Student Full Name]` (`[Roll Number / Register Number]`)
- **Degree / Branch:** `[Degree & Branch, e.g., B.E. Computer Science & Engineering]`
- **Institution:** `[College / University Name]`
- **Internship Organization:** CodeAlpha *(Software / Python Development Internship — edit if different)*
- **Faculty Guide:** `[Guide Name & Designation]`
- **Submission Date:** `[Month Year]`

---

## 2. Certificate Page *(Editable Template — Do Not Invent Signatures)*

> This is to certify that the internship project report entitled **"AurumLedger — Stock Portfolio Tracker"** is a bonafide record of work carried out by **`[Student Full Name]`** (`[Roll Number]`) under the guidance of **`[Guide Name]`** during `[Internship Start Date]` to `[Internship End Date]` in partial fulfillment of the requirements for `[Degree / Internship Program]`.
>
> | Internal Guide | Head of Department | External Examiner / Mentor |
> | :--- | :--- | :--- |
> | Signature: `__________________` | Signature: `__________________` | Signature: `__________________` |
> | Name: `[Guide Name]` | Name: `[HOD Name]` | Name: `[Mentor Name]` |
> | Date: `[DD/MM/YYYY]` | Date: `[DD/MM/YYYY]` | Date: `[DD/MM/YYYY]` |

---

## 3. Declaration

I, **`[Student Full Name]`** (`[Roll Number]`), hereby declare that the project report entitled **"AurumLedger — Stock Portfolio Tracker"** submitted to **`[College / University Name]`** is an original record of work carried out by me. All stock prices displayed in the application are locally generated simulated demo values for educational use only, and no real-money trading or live NSE exchange connection is claimed.

- **Place:** `[City]`
- **Date:** `[DD/MM/YYYY]`
- **Signature:** `__________________` (`[Student Full Name]`)

---

## 4. Acknowledgement

I express my sincere gratitude to **`[Guide Name]`**, **`[HOD Name]`**, and **`[College / University Name]`** for their academic guidance and support. I also thank the mentors at **CodeAlpha** for providing the opportunity to build this full-stack internship project, as well as the open-source communities behind Python, Flask, SQLite, Chart.js, and Pytest.

---

## 5. Abstract

**AurumLedger** is a full-stack, multi-user web application developed using **Python 3.14.6**, **Flask 3.1.3**, **SQLite 3**, **HTML5/CSS3/JavaScript**, and a pinned local build of **Chart.js 4.4.8**. Designed for educational portfolio tracking of **20 Indian NSE demo equities** in **INR (₹)**, the system derives all holdings, weighted-average cost basis, realized/unrealized profit and loss, daily P&L, return percentages, and allocation weights chronologically from immutable `BUY`/`SELL` transaction records using Python's `Decimal` module (`ROUND_HALF_UP`). Key capabilities include secure `scrypt` authentication, global CSRF protection, strict IDOR isolation, database-backed notifications, watchlists with price-target alerts, a thread-safe simulated live market engine (4-second bounded random walk with ticker and in-place chart updates), CSV export, and a role-based admin dashboard with live DB role checks and audit logging. Automated verification via Pytest achieved **52/52 passing tests** (`0` failed, `0` skipped) and **100% application line coverage** (`2,227 / 2,227` statements, `0` missed; branch coverage was not measured).

---

## 6. Table of Contents

1. Title Page
2. Certificate Page
3. Declaration
4. Acknowledgement
5. Abstract
6. Table of Contents
7. Introduction
8. Problem Statement
9. Existing System
10. Proposed System
11. Project Objectives
12. Scope of the Project
13. Hardware Requirements
14. Software Requirements
15. Technologies Used
16. System Architecture
17. Database Design
18. ER Diagram
19. Data Flow Diagrams (Level 0 & Level 1)
20. Complete Module Descriptions
21. Functional Requirements
22. Non-Functional Requirements
23. Security Implementation
24. Testing Methodology & Test Results
25. Advantages and Limitations
26. Future Enhancements
27. Conclusion
28. References

---

## 7. Introduction

Retail investors and computer science learners frequently need a structured way to record stock purchases and sales, monitor profit/loss accurately across multiple lots, and visualize sector diversification. **AurumLedger — Stock Portfolio Tracker** addresses this need as a clean, modular, internship-grade fintech web application using **demo NSE market data**. Its architecture strictly separates HTTP routing, business logic, SQLite persistence, and responsive dark-neon/dark-fintech UI styling while upholding modern web-security practices.

---

## 8. Problem Statement

Tracking equity portfolios manually via spreadsheets or simple single-file scripts commonly leads to:
- Floating-point rounding errors in cost-basis and profit/loss calculations.
- Chronologically invalid transaction histories (e.g., selling more shares than owned or deleting an earlier buy required by a later sell).
- Lack of multi-user isolation, secure password storage, CSRF protection, and audit trails.
- Absence of interactive visualizations, watchlist alerts, and realistic simulated market movement for educational demonstration.

---

## 9. Existing System

Conventional student-level trackers and manual spreadsheets typically suffer from:
- Flat, non-relational storage with duplicate cached holding totals that drift out of sync.
- Plaintext or weak password handling and no role-based access control.
- Static mock data with no historical series or live simulated price updates.
- Reliance on external CDNs that break offline during academic evaluations.

---

## 10. Proposed System

AurumLedger implements a **4-tier modular architecture** (Blueprints → Services → Repositories → SQLite) where:
- **Transactions are the single source of truth**, replayed chronologically with Python `Decimal`.
- **20 NSE demo equities** carry 1 year of deterministic historical weekday prices (`5,200` seeded rows).
- A **thread-safe simulated live market engine** moves demo prices every `4.0s` via a bounded random walk without mutating trade history.
- **Security is built in**: `scrypt` hashing, CSRF tokens, strict CSP (`script-src 'self'`), parameterized SQL, allowlisted sorting, IDOR checks, and live-DB admin RBAC.
- **Chart.js 4.4.8** runs locally with zero CDN requirement.
- **Automated Quality:** `52` passing Pytest tests with `100%` application line coverage (`2,227 / 2,227` statements; branch coverage not measured).

---

## 11. Project Objectives

1. Build a modular, maintainable multi-user Flask application using the Application Factory pattern.
2. Implement exact `Decimal`-based weighted-average cost basis and chronological balance validation.
3. Deliver secure authentication, profile management, CSRF, IDOR isolation, audit logging, and RBAC.
4. Provide an interactive dark-fintech dashboard with live simulated ticker, KPIs, and Chart.js visualizations.
5. Support stock exploration, watchlist target tracking, automated notifications, and CSV export.
6. Verify reliability via isolated automated Pytest unit and integration tests.

---

## 12. Scope of the Project

**In Scope:** Multi-user web app for educational tracking of 20 simulated Indian NSE stocks (`INR`), CRUD transactions, historical & simulated live charts, watchlists, notifications, admin panel, audit logs, CSV export, and automated tests.  
**Out of Scope:** Live NSE/BSE market API feeds, real-money order execution, broker integration, live foreign-exchange conversion, and tax-filing computation.

---

## 13. Hardware Requirements

- **Processor:** Dual-core CPU (Intel Core i3 / AMD Ryzen 3 or higher)
- **RAM:** 4 GB minimum (8 GB recommended)
- **Disk Space:** 500 MB free space (for Python, `.venv`, SQLite DB, and docs)
- **Display:** 1280×720 or higher (responsive layout supports mobile down to 390px)

---

## 14. Software Requirements

- **Operating System:** Windows 10/11 (also compatible with Linux/macOS)
- **Python Runtime:** Python `3.14.6` (64-bit)
- **Web Browser:** Modern Chromium, Firefox, or Edge browser
- **Editor / Tools:** Visual Studio Code, Git, PowerShell 5.1+

---

## 15. Technologies Used

`Python 3.14.6`, `Flask 3.1.3`, `Flask-WTF 1.3.0`, `Werkzeug 3.1.9` (`scrypt`), `WTForms 3.3.2`, `Jinja2 3.1.6`, `python-dotenv 1.2.4`, `SQLite 3` (stdlib `sqlite3`), `HTML5`, `CSS3`, `JavaScript (ES6+)`, `Chart.js 4.4.8` (local vendor), `pytest 8.4.2`, `pytest-cov 7.1.0`, `coverage 7.18.0`.

---

## 16. System Architecture

*(Editable Mermaid source: `docs/diagrams/01_system_architecture.mmd`)*

AurumLedger follows a strict layered architecture: **Client Tier** (HTML5/CSS3/JS + local Chart.js) → **HTTP Security Middleware** (CSP, security headers, CSRFProtect, `@login_required`/`@admin_required`) → **10 Flask Blueprints** (`main`, `auth`, `dashboard`, `transactions`, `stocks`, `watchlist`, `notifications`, `profile`, `admin`, `api`) → **8 Service Modules** → **6 Parameterized Repositories** → **SQLite 3 (`instance/portfolio.db`)**.

---

## 17. Database Design

*(Foreign keys enabled on every connection via `PRAGMA foreign_keys = ON` and `WAL` journal mode.)*

- **`users`** — Accounts, `scrypt` hashes, role (`user`/`admin`), `is_active`, currency (`INR`/`USD`/`EUR`/`GBP`), bio.
- **`stocks`** — 20 seeded NSE demo stocks, sector, OHLC/52W ranges, market cap (₹ Cr), `is_demo`.
- **`stock_price_history`** — 1-year weekday closing prices (`FK stock_id → stocks.id ON DELETE CASCADE`, `UNIQUE(stock_id, price_date)`).
- **`transactions`** — Immutable-by-engine `BUY`/`SELL` trade ledger (`FK user_id → users.id CASCADE`, `FK stock_id → stocks.id RESTRICT`).
- **`watchlist`** — User saved symbols with target price & notes (`UNIQUE(user_id, stock_id)`, `CASCADE`).
- **`notifications`** — User-scoped notifications (`FK user_id → users.id CASCADE`, category check, `is_read`).
- **`audit_logs`** — Security & admin trail (`FK actor_user_id → users.id SET NULL`).

---

## 18. ER Diagram

See editable Mermaid diagram: **`docs/diagrams/02_er_diagram.mmd`**.

## 19. Data Flow Diagrams (Level 0 & Level 1)

See editable Mermaid diagrams: **`docs/diagrams/03_dfd_level_0.mmd`**, **`docs/diagrams/04_dfd_level_1.mmd`**, and application workflow **`docs/diagrams/05_application_workflow.mmd`**.

---

## 20. Complete Module Descriptions

Full specifications (purpose, workflow, inputs, outputs, implementation details) are documented in **`docs/module_documentation/MODULE_DOCUMENTATION.md`** for all 11 modules: Authentication, User Profile & Security, Portfolio Dashboard, BUY/SELL Transactions, Stock Explorer, Watchlist & Alerts, Simulated Live Market Engine, Portfolio Analytics & Charts, Notifications, Admin Dashboard, and CSV Export.

---

## 21. Functional Requirements

- Users can register, sign in, sign out, update profile, change password, and review account activity.
- Users can add, view details, edit, delete, filter, sort, paginate, and export `BUY`/`SELL` transactions.
- System calculates holdings, weighted-average cost, realized/unrealized P&L, daily P&L, return %, and allocation dynamically.
- Users can browse/search (`Ctrl+K`) 20 NSE demo stocks, inspect 1Y price charts, and manage target-price watchlists.
- System emits real DB notifications on trades, watchlist hits, profile/security edits, and admin actions.
- Live simulated ticker updates prices and dashboard valuation every `4.0s` without full-page reload.
- Administrators can view metrics/health, manage user roles & status, refresh demo prices, and filter audit logs.

---

## 22. Non-Functional Requirements

- **Accuracy:** `Decimal` (`ROUND_HALF_UP`) financial math preventing binary float drift.
- **Security:** `scrypt` hashing, CSRF, strict CSP, parameterized SQL, IDOR protection, live-DB RBAC.
- **Performance:** Indexed SQLite tables, WAL mode, mutex-protected ticks, `1.5s` poll rate limit, in-place Chart.js updates.
- **Usability & Accessibility:** Responsive desktop/tablet/mobile layouts, keyboard `Ctrl+K`/`Esc`, and full `prefers-reduced-motion` support.
- **Maintainability:** Clean separation across blueprints, services, repositories, templates, CSS, JS, and isolated pytest suites (`100%` application line coverage; branch coverage not measured).

---

## 23. Security Implementation

- Passwords hashed with `scrypt` (`Werkzeug`), never logged or exposed.
- Global `Flask-WTF` CSRF verification on forms and AJAX `X-CSRFToken` headers.
- HTTP headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and strict CSP (`script-src 'self'`).
- 100% bound SQL placeholders (`?`) plus strict `ORDER BY` allowlist mapping (`normalize_sort`).
- Strict `user_id` ownership checks on transactions, watchlists, and notifications (IDOR returns `404`).
- Fresh SQLite role/active verification on every admin request; self-lockout and last-admin protection.
- Zero hardcoded secrets or default admin credentials; `SECRET_KEY` required in production; `.env` & `*.db` excluded via `.gitignore`.

---

## 24. Testing Methodology & Test Results

Detailed test cases (`UT-01`–`UT-29`, `IT-01`–`IT-23`) and full module coverage tables are documented in **`docs/testing_report/TESTING_REPORT.md`**.
- **Executed Suite:** `.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing --cov-report=html` (`Python 3.14.6`)
- **Result:** **`52 passed, 0 failed, 0 skipped`** in `31.46s` (**`100%` application line coverage**: `2,227 / 2,227` statements, `0` missed across all 33 non-empty application modules).
- **Coverage Scope Note:** `100%` refers strictly to **line/statement coverage**; **branch coverage was NOT measured** (`--cov-branch` was not enabled).
- **Additional Checks:** JavaScript syntax checks (`node --check`) passed on all 5 JS files; SQLite `PRAGMA quick_check` returned `ok`.
- **Manual UI Verification:** Main dashboard, login/register, animations, live ticker, charts, and navigation were manually checked by the project author.

---

## 25. Advantages and Limitations

**Advantages:** Modular architecture, exact `Decimal` ledger math, offline-ready Chart.js, strong security posture, live simulated ticker, real event-driven notifications, and `52/52` passing automated tests (`100%` application line coverage; branch coverage not measured).  
**Limitations:** Uses simulated demo NSE prices (no live exchange API); currency selector changes display formatting only (no live FX conversion); single-node SQLite storage suited to educational/small deployments; no dividend/tax-lot reporting yet.

---

## 26. Future Enhancements

- Authorized live market-data API integration with caching and compliance safeguards.
- Live foreign-exchange (FX) conversion for multi-currency portfolios.
- Dividend tracking, corporate actions (splits/bonuses), and FIFO/LIFO tax-lot reporting.
- PDF portfolio statements and scheduled email/push alerts.
- Two-factor authentication (TOTP) and PostgreSQL migration for horizontal scaling.

---

## 27. Conclusion

**AurumLedger — Stock Portfolio Tracker** successfully demonstrates a complete, secure, and well-tested full-stack financial analytics platform. By combining clean layered Flask architecture, `Decimal`-accurate ledger replay, a bounded simulated live market engine, responsive dark-neon/dark-fintech UI, strict security controls, and **52 passing automated tests (`100%` application line coverage, `2,227 / 2,227` statements; branch coverage not measured)**, the project fulfills its educational internship objectives accurately and transparently.

---

## 28. References

1. Python Software Foundation — *Python 3.14 Documentation (`decimal`, `sqlite3`, `threading`)*: https://docs.python.org/3/
2. Pallets Projects — *Flask 3.1 Documentation*: https://flask.palletsprojects.com/
3. Pallets Projects — *Werkzeug Security Utilities (`scrypt`)*: https://werkzeug.palletsprojects.com/
4. WTForms / Flask-WTF Documentation — *CSRF Protection*: https://flask-wtf.readthedocs.io/
5. SQLite Consortium — *SQLite Foreign Key Support & WAL Mode*: https://www.sqlite.org/docs.html
6. Chart.js Contributors — *Chart.js 4.4 Documentation*: https://www.chartjs.org/docs/latest/
7. Pytest Documentation — *Fixtures, `tmp_path`, & `pytest-cov`*: https://docs.pytest.org/
8. OWASP Foundation — *OWASP Top 10 Web Application Security Risks (IDOR, Injection, CSRF)*: https://owasp.org/


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
