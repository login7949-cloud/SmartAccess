import time
import os

from database import get_connection
from device_scanner import scan_devices

REFRESH_INTERVAL = 5
ACTIVITY_TIMEOUT = 60


# ==========================================
# GET REGISTERED DEVICES
# ==========================================

def get_devices():

    conn = get_connection()

    try:

        devices = conn.execute("""
            SELECT
                devices.id,
                devices.device_name,
                devices.ip_address,
                devices.mac_address,
                devices.role_id,
                devices.status,
                devices.first_seen,
                devices.last_seen,

                COALESCE(
                    roles.name,
                    'Unassigned'
                ) AS role

            FROM devices

            LEFT JOIN roles
                ON devices.role_id = roles.id

            ORDER BY devices.id

        """).fetchall()

        return devices

    finally:

        conn.close()


# ==========================================
# SYNCHRONIZE DEVICES
# ==========================================

def sync_devices():

    devices = scan_devices()

    conn = get_connection()

    try:

        cursor = conn.cursor()

        student = cursor.execute("""
            SELECT id
            FROM roles
            WHERE name = 'Student'
        """).fetchone()

        if student is None:

            raise RuntimeError(
                "Student role not found"
            )

        student_id = student["id"]

        # Reset device status before synchronization

        cursor.execute("""
            UPDATE devices
            SET status = 'UNKNOWN'
        """)

        for device in devices:

            # Register or update detected device

            cursor.execute("""
                INSERT INTO devices (

                    ip_address,
                    mac_address,
                    status,
                    last_seen,
                    role_id

                )

                VALUES (

                    ?, ?, ?,

                    CASE
                        WHEN ? = 'ONLINE'
                        THEN CURRENT_TIMESTAMP
                        ELSE NULL
                    END,

                    ?

                )

                ON CONFLICT(mac_address)

                DO UPDATE SET

                    ip_address = excluded.ip_address,

                    status = excluded.status,

                    last_seen = CASE
                        WHEN excluded.status = 'ONLINE'
                        THEN CURRENT_TIMESTAMP
                        ELSE devices.last_seen
                    END,

                    role_id = COALESCE(
                        devices.role_id,
                        excluded.role_id
                    )

            """, (

                device["ip"],
                device["mac"],
                device["status"],
                device["status"],
                student_id

            ))

            # Create bandwidth settings if missing

            cursor.execute("""
                INSERT OR IGNORE INTO bandwidth_settings (
                    device_id
                )

                SELECT id
                FROM devices
                WHERE mac_address = ?

            """, (device["mac"],))

            # Create default device access if missing

            cursor.execute("""
                INSERT OR IGNORE INTO device_access (
                    device_id,
                    access_status
                )

                SELECT id, 'ALLOWED'
                FROM devices
                WHERE mac_address = ?

            """, (device["mac"],))

        # ==========================================
        # DETECT ACTIVE DEVICES FROM DNS ACTIVITY
        # ==========================================

        cursor.execute("""
            UPDATE devices

            SET
                status = 'ONLINE',

                last_seen = (
                    SELECT MAX(activity_logs.timestamp)
                    FROM activity_logs
                    WHERE activity_logs.device_id = devices.id
                )

            WHERE status != 'ONLINE'

            AND EXISTS (

                SELECT 1

                FROM activity_logs

                WHERE activity_logs.device_id = devices.id

                AND activity_logs.timestamp >=
                    datetime('now', ?)

            )

        """, (f"-{ACTIVITY_TIMEOUT} seconds",))

        conn.commit()

    finally:

        conn.close()


# ==========================================
# DISPLAY DEVICES
# ==========================================

def display_devices():

    devices = get_devices()

    online = sum(
        device["status"] == "ONLINE"
        for device in devices
    )

    os.system("cls")

    print("=" * 100)

    print(
        " SMART WEB ACCESS MANAGEMENT AND PROTECTION SYSTEM"
    )

    print(" DEVICE DATABASE MANAGER V2")

    print("=" * 100)

    print(
        f"Total Registered Devices : {len(devices)}"
    )

    print(
        f"Online Devices           : {online}"
    )

    print(
        f"Other Status             : {len(devices) - online}"
    )

    print("-" * 100)

    print(
        f"{'ID':<5}"
        f"{'Device Name':<22}"
        f"{'IP Address':<19}"
        f"{'MAC Address':<22}"
        f"{'Role':<16}"
        f"{'Status'}"
    )

    print("-" * 100)

    for device in devices:

        print(
            f"{device['id']:<5}"
            f"{device['device_name']:<22}"
            f"{device['ip_address']:<19}"
            f"{device['mac_address']:<22}"
            f"{device['role']:<16}"
            f"{device['status']}"
        )

    if not devices:

        print("No registered devices.")

    print("-" * 100)

    print("Database synchronization successful.")

    print(
        f"Refreshing every {REFRESH_INTERVAL} seconds..."
    )

    print("Press CTRL + C to stop.")


# ==========================================
# STANDALONE DEVICE MANAGER
# ==========================================

if __name__ == "__main__":

    try:

        while True:

            sync_devices()

            display_devices()

            time.sleep(REFRESH_INTERVAL)

    except KeyboardInterrupt:

        print("\nDevice manager stopped.")

    except Exception as error:

        print(f"\nError: {error}")