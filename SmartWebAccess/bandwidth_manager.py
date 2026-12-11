from flask import Blueprint, render_template, jsonify, request

from database import get_connection

import math


bandwidth_bp = Blueprint(
    "bandwidth",
    __name__
)


# ==========================================
# BANDWIDTH PAGE
# ==========================================

@bandwidth_bp.route("/bandwidth")
def bandwidth_page():

    return render_template("bandwidth.html")


# ==========================================
# INITIALIZE BANDWIDTH SETTINGS
# ==========================================

def init_bandwidth_manager():

    conn = get_connection()

    try:

        conn.execute("""

            INSERT OR IGNORE INTO bandwidth_settings (

                device_id,
                download_limit,
                upload_limit,
                quota_mb,
                used_bytes

            )

            SELECT

                id,
                0,
                0,
                0,
                0

            FROM devices

        """)

        conn.commit()

        print("[OK] Bandwidth Manager initialized.")

    finally:

        conn.close()


# ==========================================
# GET ALL BANDWIDTH SETTINGS
# ==========================================

def get_bandwidth_settings():

    conn = get_connection()

    try:

        rows = conn.execute("""

            SELECT

                d.id AS device_id,

                d.device_name,

                d.ip_address,

                d.mac_address,

                d.status,

                COALESCE(
                    r.name,
                    'Unassigned'
                ) AS role,

                COALESCE(
                    b.download_limit,
                    0
                ) AS download_limit,

                COALESCE(
                    b.upload_limit,
                    0
                ) AS upload_limit,

                COALESCE(
                    b.quota_mb,
                    0
                ) AS quota_mb,

                COALESCE(
                    b.used_bytes,
                    0
                ) AS used_bytes,

                COALESCE(
                    a.access_status,
                    'ALLOWED'
                ) AS access_status

            FROM devices d

            LEFT JOIN bandwidth_settings b

                ON d.id = b.device_id

            LEFT JOIN roles r

                ON d.role_id = r.id

            LEFT JOIN device_access a

                ON d.id = a.device_id

            ORDER BY d.id

        """).fetchall()

        devices = []

        for row in rows:

            device = dict(row)

            device["used_mb"] = round(

                device["used_bytes"] / 1000000,

                2

            )

            if (

                device["download_limit"] > 0

                or

                device["upload_limit"] > 0

            ):

                device["bandwidth_status"] = "LIMITED"

            else:

                device["bandwidth_status"] = "UNLIMITED"

            devices.append(device)

        return devices

    finally:

        conn.close()


# ==========================================
# GET BANDWIDTH API
# ==========================================

@bandwidth_bp.route("/api/bandwidth")
def bandwidth_api():

    try:

        return jsonify({

            "success": True,

            "devices": get_bandwidth_settings()

        })

    except Exception as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 500


# ==========================================
# VALIDATE BANDWIDTH LIMIT
# ==========================================

def validate_limit(value):

    if isinstance(value, bool):

        raise ValueError(
            "Bandwidth limit must be numeric."
        )

    try:

        value = float(value)

    except (TypeError, ValueError):

        raise ValueError(
            "Invalid bandwidth limit."
        )

    if not math.isfinite(value):

        raise ValueError(
            "Invalid bandwidth limit."
        )

    if value < 0 or value > 10000:

        raise ValueError(
            "Bandwidth limit must be between "
            "0 and 10000 Mbps."
        )

    return round(value, 2)


# ==========================================
# UPDATE BANDWIDTH SETTINGS
# ==========================================

