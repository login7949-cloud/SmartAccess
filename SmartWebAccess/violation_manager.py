from database import get_connection

TEST_DOMAIN = "urlfiltering.paloaltonetworks.com"

VIOLATION_COOLDOWN = 60
AUTO_REASON = "Automatic security suspension"


# ==========================================
# INITIALIZE MALICIOUS TEST DOMAIN
# ==========================================

def init_violation_manager():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR IGNORE INTO categories
                (name, description)
            VALUES (
                'Malicious',
                'Potentially harmful websites'
            )
        """)

        cursor.execute("""
            INSERT INTO websites (domain, category_id)

            SELECT ?, id
            FROM categories
            WHERE name = 'Malicious'

            ON CONFLICT(domain)
            DO UPDATE SET
                category_id = excluded.category_id

        """, (TEST_DOMAIN,))

        conn.commit()

        print("[SUCCESS] Violation Manager initialized")
        print(f"[TEST DOMAIN] {TEST_DOMAIN}")

    finally:

        conn.close()


# ==========================================
# GET SECURITY SETTINGS
# ==========================================

def get_security_settings(conn):

    rows = conn.execute("""
        SELECT setting_key, setting_value
        FROM security_settings
    """).fetchall()

    return {
        row["setting_key"]: row["setting_value"]
        for row in rows
    }


# ==========================================
# REGISTER SECURITY VIOLATION
# ==========================================

def register_violation(device_id, domain):

    domain = domain.lower().strip().rstrip(".")

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.cursor()

        # CHECK MALICIOUS CATEGORY

        category = cursor.execute("""
            SELECT id
            FROM categories
            WHERE name = 'Malicious'
        """).fetchone()

        if not category:
            return None

        category_id = category["id"]

        websites = cursor.execute("""
            SELECT domain
            FROM websites
            WHERE category_id = ?
        """, (category_id,)).fetchall()

        malicious = any(
            domain == row["domain"].lower()
            or domain.endswith(
                "." + row["domain"].lower()
            )
            for row in websites
        )

        if not malicious:
            return None

        # CHECK DEVICE

        device = cursor.execute("""
            SELECT id
            FROM devices
            WHERE id = ?
        """, (device_id,)).fetchone()

        if not device:
            return None

        cursor.execute("""
            INSERT OR IGNORE INTO device_access
                (device_id, access_status)
            VALUES (?, 'ALLOWED')
        """, (device_id,))

        access = cursor.execute("""
            SELECT *
            FROM device_access
            WHERE device_id = ?
        """, (device_id,)).fetchone()

        if access["access_status"] != "ALLOWED":
            return None

        # PREVENT DUPLICATE VIOLATIONS

        recent = cursor.execute("""
            SELECT id
            FROM violation_history
            WHERE device_id = ?
            AND category_id = ?
            AND created_at >= datetime('now', ?)
            LIMIT 1
        """, (
            device_id,
            category_id,
            f"-{VIOLATION_COOLDOWN} seconds"
        )).fetchone()

        if recent:
            return {
                "duplicate": True,
                "violation_count":
                    access["violation_count"]
            }

        # LOAD SETTINGS

        settings = get_security_settings(conn)

        max_violations = max(
            1,
            int(settings.get("max_violations", 3))
        )

        auto_suspend = (
            settings.get("auto_suspend_enabled", "1")
            == "1"
        )

        violation_count = (
            access["violation_count"] + 1
        )

        action_taken = "WARNING"

        suspension_minutes = None

        # DETERMINE SUSPENSION

        if (
            auto_suspend
            and violation_count % max_violations == 0
        ):

            level = min(
                violation_count // max_violations,
                3
            )

            suspension_settings = {
                1: "first_suspension_minutes",
                2: "second_suspension_minutes",
                3: "third_suspension_minutes"
            }

            defaults = {
                1: 30,
                2: 120,
                3: 0
            }

            suspension_minutes = max(
                0,
                int(settings.get(
                    suspension_settings[level],
                    defaults[level]
                ))
            )

            action_taken = "SUSPENDED"

        # UPDATE VIOLATION COUNTER

        cursor.execute("""
            UPDATE device_access
            SET violation_count = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE device_id = ?
        """, (violation_count, device_id))

        # APPLY SUSPENSION

        if action_taken == "SUSPENDED":

            if suspension_minutes == 0:

                cursor.execute("""
                    UPDATE device_access
                    SET access_status = 'SUSPENDED',
                        suspension_until = NULL,
                        suspension_reason = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE device_id = ?
                """, (AUTO_REASON, device_id))

            else:

                cursor.execute("""
                    UPDATE device_access
                    SET access_status = 'SUSPENDED',
                        suspension_until =
                            datetime('now', ?),
                        suspension_reason = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE device_id = ?
                """, (
                    f"+{suspension_minutes} minutes",
                    AUTO_REASON,
                    device_id
                ))

        # SAVE VIOLATION HISTORY

        cursor.execute("""
            INSERT INTO violation_history (
                device_id,
                domain,
                category_id,
                violation_type,
                action_taken
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            device_id,
            domain,
            category_id,
            "MALICIOUS_WEBSITE",
            action_taken
        ))

        # CREATE SECURITY ALERT

        severity = (
            "CRITICAL"
            if action_taken == "SUSPENDED"
            else "HIGH"
        )

        cursor.execute("""
            INSERT INTO security_alerts (
                device_id,
                domain,
                threat_type,
                severity
            )
            VALUES (?, ?, ?, ?)
        """, (
            device_id,
            domain,
            "MALICIOUS_WEBSITE",
            severity
        ))

        conn.commit()

        print(
            f"[VIOLATION] Device {device_id} | "
            f"{domain} | "
            f"Count: {violation_count} | "
            f"Action: {action_taken}",
            flush=True
        )

        return {
            "duplicate": False,
            "device_id": device_id,
            "domain": domain,
            "violation_count": violation_count,
            "action": action_taken,
            "suspension_minutes": suspension_minutes
        }

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==========================================
# AUTOMATIC SUSPENSION RECOVERY
# ==========================================

def recover_suspended_devices():

    conn = get_connection()

    try:

        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.cursor()

        devices = cursor.execute("""
            SELECT device_id
            FROM device_access
            WHERE access_status = 'SUSPENDED'
            AND suspension_reason = ?
            AND suspension_until IS NOT NULL
            AND suspension_until <= datetime('now')
        """, (AUTO_REASON,)).fetchall()

        recovered = []

        for device in devices:

            device_id = device["device_id"]

            cursor.execute("""
                UPDATE device_access
                SET access_status = 'ALLOWED',
                    suspension_until = NULL,
                    suspension_reason = NULL,
                    updated_at = CURRENT_TIMESTAMP
                WHERE device_id = ?
            """, (device_id,))

            recovered.append(device_id)

        conn.commit()

        for device_id in recovered:

            print(
                f"[RECOVERY] Device {device_id} "
                f"access restored",
                flush=True
            )

        return recovered

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ==========================================
# MAIN
# ==========================================

if __name__ == "__main__":

    init_violation_manager()