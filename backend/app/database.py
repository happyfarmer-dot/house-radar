import sqlite3
from contextlib import contextmanager
from typing import Iterable, Tuple

from .config import DB_PATH


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: Iterable[Tuple[str, str]]) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for col_name, col_def in columns:
        if col_name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")


def init_db() -> None:
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS lvr_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lvr_serial TEXT UNIQUE,
                season_code TEXT DEFAULT '',
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                community_name TEXT DEFAULT '',
                address TEXT DEFAULT '',
                property_type TEXT NOT NULL,
                transaction_date TEXT NOT NULL,
                total_price_wan REAL NOT NULL,
                total_area_ping REAL NOT NULL,
                parking_price_wan REAL DEFAULT 0,
                parking_area_ping REAL DEFAULT 0,
                house_area_ping REAL NOT NULL,
                unit_price_wan REAL NOT NULL,
                floor INTEGER DEFAULT 1,
                total_floors INTEGER DEFAULT 1,
                age_years REAL,
                rooms INTEGER,
                bathrooms INTEGER,
                has_parking INTEGER DEFAULT 0,
                lat REAL,
                lng REAL,
                note TEXT DEFAULT '',
                is_special_trade INTEGER DEFAULT 0,
                created_at TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS property_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fingerprint TEXT UNIQUE NOT NULL,
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                canonical_title TEXT NOT NULL,
                lowest_price_wan REAL NOT NULL,
                lowest_listing_id INTEGER,
                platform_count INTEGER DEFAULT 1,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS geocode_cache (
                address_key TEXT PRIMARY KEY,
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                lat REAL,
                lng REAL,
                nearest_station_name TEXT DEFAULT '',
                nearest_station_line TEXT DEFAULT '',
                nearest_station_m INTEGER,
                provider TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                source_platform TEXT DEFAULT 'unknown',
                property_group_id INTEGER REFERENCES property_groups(id) ON DELETE SET NULL,
                market_type TEXT NOT NULL,
                title TEXT NOT NULL,
                city TEXT NOT NULL,
                district TEXT NOT NULL,
                community_name TEXT DEFAULT '',
                address TEXT DEFAULT '',
                mrt_line TEXT DEFAULT '',
                mrt_station TEXT DEFAULT '',
                mrt_distance_m INTEGER,
                lat REAL,
                lng REAL,
                property_type TEXT NOT NULL,
                total_price_wan REAL NOT NULL,
                original_price_wan REAL NOT NULL,
                total_area_ping REAL NOT NULL,
                parking_area_ping REAL DEFAULT 0,
                parking_price_wan REAL DEFAULT 0,
                house_area_ping REAL NOT NULL,
                raw_unit_price_wan REAL NOT NULL,
                house_unit_price_wan REAL NOT NULL,
                rooms INTEGER DEFAULT 0,
                living_rooms INTEGER DEFAULT 0,
                bathrooms INTEGER DEFAULT 0,
                floor INTEGER DEFAULT 1,
                total_floors INTEGER DEFAULT 1,
                floor_label TEXT DEFAULT '',
                age_years REAL,
                decoration TEXT DEFAULT '未提供',
                source_role TEXT DEFAULT '仲介',
                has_parking INTEGER DEFAULT 0,
                parking_type TEXT DEFAULT '無',
                has_balcony INTEGER DEFAULT 1,
                risk_flags TEXT DEFAULT '[]',
                tags TEXT DEFAULT '[]',
                description TEXT DEFAULT '',
                image_url TEXT DEFAULT '',
                source_url TEXT DEFAULT '',
                source_name TEXT DEFAULT '系統資料',
                auction_round INTEGER DEFAULT 0,
                handover_status TEXT DEFAULT '',
                is_fractional INTEGER DEFAULT 0,
                court_name TEXT DEFAULT '',
                case_number TEXT DEFAULT '',
                deposit_wan REAL DEFAULT 0,
                auction_date TEXT DEFAULT '',
                market_unit_price_wan REAL DEFAULT 0,
                adjusted_market_unit_price_wan REAL DEFAULT 0,
                floor_adjustment_pct REAL DEFAULT 0,
                decoration_adjustment_wan REAL DEFAULT 0,
                below_market_wan REAL DEFAULT 0,
                below_market_pct REAL DEFAULT 0,
                potential_spread_wan REAL DEFAULT 0,
                investment_score INTEGER DEFAULT 0,
                valuation_confidence TEXT DEFAULT 'low',
                valuation_basis TEXT DEFAULT '',
                valuation_details_json TEXT DEFAULT '{}',
                first_seen_at TEXT DEFAULT '',
                last_seen_at TEXT DEFAULT '',
                price_changed_at TEXT DEFAULT '',
                last_price_change_wan REAL DEFAULT 0,
                price_drop_count INTEGER DEFAULT 0,
                listed_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                is_active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                listing_id INTEGER NOT NULL,
                price_wan REAL NOT NULL,
                unit_price_wan REAL NOT NULL,
                auction_round INTEGER DEFAULT 0,
                event_label TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                FOREIGN KEY(listing_id) REFERENCES listings(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS favorites (
                listing_id INTEGER PRIMARY KEY,
                note TEXT DEFAULT '',
                saved_price_wan REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(listing_id) REFERENCES listings(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS watch_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                tab TEXT NOT NULL,
                filters_json TEXT NOT NULL,
                is_enabled INTEGER DEFAULT 1,
                sound_enabled INTEGER DEFAULT 1,
                browser_notify INTEGER DEFAULT 1,
                last_triggered_at TEXT DEFAULT '',
                trigger_count INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rule_id INTEGER,
                rule_name TEXT NOT NULL,
                listing_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                price_wan REAL NOT NULL,
                prev_price_wan REAL DEFAULT 0,
                below_market_wan REAL DEFAULT 0,
                below_market_pct REAL DEFAULT 0,
                potential_spread_wan REAL DEFAULT 0,
                investment_score INTEGER DEFAULT 0,
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(listing_id) REFERENCES listings(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS rule_notified_listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rule_id INTEGER NOT NULL,
                listing_id INTEGER NOT NULL,
                last_notified_price_wan REAL NOT NULL,
                last_notified_round INTEGER DEFAULT 0,
                notified_at TEXT NOT NULL,
                UNIQUE(rule_id, listing_id),
                FOREIGN KEY(rule_id) REFERENCES watch_rules(id) ON DELETE CASCADE,
                FOREIGN KEY(listing_id) REFERENCES listings(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sync_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_platform TEXT NOT NULL,
                sync_mode TEXT NOT NULL,
                status TEXT NOT NULL,
                fetched_count INTEGER DEFAULT 0,
                created_count INTEGER DEFAULT 0,
                updated_count INTEGER DEFAULT 0,
                price_drop_count INTEGER DEFAULT 0,
                deactivated_count INTEGER DEFAULT 0,
                error_message TEXT DEFAULT '',
                started_at TEXT NOT NULL,
                finished_at TEXT DEFAULT ''
            );
            """
        )

        # Safe forward migrations for existing databases
        _ensure_columns(
            conn,
            "lvr_records",
            [
                ("lvr_serial", "TEXT"),
                ("season_code", "TEXT DEFAULT ''"),
                ("created_at", "TEXT DEFAULT ''"),
            ],
        )
        _ensure_columns(
            conn,
            "listings",
            [
                ("source_platform", "TEXT DEFAULT 'unknown'"),
                ("property_group_id", "INTEGER"),
                ("first_seen_at", "TEXT DEFAULT ''"),
                ("last_seen_at", "TEXT DEFAULT ''"),
                ("price_changed_at", "TEXT DEFAULT ''"),
                ("last_price_change_wan", "REAL DEFAULT 0"),
                ("price_drop_count", "INTEGER DEFAULT 0"),
            ],
        )

        conn.executescript(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_lvr_serial_unique ON lvr_records(lvr_serial) WHERE lvr_serial IS NOT NULL;
            CREATE INDEX IF NOT EXISTS idx_lvr_community ON lvr_records(city, district, community_name);
            CREATE INDEX IF NOT EXISTS idx_lvr_district_type ON lvr_records(city, district, property_type, transaction_date DESC);
            CREATE INDEX IF NOT EXISTS idx_lvr_geo ON lvr_records(city, lat, lng);
            CREATE INDEX IF NOT EXISTS idx_listings_market ON listings(market_type, is_active);
            CREATE INDEX IF NOT EXISTS idx_listings_city_dist ON listings(city, district);
            CREATE INDEX IF NOT EXISTS idx_listings_below ON listings(below_market_wan DESC);
            CREATE INDEX IF NOT EXISTS idx_listings_score ON listings(investment_score DESC);
            CREATE INDEX IF NOT EXISTS idx_listings_price_drop ON listings(price_drop_count DESC, price_changed_at DESC);
            CREATE INDEX IF NOT EXISTS idx_listings_platform_seen ON listings(source_platform, last_seen_at);
            CREATE INDEX IF NOT EXISTS idx_price_history_listing ON price_history(listing_id, recorded_at DESC);
            CREATE INDEX IF NOT EXISTS idx_notifications_read ON notifications(is_read, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sync_runs_platform ON sync_runs(source_platform, started_at DESC);
            """
        )
