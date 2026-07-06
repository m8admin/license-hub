import sqlite3
import os
from contextlib import contextmanager
from app.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS vendors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    website TEXT,
    currency TEXT NOT NULL DEFAULT 'USD',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS providers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    website TEXT,
    region TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_id INTEGER NOT NULL REFERENCES vendors(id),
    name TEXT NOT NULL,
    category TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(vendor_id, name)
);
CREATE INDEX IF NOT EXISTS idx_products_vendor ON products(vendor_id);

CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id),
    name TEXT NOT NULL,
    license_type TEXT NOT NULL CHECK(license_type IN ('subscription','perpetual','volume')),
    billing_term TEXT NOT NULL CHECK(billing_term IN ('monthly','annual','one_time','other')),
    seat_unit TEXT NOT NULL DEFAULT 'user' CHECK(seat_unit IN ('user','device','site')),
    currency TEXT NOT NULL DEFAULT 'USD',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_plans_product ON plans(product_id);

CREATE TABLE IF NOT EXISTS license_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL REFERENCES plans(id),
    seats_total INTEGER NOT NULL DEFAULT 1,
    purchase_date TEXT,
    renewal_date TEXT,
    auto_renew INTEGER NOT NULL DEFAULT 0,
    purchased_price REAL,
    currency TEXT NOT NULL DEFAULT 'USD',
    installment_months INTEGER NOT NULL DEFAULT 1 CHECK(installment_months BETWEEN 1 AND 24),
    purchase_source TEXT,
    source_url TEXT,
    contract_ref TEXT,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','expired','cancelled')),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_license_assets_plan ON license_assets(plan_id);
CREATE INDEX IF NOT EXISTS idx_license_assets_renewal ON license_assets(renewal_date);

CREATE TABLE IF NOT EXISTS price_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL REFERENCES plans(id),
    price REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    price_type TEXT NOT NULL CHECK(price_type IN ('purchased','list','reseller_quote','store_page')),
    source_name TEXT,
    source_url TEXT,
    observed_date TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_price_obs_plan ON price_observations(plan_id, observed_date);

CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    license_asset_id INTEGER NOT NULL REFERENCES license_assets(id),
    assigned_to_type TEXT NOT NULL CHECK(assigned_to_type IN ('user','desktop')),
    user_name TEXT,
    user_email TEXT,
    desktop_name TEXT,
    department TEXT,
    assigned_date TEXT NOT NULL,
    unassigned_date TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_assignments_asset ON assignments(license_asset_id);
CREATE INDEX IF NOT EXISTS idx_assignments_active ON assignments(license_asset_id, unassigned_date);

CREATE TABLE IF NOT EXISTS auth_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    authenticated_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    return column in [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _migrate(conn: sqlite3.Connection):
    if not _column_exists(conn, "license_assets", "provider_id"):
        conn.execute("ALTER TABLE license_assets ADD COLUMN provider_id INTEGER REFERENCES providers(id)")
    if not _column_exists(conn, "price_observations", "provider_id"):
        conn.execute("ALTER TABLE price_observations ADD COLUMN provider_id INTEGER REFERENCES providers(id)")
    if not _column_exists(conn, "vendors", "currency"):
        conn.execute("ALTER TABLE vendors ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD'")
    if not _column_exists(conn, "license_assets", "currency"):
        conn.execute("ALTER TABLE license_assets ADD COLUMN currency TEXT NOT NULL DEFAULT 'USD'")
    if not _column_exists(conn, "license_assets", "installment_months"):
        conn.execute("ALTER TABLE license_assets ADD COLUMN installment_months INTEGER NOT NULL DEFAULT 1")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_license_assets_provider ON license_assets(provider_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_price_obs_provider ON price_observations(provider_id)")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
