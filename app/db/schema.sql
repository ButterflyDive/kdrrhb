-- Stock Portfolio Tracker SQLite Schema
-- Foreign keys are enabled per connection via PRAGMA foreign_keys = ON.

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE
        CHECK (length(username) BETWEEN 3 AND 30),
    email TEXT NOT NULL UNIQUE
        CHECK (length(email) BETWEEN 5 AND 254),
    full_name TEXT NOT NULL
        CHECK (length(trim(full_name)) BETWEEN 2 AND 100),
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user'
        CHECK (role IN ('user', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),
    currency TEXT NOT NULL DEFAULT 'INR'
        CHECK (currency IN ('INR', 'USD', 'EUR', 'GBP')),
    bio TEXT NOT NULL DEFAULT ''
        CHECK (length(bio) <= 400),
    last_login_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS stocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL UNIQUE
        CHECK (length(trim(symbol)) BETWEEN 1 AND 20),
    company_name TEXT NOT NULL
        CHECK (length(trim(company_name)) BETWEEN 2 AND 120),
    sector TEXT NOT NULL
        CHECK (length(trim(sector)) BETWEEN 2 AND 60),
    exchange TEXT NOT NULL DEFAULT 'NSE',
    current_price REAL NOT NULL
        CHECK (current_price > 0),
    previous_close REAL NOT NULL
        CHECK (previous_close > 0),
    day_high REAL NOT NULL
        CHECK (day_high > 0),
    day_low REAL NOT NULL
        CHECK (day_low > 0),
    week52_high REAL NOT NULL
        CHECK (week52_high > 0),
    week52_low REAL NOT NULL
        CHECK (week52_low > 0),
    market_cap_cr REAL NOT NULL DEFAULT 0
        CHECK (market_cap_cr >= 0),
    description TEXT NOT NULL DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 1
        CHECK (is_demo IN (0, 1)),
    price_updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS stock_price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stock_id INTEGER NOT NULL,
    price_date TEXT NOT NULL,
    close_price REAL NOT NULL
        CHECK (close_price > 0),
    FOREIGN KEY (stock_id) REFERENCES stocks(id) ON DELETE CASCADE,
    UNIQUE (stock_id, price_date)
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    stock_id INTEGER NOT NULL,
    tx_type TEXT NOT NULL
        CHECK (tx_type IN ('BUY', 'SELL')),
    quantity REAL NOT NULL
        CHECK (quantity > 0),
    price_per_share REAL NOT NULL
        CHECK (price_per_share > 0),
    fees REAL NOT NULL DEFAULT 0
        CHECK (fees >= 0),
    tx_date TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
        CHECK (length(notes) <= 300),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (stock_id) REFERENCES stocks(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    stock_id INTEGER NOT NULL,
    target_price REAL
        CHECK (target_price IS NULL OR target_price > 0),
    notes TEXT NOT NULL DEFAULT ''
        CHECK (length(notes) <= 250),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (stock_id) REFERENCES stocks(id) ON DELETE CASCADE,
    UNIQUE (user_id, stock_id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id INTEGER,
    action TEXT NOT NULL
        CHECK (length(trim(action)) BETWEEN 2 AND 80),
    target_type TEXT,
    target_id INTEGER,
    details TEXT NOT NULL DEFAULT ''
        CHECK (length(details) <= 500),
    ip_address TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    category TEXT NOT NULL DEFAULT 'info'
        CHECK (category IN ('trade', 'watchlist', 'security', 'profile', 'admin', 'system', 'info')),
    title TEXT NOT NULL
        CHECK (length(trim(title)) BETWEEN 2 AND 120),
    message TEXT NOT NULL
        CHECK (length(trim(message)) BETWEEN 2 AND 400),
    link_url TEXT NOT NULL DEFAULT '',
    is_read INTEGER NOT NULL DEFAULT 0
        CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_tx_user_date
    ON transactions (user_id, tx_date DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_tx_user_stock
    ON transactions (user_id, stock_id, tx_date ASC, id ASC);

CREATE INDEX IF NOT EXISTS idx_price_history_stock_date
    ON stock_price_history (stock_id, price_date ASC);

CREATE INDEX IF NOT EXISTS idx_price_history_date
    ON stock_price_history (price_date DESC);

CREATE INDEX IF NOT EXISTS idx_watchlist_user
    ON watchlist (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_stocks_sector
    ON stocks (sector);

CREATE INDEX IF NOT EXISTS idx_audit_created
    ON audit_logs (created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_audit_actor
    ON audit_logs (actor_user_id);

CREATE INDEX IF NOT EXISTS idx_notifications_user_unread
    ON notifications (user_id, is_read, created_at DESC, id DESC);
