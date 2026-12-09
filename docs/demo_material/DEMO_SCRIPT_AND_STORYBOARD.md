# Project Demonstration Script & Recording Storyboard — AurumLedger

> **Note:** No actual video recording file is generated here. This document provides the complete spoken narration script and step-by-step screen recording plan for a clean **6–8 minute** internship evaluation demo.

**Recommended Setup Before Recording:**
- Browser zoom at `100%`, desktop resolution `1920×1080` (or `1280×720`), dark mode clean window without extra bookmarks.
- Start app in `D:\CodeAlpha\CodeAlpha_StockPortfolio` with `.\.venv\Scripts\python.exe run.py`.
- Prepare one standard investor account (with 4–5 NSE trades & 2 watchlist items, one with target hit) and one admin account created via `flask --app run.py create-admin`. *(Never display real personal passwords on screen.)*

---

## Complete Recording Storyboard (12 Scenes · ~7 Minutes)

| Scene | Time | Screen / Route | Action on Screen | Key Narration Point |
| :-: | :-: | :--- | :--- | :--- |
| **1** | `0:00–0:30` | Landing (`/`) | Load landing page, pause for hero stagger reveal & floating snapshot card | Introduce AurumLedger, internship scope, and explicit **Demo Data — Not Live Market Prices** disclaimer |
| **2** | `0:30–1:00` | Landing (`/`) | Scroll slowly over the 4 color-coded neon feature cards | Highlight Decimal math, Chart.js analytics, scrypt/CSRF/RBAC security, and watchlist targets |
| **3** | `1:00–1:30` | `/auth/register` → `/auth/login` | Briefly show glassmorphism register page, switch to login, sign in | Explain password rules, scrypt hashing, CSRF token, and hardened session cookies |
| **4** | `1:30–2:30` | Dashboard (`/dashboard/`) | Show KPI cards, animated counters, Best/Lowest spotlights, and **Live Ticker** | Point out pulsing `LIVE DEMO` pill, 4s simulated bounded random walk, green/red flash updates |
| **5** | `2:30–3:15` | Dashboard Charts | Click `7D` → `1M` → `6M` → `1Y` → `ALL`; toggle `Stock` ↔ `Sector` donut; pause/resume ticker | Explain in-place Chart.js updates (no chart recreation) and local pinned vendor Chart.js |
| **6** | `3:15–4:00` | Transactions (`/transactions/`) | Add a `BUY` trade (show live preview), attempt an invalid oversell (show rejection), view `/transactions/<id>`, export CSV | Demonstrate chronological `Decimal` ledger guard, IDOR safety, and CSV download with disclaimer |
| **7** | `4:00–4:40` | Quick Search (`Ctrl+K`) & Stock Explorer (`/stocks/`) | Press `Ctrl+K`, type `TCS`, jump to `/stocks/TCS`, switch historical chart ranges | Highlight sector filters, mobile sort dropdowns, 52W range, and watchlist target comparison |
| **8** | `4:40–5:15` | Watchlist (`/watchlist/`) | Add a stock with a target price below current demo price, show `Target Reached` pill, filter by status | Show real DB target comparison and automatic alert trigger |
| **9** | `5:15–5:40` | Notifications (Bell + `/notifications/`) | Open bell dropdown, show unread count, click `Mark all read`, open full history page | Explain real event-driven notifications (no fake static items) |
| **10** | `5:40–6:05` | Profile (`/profile/`) | Update bio/currency preference, scroll to **Account Activity History** | Note honestly that currency changes display formatting only (no live FX conversion) |
| **11** | `6:05–6:45` | Admin (`/admin/`, `/admin/users`, `/admin/audit-logs`) | Log in as admin (separate window or after logout), show System Health, Most Tracked Stocks, Refresh Demo Prices, audit logs | Explain live DB role re-check, self-lockout protection, and immediate privilege revocation |
| **12** | `6:45–7:15` | Terminal + Mobile Preview | Show `pytest -v` result (`39 passed`) and resize browser to `390×844` mobile drawer & ticker | Close with test/security summary, GitHub URL, and future scope |

