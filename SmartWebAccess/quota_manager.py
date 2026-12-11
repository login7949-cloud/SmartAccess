# ============================================================
# SMARTACCESS QUOTA MANAGEMENT
# STAGE 14 - QUOTA MANAGER
# ============================================================

import math
from flask import Blueprint, render_template, jsonify, request
from database import get_connection


quota_bp = Blueprint("quota", __name__)

BYTES_PER_MB = 1_000_000


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def init_quota_database():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quota_settings (
                device_id INTEGER PRIMARY KEY,
                warning_threshold INTEGER NOT NULL DEFAULT 80,
                reset_period TEXT NOT NULL DEFAULT 'MONTHLY',
                is_enabled INTEGER NOT NULL DEFAULT 1,
                last_reset DATETIME DEFAULT CURRENT_TIMESTAMP,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(device_id)
                    REFERENCES devices(id)
                    ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quota_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id INTEGER NOT NULL,
                quota_mb INTEGER NOT NULL,
                used_bytes INTEGER NOT NULL DEFAULT 0,
                action TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(device_id)
                    REFERENCES devices(id)
                    ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS quota_system_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
        """)

        settings = [
            ("default_quota_mb", "0"),
            ("warning_threshold", "80"),
            ("default_reset_period", "MONTHLY"),
            ("quota_enforcement_enabled", "1")
        ]

        cursor.executemany("""
            INSERT OR IGNORE INTO quota_system_settings
            (setting_key, setting_value)
            VALUES (?, ?)
        """, settings)

        cursor.execute("""
            INSERT OR IGNORE INTO bandwidth_settings (
                device_id,
                download_limit,
                upload_limit,
                quota_mb,
                used_bytes
            )
            SELECT id, 0, 0, 0, 0
            FROM devices
        """)

        cursor.execute("""
            INSERT OR IGNORE INTO quota_settings (device_id)
            SELECT id FROM devices
        """)

        conn.commit()

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ============================================================
# VALIDATE QUOTA
# ============================================================

def validate_quota(value):

    if isinstance(value, bool):
        raise ValueError("Invalid quota value.")

    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("Quota must be numeric.")

    if not math.isfinite(number):
        raise ValueError("Invalid quota value.")

    if number < 0 or number > 10_000_000:
        raise ValueError("Quota must be between 0 and 10000000 MB.")

    if not number.is_integer():
        raise ValueError("Quota must be a whole number.")

    return int(number)


# ============================================================
# GET DEVICE QUOTA
# ============================================================

def get_device_quota(device_id):

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT
                d.id AS device_id,
                d.device_name,
                d.ip_address,
                d.mac_address,
                d.status,

                COALESCE(b.quota_mb, 0) AS quota_mb,
                COALESCE(b.used_bytes, 0) AS used_bytes,

                COALESCE(q.warning_threshold, 80)
                    AS warning_threshold,

                COALESCE(q.reset_period, 'MONTHLY')
                    AS reset_period,

                COALESCE(q.is_enabled, 1)
                    AS is_enabled,

                q.last_reset,

                COALESCE(a.access_status, 'ALLOWED')
                    AS access_status

            FROM devices d

            LEFT JOIN bandwidth_settings b
                ON d.id = b.device_id

            LEFT JOIN quota_settings q
                ON d.id = q.device_id

            LEFT JOIN device_access a
                ON d.id = a.device_id

            WHERE d.id = ?

        """, (device_id,)).fetchone()

        if not row:
            return None

        device = dict(row)

        quota = device["quota_mb"]
        used = device["used_bytes"]

        device["used_mb"] = round(
            used / BYTES_PER_MB, 2
        )

        if not device["is_enabled"] or quota <= 0:

            device["quota_status"] = "UNLIMITED"
            device["remaining_mb"] = None
            device["usage_percent"] = None

        else:

            percentage = used / (quota * BYTES_PER_MB) * 100

            device["remaining_mb"] = round(
                max(0, quota - device["used_mb"]), 2
            )

            device["usage_percent"] = round(
                percentage, 2
            )

            if percentage >= 100:
                device["quota_status"] = "EXCEEDED"

            elif percentage >= device["warning_threshold"]:
                device["quota_status"] = "WARNING"

            else:
                device["quota_status"] = "AVAILABLE"

        return device

    finally:
        conn.close()


# ============================================================
# GET ALL QUOTA SETTINGS
# ============================================================