@bandwidth_bp.route(

    "/api/bandwidth/<int:device_id>",

    methods=["PUT"]

)
def update_bandwidth(device_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({

            "success": False,

            "message": "Invalid request data."

        }), 400

    try:

        download_limit = validate_limit(

            data.get("download_limit")

        )

        upload_limit = validate_limit(

            data.get("upload_limit")

        )

    except ValueError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 400


    conn = get_connection()

    try:

        device = conn.execute("""

            SELECT id

            FROM devices

            WHERE id = ?

        """, (device_id,)).fetchone()

        if not device:

            return jsonify({

                "success": False,

                "message": "Device not found."

            }), 404


        conn.execute("""

            INSERT INTO bandwidth_settings (

                device_id,

                download_limit,

                upload_limit,

                quota_mb,

                used_bytes

            )

            VALUES (?, ?, ?, 0, 0)

            ON CONFLICT(device_id)

            DO UPDATE SET

                download_limit = excluded.download_limit,

                upload_limit = excluded.upload_limit

        """, (

            device_id,

            download_limit,

            upload_limit

        ))

        conn.commit()

        return jsonify({

            "success": True,

            "message":
                "Bandwidth configuration saved.",

            "device_id": device_id,

            "download_limit": download_limit,

            "upload_limit": upload_limit

        })

    except Exception as error:

        conn.rollback()

        return jsonify({

            "success": False,

            "message": str(error)

        }), 500

    finally:

        conn.close()


# ==========================================
# BANDWIDTH STATISTICS
# ==========================================

@bandwidth_bp.route("/api/bandwidth-statistics")
def bandwidth_statistics():

    devices = get_bandwidth_settings()

    total = len(devices)

    limited = sum(

        1

        for device in devices

        if device["bandwidth_status"] == "LIMITED"

    )

    unlimited = total - limited

    total_used_bytes = sum(

        device["used_bytes"]

        for device in devices

    )

    return jsonify({

        "success": True,

        "total_devices": total,

        "limited_devices": limited,

        "unlimited_devices": unlimited,

        "total_used_bytes": total_used_bytes,

        "total_used_mb": round(

            total_used_bytes / 1000000,

            2

        ),

        "total_used_gb": round(

            total_used_bytes / 1000000000,

            3

        )

    })


# ==========================================
# GET DEVICE BANDWIDTH LIMIT
# ==========================================

def get_device_bandwidth(device_id):

    conn = get_connection()

    try:

        row = conn.execute("""

            SELECT

                download_limit,

                upload_limit

            FROM bandwidth_settings

            WHERE device_id = ?

        """, (device_id,)).fetchone()

        if not row:

            return {

                "download_limit": 0,

                "upload_limit": 0

            }

        return {

            "download_limit":

                row["download_limit"] or 0,

            "upload_limit":

                row["upload_limit"] or 0

        }

    finally:

        conn.close()


# ==========================================
# UPDATE TRAFFIC USAGE
# ==========================================

def update_traffic_usage(device_id, total_bytes):

    total_bytes = int(total_bytes)

    if total_bytes <= 0:

        return

    conn = get_connection()

    try:

        conn.execute("""

            INSERT INTO bandwidth_settings (

                device_id,

                download_limit,

                upload_limit,

                quota_mb,

                used_bytes

            )

            VALUES (?, 0, 0, 0, ?)

            ON CONFLICT(device_id)

            DO UPDATE SET

                used_bytes =

                    COALESCE(

                        bandwidth_settings.used_bytes,

                        0

                    )

                    + excluded.used_bytes

        """, (

            device_id,

            total_bytes

        ))

        conn.commit()

    finally:

        conn.close()


# ==========================================
# GET BANDWIDTH CONFIGURATION MAP
# ==========================================

def get_bandwidth_map():

    devices = get_bandwidth_settings()

    result = {}

    for device in devices:

        ip_address = device["ip_address"]

        if not ip_address:

            continue

        result[ip_address] = {

            "device_id":

                device["device_id"],

            "download_limit":

                device["download_limit"],

            "upload_limit":

                device["upload_limit"],

            "access_status":

                device["access_status"]

        }

    return result


# ==========================================
# INITIALIZATION
# ==========================================

if __name__ == "__main__":

    init_bandwidth_manager()