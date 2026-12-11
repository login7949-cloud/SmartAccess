import sqlite3
from pathlib import Path

DB_NAME = Path(__file__).resolve().parent / "smart_access.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_database():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. User Roles
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS roles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    """)

    # 2. Connected Devices
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_name TEXT DEFAULT 'Unknown Device',
            ip_address TEXT,
            mac_address TEXT UNIQUE NOT NULL,
            role_id INTEGER,
            status TEXT DEFAULT 'UNKNOWN',
            first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_seen DATETIME,
            FOREIGN KEY (role_id) REFERENCES roles(id)
        )
    """)

    # 3. Website Categories
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        )
    """)

    # 4. Website List
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS websites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT UNIQUE NOT NULL,
            category_id INTEGER,
            FOREIGN KEY (category_id)
                REFERENCES categories(id)
        )
    """)

    # 5. Role-Based Access Policies
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS access_policies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            action TEXT NOT NULL DEFAULT 'ALLOW'
                CHECK (action IN ('ALLOW', 'BLOCK', 'WARNING')),
            UNIQUE (role_id, category_id),
            FOREIGN KEY (role_id) REFERENCES roles(id),
            FOREIGN KEY (category_id)
                REFERENCES categories(id)
        )
    """)

    # 6. Blacklist and Whitelist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS domain_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT UNIQUE NOT NULL,
            rule_type TEXT NOT NULL
                CHECK (rule_type IN ('BLACKLIST', 'WHITELIST')),
            reason TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 7. Activity Logs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER,
            domain TEXT,
            action TEXT,
            reason TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (device_id) REFERENCES devices(id)
        )
    """)

    # 8. Bandwidth and Quota Settings
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bandwidth_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER UNIQUE NOT NULL,
            download_limit INTEGER DEFAULT 0,
            upload_limit INTEGER DEFAULT 0,
            quota_mb INTEGER DEFAULT 0,
            used_bytes INTEGER DEFAULT 0,
            FOREIGN KEY (device_id) REFERENCES devices(id)
        )
    """)

    # 9. Security Alerts
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS security_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id INTEGER,
            domain TEXT,
            threat_type TEXT,
            severity TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (device_id) REFERENCES devices(id)
        )
    """)

    # Default Roles
    roles = [
        ("Student",),
        ("Lecturer",),
        ("Administrator",)
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO roles (name)
        VALUES (?)
    """, roles)

    # Default Categories
    categories = [
        ("Education", "Academic websites"),
        ("Social Media", "Social networking websites"),
        ("Gaming", "Online gaming websites"),
        ("Entertainment", "Entertainment websites"),
        ("Shopping", "Online shopping websites"),
        ("News", "News websites"),
        ("Malicious", "Potentially harmful websites"),
        ("Other", "Uncategorized websites")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO categories (name, description)
        VALUES (?, ?)
    """, categories)

    # Default Website List
    websites = [
        ("scholar.google.com", "Education"),
        ("wikipedia.org", "Education"),
        ("instagram.com", "Social Media"),
        ("facebook.com", "Social Media"),
        ("tiktok.com", "Social Media"),
        ("steampowered.com", "Gaming"),
        ("roblox.com", "Gaming"),
        ("youtube.com", "Entertainment"),
        ("netflix.com", "Entertainment"),
        ("shopee.co.id", "Shopping")
    ]

    for domain, category in websites:
        cursor.execute("""
            INSERT OR IGNORE INTO websites
                (domain, category_id)
            SELECT ?, id FROM categories
            WHERE name = ?
        """, (domain, category))

    conn.commit()

    print("=" * 60)
    print(" SMART WEB ACCESS MANAGEMENT AND PROTECTION SYSTEM")
    print(" DATABASE INITIALIZATION")
    print("=" * 60)

    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """)

    tables = cursor.fetchall()

    for table in tables:
        print(f"[SUCCESS] {table['name']}")

    print("-" * 60)
    print(f"Total Tables : {len(tables)}")
    print(f"Database     : {DB_NAME.name}")
    print("Database initialization successful!")

    conn.close()


if __name__ == "__main__":
    init_database()

def init_stage8_database():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        # DEVICE ACCESS
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS device_access (
                device_id INTEGER PRIMARY KEY,

                access_status TEXT NOT NULL
                DEFAULT 'ALLOWED'
                CHECK (
                    access_status IN (
                        'ALLOWED',
                        'DENIED',
                        'PENDING',
                        'SUSPENDED'
                    )
                ),

                violation_count INTEGER NOT NULL DEFAULT 0,

                suspension_until TEXT,

                suspension_reason TEXT,

                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY(device_id)
                REFERENCES devices(id)
                ON DELETE CASCADE
            )
        """)

        # SECURITY SETTINGS
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS security_settings (

                setting_key TEXT PRIMARY KEY,

                setting_value TEXT NOT NULL

            )
        """)

        # VIOLATION HISTORY
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS violation_history (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                device_id INTEGER NOT NULL,

                domain TEXT NOT NULL,

                category_id INTEGER,

                violation_type TEXT NOT NULL,

                action_taken TEXT NOT NULL,

                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY(device_id)
                REFERENCES devices(id),

                FOREIGN KEY(category_id)
                REFERENCES categories(id)

            )
        """)

        # DEFAULT SETTINGS

        settings = {

            "max_violations": "3",

            "first_suspension_minutes": "30",

            "second_suspension_minutes": "120",

            "third_suspension_minutes": "0",

            "auto_suspend_enabled": "1",

            "new_device_approval": "0"

        }

        for key, value in settings.items():

            cursor.execute("""
                INSERT OR IGNORE INTO security_settings
                (setting_key, setting_value)

                VALUES (?, ?)
            """, (key, value))

        conn.commit()

        print("[SUCCESS] Stage 8 database initialized")

    finally:

        conn.close()