def get_quota_settings():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT id FROM devices ORDER BY id
        """).fetchall()

        return [
            get_device_quota(row["id"])
            for row in rows
        ]

    finally:
        conn.close()


# ============================================================
# QUOTA PAGE
# ============================================================

@quota_bp.route("/quota")
def quota_page():

    return render_template("quota.html")


# ============================================================
# QUOTA API
# ============================================================

@quota_bp.route("/api/quota")
def quota_api():

    try:

        return jsonify({
            "success": True,
            "devices": get_quota_settings()
        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# ============================================================
# UPDATE DEVICE QUOTA
# ============================================================

@quota_bp.route(
    "/api/quota/<int:device_id>",
    methods=["PUT"]
)
def update_quota(device_id):

    data = request.get_json(silent=True) or {}

    try:

        quota_mb = validate_quota(
            data.get("quota_mb")
        )

        threshold = int(
            data.get("warning_threshold", 80)
        )

        if not 1 <= threshold <= 99:
            raise ValueError("Warning threshold must be 1-99.")

    except (ValueError, TypeError) as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    reset_period = data.get(
        "reset_period", "MONTHLY"
    )

    if reset_period not in [
        "DAILY", "WEEKLY", "MONTHLY", "NEVER"
    ]:

        return jsonify({
            "success": False,
            "message": "Invalid reset period."
        }), 400

    enabled = data.get("is_enabled", 1)

    if type(enabled) is not int or enabled not in [0, 1]:

        return jsonify({
            "success": False,
            "message": "Invalid enabled value."
        }), 400

    conn = get_connection()

    try:

        device = conn.execute("""
            SELECT id FROM devices WHERE id = ?
        """, (device_id,)).fetchone()

        if not device:

            return jsonify({
                "success": False,
                "message": "Device not found."
            }), 404

        conn.execute("""
            INSERT OR IGNORE INTO bandwidth_settings (
                device_id, download_limit,
                upload_limit, quota_mb, used_bytes
            )
            VALUES (?, 0, 0, 0, 0)
        """, (device_id,))

        conn.execute("""
            UPDATE bandwidth_settings
            SET quota_mb = ?
            WHERE device_id = ?
        """, (quota_mb, device_id))

        conn.execute("""
            INSERT INTO quota_settings (
                device_id,
                warning_threshold,
                reset_period,
                is_enabled
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT(device_id)
            DO UPDATE SET
                warning_threshold = excluded.warning_threshold,
                reset_period = excluded.reset_period,
                is_enabled = excluded.is_enabled,
                updated_at = CURRENT_TIMESTAMP
        """, (
            device_id,
            threshold,
            reset_period,
            enabled
        ))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Quota configuration saved."
        })

    except Exception as error:

        conn.rollback()

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500

    finally:
        conn.close()


# ============================================================
# RESET DEVICE QUOTA
# ============================================================

@quota_bp.route(
    "/api/quota/<int:device_id>/reset",
    methods=["POST"]
)
def reset_device_usage(device_id):

    conn = get_connection()

    try:

        device = conn.execute("""
            SELECT id FROM devices WHERE id = ?
        """, (device_id,)).fetchone()

        if not device:

            return jsonify({
                "success": False,
                "message": "Device not found."
            }), 404

        usage = conn.execute("""
            SELECT quota_mb, used_bytes
            FROM bandwidth_settings
            WHERE device_id = ?
        """, (device_id,)).fetchone()

        if not usage:

            return jsonify({
                "success": False,
                "message": "Quota record not found."
            }), 404

        conn.execute("""
            INSERT INTO quota_history (
                device_id,
                quota_mb,
                used_bytes,
                action
            )
            VALUES (?, ?, ?, 'MANUAL_RESET')
        """, (
            device_id,
            usage["quota_mb"],
            usage["used_bytes"]
        ))

        conn.execute("""
            UPDATE bandwidth_settings
            SET used_bytes = 0
            WHERE device_id = ?
        """, (device_id,))

        conn.execute("""
            UPDATE quota_settings
            SET last_reset = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE device_id = ?
        """, (device_id,))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Quota usage reset successfully."
        })

    except Exception as error:

        conn.rollback()

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500

    finally:
        conn.close()


# ============================================================
# QUOTA STATISTICS
# ============================================================

@quota_bp.route("/api/quota-statistics")
def quota_statistics():

    try:

        devices = get_quota_settings()

        return jsonify({

            "success": True,

            "total_devices": len(devices),

            "limited_devices": sum(
                d["is_enabled"] and d["quota_mb"] > 0
                for d in devices
            ),

            "unlimited_devices": sum(
                d["quota_status"] == "UNLIMITED"
                for d in devices
            ),

            "warning_devices": sum(
                d["quota_status"] == "WARNING"
                for d in devices
            ),

            "exceeded_devices": sum(
                d["quota_status"] == "EXCEEDED"
                for d in devices
            ),

            "total_used_bytes": sum(
                d["used_bytes"] for d in devices
            ),

            "total_used_mb": round(
                sum(d["used_bytes"] for d in devices)
                / BYTES_PER_MB, 2
            )

        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# ============================================================
# CHECK QUOTA ENFORCEMENT
# ============================================================

def is_quota_exceeded(device_id, pending_bytes=0):

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT
                b.quota_mb,
                b.used_bytes,
                COALESCE(q.is_enabled, 1) AS is_enabled

            FROM bandwidth_settings b

            LEFT JOIN quota_settings q
                ON b.device_id = q.device_id

            WHERE b.device_id = ?
        """, (device_id,)).fetchone()

        if not row:
            return False

        if not row["is_enabled"] or row["quota_mb"] <= 0:
            return False

        total = (
            row["used_bytes"] + max(0, int(pending_bytes))
        )

        return total >= row["quota_mb"] * BYTES_PER_MB

    finally:
        conn.close()


# ============================================================
# MODULE TEST
# ============================================================

if __name__ == "__main__":

    init_quota_database()

    print("=" * 60)
    print(" SMARTACCESS QUOTA MANAGER")
    print("[SUCCESS] Quota database initialized")
    print("[SUCCESS] Quota API ready")
    print("[SUCCESS] Quota enforcement checker ready")
    print("=" * 60)