---

## Full Spoken Demonstration Script

**[0:00 — Opening & Landing Page]**  
"Hello everyone. Today I am presenting **AurumLedger — Stock Portfolio Tracker**, a full-stack internship project built with Python Flask, SQLite, HTML/CSS/JavaScript, and a pinned local copy of Chart.js. Before diving in, I want to highlight the disclaimer visible right at the top: **all prices in AurumLedger are simulated demo data for educational use — there is no live NSE connection or real-money trading.**"

**[0:30 — Features & Auth]**  
"The landing page introduces our four core pillars: Decimal-accurate weighted-average cost math, interactive Chart.js analytics, multi-user security with RBAC, and watchlist price target tracking. Let's sign in through our dark glassmorphism login page. Under the hood, passwords are stored using `scrypt` hashing via Werkzeug, every form and AJAX POST is protected by Flask-WTF CSRF tokens, and our Content Security Policy blocks inline executable scripts."

**[1:30 — Dashboard & Simulated Live Market Engine]**  
"Once signed in, we land on the portfolio dashboard. At the top you'll notice the scrolling **Live Demo** market ticker for 20 seeded Indian NSE equities. Every four seconds, a thread-safe server-side market engine applies a bounded, mean-reverting random walk using `Decimal` arithmetic — clamping each step to ±0.45%, keeping prices inside an ±8% session band, and enforcing a ₹10 safety floor. Watch how the KPI cards, holdings table, and spotlights flash green on gains and red on drops without reloading the page — and notice the Pause/Resume button if you want to freeze updates."

**[2:30 — Interactive Charts]**  
"All charts run from a local Chart.js 4.4.8 file with zero CDN dependency. I can switch the performance curve between `7D`, `1M`, `3M`, `6M`, `1Y`, and `ALL` to compare portfolio value against cost basis, toggle the allocation donut between Stock and Sector, and inspect Invested vs. Current Value per holding. On every live tick, the engine updates the existing Chart.js datasets in place so transitions remain smooth."

**[3:15 — Transactions & Chronological Guards]**  
"Moving to Transactions, every holding and P&L value is derived by replaying these records chronologically — we never store duplicate mutable totals. Let's add a BUY trade and watch the live cost preview calculate gross value plus brokerage fees. Now, if I try to sell more shares than I own, the backend simulation rejects it cleanly before modifying SQLite. Clicking `View` opens the full transaction detail page, and clicking `Export CSV` downloads the ledger with a demo disclaimer column."

**[4:00 — Quick Search, Stock Explorer & Watchlist]**  
"I can press `Ctrl+K` from any page to search the NSE catalog instantly. Opening `TCS` shows its day range, 52-week range, historical chart, and my current position. In Watchlist, I can filter by target status, sort by distance to target, and set custom target prices. When a demo price reaches or exceeds my target, the system automatically creates a database-backed notification."

**[5:15 — Notifications & Profile]**  
"Opening the notification bell shows real events generated from my trades, target hits, and profile updates. Marking them read calls a CSRF-protected JSON API and updates both badges immediately. In Profile Settings, users can manage name, bio, preferred display symbol, password, and view their own audit activity history. Note that changing display currency changes formatting only — it does not perform live FX conversion."

**[6:05 — Admin Dashboard & Testing]**  
"Finally, signing in as an administrator opens `/admin/`. Notice our RBAC decorator re-queries the SQLite role and active flag on every request, so demoting or deactivating an admin takes effect immediately, and admins cannot lock themselves out. Here we see platform metrics, most-tracked stocks, a System Health check showing foreign keys and `PRAGMA quick_check`, a controlled demo price refresh button, and searchable audit logs. In the terminal, our automated Pytest suite verifies the engine, Decimal math, CSRF, IDOR isolation, RBAC, and APIs with **39 passing tests**. Thank you for watching!"


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
