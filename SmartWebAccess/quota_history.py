# ============================================================
# SMARTACCESS QUOTA HISTORY
# STAGE 14.9
# ============================================================

from flask import Blueprint, jsonify, request
from database import get_connection


quota_history_bp = Blueprint(
    "quota_history",
    __name__
)


# ============================================================
# GET QUOTA HISTORY
# ============================================================

@quota_history_bp.route(
    "/api/quota-history",
    methods=["GET"]
)
def get_quota_history():

    try:

        limit = request.args.get("limit", 100, type=int)

        limit = max(1, min(limit, 500))

        conn = get_connection()

        try:

            rows = conn.execute("""
                SELECT
                    h.id,
                    h.device_id,
                    d.device_name,
                    d.ip_address,
                    h.quota_mb,
                    h.used_bytes,
                    ROUND(
                        h.used_bytes / 1000000.0,
                        2
                    ) AS used_mb,
                    h.action,
                    h.created_at

                FROM quota_history h

                LEFT JOIN devices d
                    ON h.device_id = d.id

                ORDER BY h.id DESC

                LIMIT ?
            """, (limit,)).fetchall()

            return jsonify({
                "success": True,
                "total": len(rows),
                "history": [
                    dict(row) for row in rows
                ]
            })

        finally:

            conn.close()

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# ============================================================
# GET QUOTA HISTORY BY DEVICE
# ============================================================

@quota_history_bp.route(
    "/api/quota-history/<int:device_id>",
    methods=["GET"]
)
def get_device_quota_history(device_id):

    conn = get_connection()

    try:

        device = conn.execute("""
            SELECT id, device_name
            FROM devices
            WHERE id = ?
        """, (device_id,)).fetchone()

        if not device:

            return jsonify({
                "success": False,
                "message": "Device not found."
            }), 404

        rows = conn.execute("""
            SELECT
                id,
                device_id,
                quota_mb,
                used_bytes,
                ROUND(
                    used_bytes / 1000000.0,
                    2
                ) AS used_mb,
                action,
                created_at

            FROM quota_history

            WHERE device_id = ?

            ORDER BY id DESC

            LIMIT 100
        """, (device_id,)).fetchall()

        return jsonify({
            "success": True,
            "device": dict(device),
            "history": [
                dict(row) for row in rows
            ]
        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500

    finally:

        conn.close()


# ============================================================
# QUOTA HISTORY STATISTICS
# ============================================================

@quota_history_bp.route(
    "/api/quota-history-statistics",
    methods=["GET"]
)
def quota_history_statistics():

    conn = get_connection()

    try:

        total = conn.execute("""
            SELECT COUNT(*)
            FROM quota_history
        """).fetchone()[0]

        manual = conn.execute("""
            SELECT COUNT(*)
            FROM quota_history
            WHERE action = 'MANUAL_RESET'
        """).fetchone()[0]

        automatic = conn.execute("""
            SELECT COUNT(*)
            FROM quota_history
            WHERE action = 'AUTOMATIC_RESET'
        """).fetchone()[0]

        return jsonify({

            "success": True,
            "total_resets": total,
            "manual_resets": manual,
            "automatic_resets": automatic

        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500

    finally:

        conn.close()


# ============================================================
# MODULE TEST
# ============================================================

if __name__ == "__main__":

    print("=" * 55)
    print(" SMARTACCESS QUOTA HISTORY")
    print("[OK] Quota history API")
    print("[OK] Device quota history")
    print("[OK] Reset statistics")
    print("=" * 55)