# ============================================================
# SMART WEB ACCESS MANAGEMENT AND PROTECTION SYSTEM
# APPLICATION
# ============================================================

from flask import Flask, render_template, jsonify, request

from device_manager import sync_devices, get_devices
from device_scanner import HOTSPOT_IP

from database import (
    init_database,
    init_stage8_database,
    get_connection
)

from firewall_manager import (
    sync_firewall_rules,
    block_device,
    unblock_device,
    get_firewall_status
)

from activity_manager import activity_bp

from bandwidth_manager import bandwidth_bp

from quota_manager import (
    quota_bp,
    init_quota_database
)

from quota_history import quota_history_bp

from quota_runtime import start_quota_runtime

import psutil
import threading
import time
import subprocess
import json

from datetime import datetime


# ============================================================
# FLASK CONFIGURATION
# ============================================================

app = Flask(
    __name__,
    static_folder="statict",
    static_url_path="/static"
)


# ============================================================
# BLUEPRINT REGISTRATION
# ============================================================

app.register_blueprint(bandwidth_bp)

app.register_blueprint(activity_bp)

app.register_blueprint(quota_bp)

app.register_blueprint(quota_history_bp)


# ============================================================
# GLOBAL VARIABLES
# ============================================================

scan_error = None
last_scan = None


# ============================================================
# HOTSPOT STATUS
# ============================================================

def get_hotspot_status():

    for addresses in psutil.net_if_addrs().values():

        for address in addresses:

            if address.address == HOTSPOT_IP:
                return True

    return False


# ============================================================
# BACKGROUND SCANNER
# ============================================================

def background_scanner():

    global scan_error, last_scan

    while True:

        try:

            sync_devices()

            scan_error = None

            last_scan = datetime.now().strftime("%H:%M:%S")

        except Exception as error:

            scan_error = str(error)

            print("[SCANNER ERROR]", error)

        time.sleep(5)


# ============================================================
# DATABASE STATISTICS
# ============================================================

def get_statistics():

    conn = get_connection()

    try:

        blocked = conn.execute("""
            SELECT COUNT(*)
            FROM activity_logs
            WHERE action = 'BLOCK'
        """).fetchone()[0]

        alerts = conn.execute("""
            SELECT COUNT(*)
            FROM security_alerts
        """).fetchone()[0]

        categories = conn.execute("""
            SELECT COUNT(*)
            FROM categories
        """).fetchone()[0]

        return {
            "blocked_requests": blocked,
            "security_alerts": alerts,
            "categories": categories
        }

    finally:

        conn.close()


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/")
def dashboard():

    return render_template("dashboard.html")


@app.route("/api/dashboard")
def dashboard_api():

    devices = [
        dict(device)
        for device in get_devices()
    ]

    hotspot_active = get_hotspot_status()

    online_devices = sum(
        device["status"] == "ONLINE"
        for device in devices
    ) if hotspot_active and not scan_error else 0

    statistics = get_statistics()

    return jsonify({

        "hotspot_active": hotspot_active,
        "hotspot_ip": HOTSPOT_IP,

        "total_devices": len(devices),
        "online_devices": online_devices,

        "other_devices": len(devices) - online_devices,

        "blocked_requests": statistics["blocked_requests"],
        "security_alerts": statistics["security_alerts"],
        "categories": statistics["categories"],

        "devices": devices,

        "scan_error": scan_error,
        "last_scan": last_scan

    })


# ============================================================
# DEVICE ROLES
# ============================================================

@app.route("/api/roles")
def get_roles():

    conn = get_connection()

    try:

        roles = conn.execute("""
            SELECT id, name
            FROM roles
            ORDER BY id
        """).fetchall()

        return jsonify([
            dict(role) for role in roles
        ])

    finally:

        conn.close()


# ============================================================
# DEVICE DETAILS
# ============================================================

@app.route("/api/devices/<int:device_id>")
def device_details(device_id):

    conn = get_connection()

    try:

        device = conn.execute("""
            SELECT
                devices.*,
                COALESCE(roles.name, 'Unassigned') AS role

            FROM devices

            LEFT JOIN roles
                ON devices.role_id = roles.id

            WHERE devices.id = ?

        """, (device_id,)).fetchone()

        if device is None:

            return jsonify({
                "success": False,
                "message": "Device not found"
            }), 404

        return jsonify(dict(device))

    finally:

        conn.close()


# ============================================================
# UPDATE DEVICE
# ============================================================

@app.route(
    "/api/devices/<int:device_id>",
    methods=["PUT"]
)
def update_device(device_id):

    data = request.get_json(silent=True) or {}

    device_name = data.get("device_name")
    role_id = data.get("role_id")

    if not isinstance(device_name, str) or not device_name.strip():

        return jsonify({
            "success": False,
            "message": "Device name cannot be empty"
        }), 400

    device_name = device_name.strip()

    if len(device_name) > 50:

        return jsonify({
            "success": False,
            "message": "Device name is too long"
        }), 400

    if role_id is not None and type(role_id) is not int:

        return jsonify({
            "success": False,
            "message": "Invalid role ID"
        }), 400

    conn = get_connection()

    try:

        device = conn.execute("""
            SELECT id
            FROM devices
            WHERE id = ?
        """, (device_id,)).fetchone()

        if device is None:

            return jsonify({
                "success": False,
                "message": "Device not found"
            }), 404

        if role_id is not None:

            role = conn.execute("""
                SELECT id
                FROM roles
                WHERE id = ?
            """, (role_id,)).fetchone()

            if role is None:

                return jsonify({
                    "success": False,
                    "message": "Role not found"
                }), 400

        conn.execute("""
            UPDATE devices
            SET
                device_name = ?,
                role_id = ?
            WHERE id = ?
        """, (device_name, role_id, device_id))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Device updated successfully"
        })

    finally:

        conn.close()


# ============================================================
# DEVICE PERMISSIONS
# ============================================================

@app.route("/device-permissions")
def device_permissions_page():

    return render_template("device_permissions.html")


@app.route("/api/device-access")
def device_access_api():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                d.id,
                d.device_name,
                d.ip_address,
                d.mac_address,
                d.status,
                r.name AS role_name,

                COALESCE(
                    a.access_status,
                    'ALLOWED'
                ) AS access_status,

                COALESCE(
                    a.violation_count,
                    0
                ) AS violation_count,

                a.suspension_until

            FROM devices d

            LEFT JOIN roles r
                ON d.role_id = r.id

            LEFT JOIN device_access a
                ON d.id = a.device_id

            ORDER BY d.id

        """).fetchall()

        return jsonify([
            dict(row) for row in rows
        ])

    finally:

        conn.close()


@app.route(
    "/api/device-access/<int:device_id>",
    methods=["PUT"]
)
def update_device_access(device_id):

    data = request.get_json(silent=True) or {}

    status = data.get("access_status")

    allowed_status = [
        "ALLOWED",
        "DENIED",
        "PENDING",
        "SUSPENDED"
    ]

    if status not in allowed_status:

        return jsonify({
            "success": False,
            "message": "Invalid access status."
        }), 400

    conn = get_connection()

    try:

        device = conn.execute("""
            SELECT ip_address
            FROM devices
            WHERE id = ?
        """, (device_id,)).fetchone()

        if device is None:

            return jsonify({
                "success": False,
                "message": "Device not found."
            }), 404

        conn.execute("""
            INSERT INTO device_access (
                device_id,
                access_status,
                suspension_until
            )
            VALUES (?, ?, NULL)

            ON CONFLICT(device_id)

            DO UPDATE SET
                access_status = excluded.access_status,
                suspension_until = NULL,
                suspension_reason = NULL,
                updated_at = CURRENT_TIMESTAMP

        """, (device_id, status))

        conn.commit()

        try:

            if status in ["DENIED", "SUSPENDED", "PENDING"]:

                ip_address = device["ip_address"]

                if not ip_address:
                    raise RuntimeError(
                        "Device IP address not found."
                    )

                block_device(device_id, ip_address)

            elif status == "ALLOWED":

                unblock_device(device_id)

        except Exception as error:

            print("[FIREWALL ERROR]", error)

            return jsonify({
                "success": True,
                "message": (
                    "Permission saved, but firewall synchronization failed: "
                    + str(error)
                ),
                "firewall_applied": False
            }), 202

        return jsonify({
            "success": True,
            "message": "Device permission updated successfully.",
            "firewall_applied": True
        })

    finally:

        conn.close()


# ============================================================
# FIREWALL
# ============================================================

@app.route("/api/firewall/status")
def firewall_status_api():

    try:

        status = get_firewall_status()

        return jsonify({
            "success": True,
            **status
        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


@app.route("/api/firewall/synchronize", methods=["POST"])
def firewall_synchronize_api():

    try:

        sync_firewall_rules()

        return jsonify({
            "success": True,
            "message": "Firewall synchronized successfully."
        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


@app.route("/api/firewall/rules")
def firewall_rules_api():

    try:

        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "Get-NetFirewallRule -DisplayName 'SmartAccess-Device-*' | Select-Object DisplayName,Direction,Action,Enabled | ConvertTo-Json"
            ],
            capture_output=True,
            text=True,
            timeout=20
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr)

        output = result.stdout.strip()

        rules = json.loads(output) if output else []

        if isinstance(rules, dict):
            rules = [rules]

        return jsonify({
            "success": True,
            "rules": rules
        })

    except Exception as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# ============================================================
# ACCESS CONTROL
# ============================================================

@app.route("/access-control")
def access_control_page():

    return render_template("access_control.html")


@app.route("/api/access-data")
def access_data():

    conn = get_connection()

    try:

        roles = conn.execute("""
            SELECT id, name
            FROM roles
            ORDER BY id
        """).fetchall()

        categories = conn.execute("""
            SELECT id, name, description
            FROM categories
            ORDER BY id
        """).fetchall()

        policies = conn.execute("""
            SELECT
                access_policies.id,
                access_policies.role_id,
                access_policies.category_id,
                access_policies.action,
                roles.name AS role_name,
                categories.name AS category_name

            FROM access_policies

            JOIN roles
                ON access_policies.role_id = roles.id

            JOIN categories
                ON access_policies.category_id = categories.id

            ORDER BY roles.id, categories.id

        """).fetchall()

        return jsonify({

            "roles": [dict(row) for row in roles],
            "categories": [dict(row) for row in categories],
            "policies": [dict(row) for row in policies]

        })

    finally:

        conn.close()


# ============================================================
# WEBSITE CATEGORIES
# ============================================================

@app.route("/api/categories", methods=["POST"])
def add_category():

    data = request.get_json(silent=True) or {}

    name = data.get("name")
    description = data.get("description", "")

    if not isinstance(name, str) or not name.strip():

        return jsonify({
            "success": False,
            "message": "Category name is required."
        }), 400

    if not isinstance(description, str):

        return jsonify({
            "success": False,
            "message": "Invalid description."
        }), 400

    name = name.strip()
    description = description.strip()

    if len(name) > 50 or len(description) > 200:

        return jsonify({
            "success": False,
            "message": "Input exceeds the allowed length."
        }), 400

    conn = get_connection()

    try:

        conn.execute("""
            INSERT INTO categories (name, description)
            VALUES (?, ?)
        """, (name, description))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Category added successfully."
        })

    except Exception as error:

        if "UNIQUE constraint failed" in str(error):

            return jsonify({
                "success": False,
                "message": "Category already exists."
            }), 409

        raise

    finally:

        conn.close()


@app.route(
    "/api/categories/<int:category_id>",
    methods=["PUT"]
)
def update_category(category_id):

    data = request.get_json(silent=True) or {}

    name = data.get("name")
    description = data.get("description", "")

    if not isinstance(name, str) or not name.strip():

        return jsonify({
            "success": False,
            "message": "Category name is required."
        }), 400

    if not isinstance(description, str):

        return jsonify({
            "success": False,
            "message": "Invalid description."
        }), 400

    name = name.strip()
    description = description.strip()

    if len(name) > 50 or len(description) > 200:

        return jsonify({
            "success": False,
            "message": "Input exceeds the allowed length."
        }), 400

    conn = get_connection()

    try:

        cursor = conn.execute("""
            UPDATE categories
            SET name = ?, description = ?
            WHERE id = ?
        """, (name, description, category_id))

        if cursor.rowcount == 0:

            return jsonify({
                "success": False,
                "message": "Category not found."
            }), 404

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Category updated successfully."
        })

    except Exception as error:

        if "UNIQUE constraint failed" in str(error):

            return jsonify({
                "success": False,
                "message": "Category name already exists."
            }), 409

        raise

    finally:

        conn.close()


# ============================================================
# SAVE ACCESS POLICY
# ============================================================

@app.route("/api/access-policies", methods=["POST"])
def save_access_policy():

    data = request.get_json(silent=True) or {}

    role_id = data.get("role_id")
    category_id = data.get("category_id")
    action = data.get("action")

    if type(role_id) is not int or type(category_id) is not int:

        return jsonify({
            "success": False,
            "message": "Invalid role or category."
        }), 400

    if action not in ["ALLOW", "BLOCK", "WARNING"]:

        return jsonify({
            "success": False,
            "message": "Invalid access action."
        }), 400

    conn = get_connection()

    try:

        role = conn.execute("""
            SELECT id FROM roles WHERE id = ?
        """, (role_id,)).fetchone()

        category = conn.execute("""
            SELECT id, name FROM categories WHERE id = ?
        """, (category_id,)).fetchone()

        if role is None or category is None:

            return jsonify({
                "success": False,
                "message": "Role or category not found."
            }), 404

        if (
            category["name"].strip().lower() == "malicious"
            and action != "BLOCK"
        ):

            return jsonify({
                "success": False,
                "message": "Malicious category must remain blocked."
            }), 400

        conn.execute("""
            INSERT INTO access_policies (
                role_id,
                category_id,
                action
            )
            VALUES (?, ?, ?)

            ON CONFLICT(role_id, category_id)
            DO UPDATE SET action = excluded.action

        """, (role_id, category_id, action))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Access policy saved successfully."
        })

    finally:

        conn.close()


# ============================================================
# SECURITY SETTINGS
# ============================================================

@app.route("/api/security-settings")
def security_settings_api():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT setting_key, setting_value
            FROM security_settings
        """).fetchall()

        return jsonify({
            row["setting_key"]: row["setting_value"]
            for row in rows
        })

    finally:

        conn.close()


@app.route("/api/security-settings", methods=["PUT"])
def update_security_settings():

    data = request.get_json(silent=True) or {}

    allowed_keys = {
        "max_violations",
        "first_suspension_minutes",
        "second_suspension_minutes",
        "third_suspension_minutes",
        "auto_suspend_enabled",
        "new_device_approval"
    }

    conn = get_connection()

    try:

        for key, value in data.items():

            if key not in allowed_keys:
                continue

            if key in {
                "auto_suspend_enabled",
                "new_device_approval"
            }:

                if str(value) not in ["0", "1"]:

                    return jsonify({
                        "success": False,
                        "message": "Invalid toggle value."
                    }), 400

            else:

                try:

                    number = int(value)

                    if number < 0:
                        raise ValueError()

                    if key == "max_violations" and number < 1:
                        raise ValueError()

                except (ValueError, TypeError):

                    return jsonify({
                        "success": False,
                        "message": "Invalid numeric setting."
                    }), 400

            cursor = conn.execute("""
                UPDATE security_settings
                SET setting_value = ?
                WHERE setting_key = ?
            """, (str(value), key))

            if cursor.rowcount == 0:

                return jsonify({
                    "success": False,
                    "message": f"Setting {key} not found."
                }), 404

        conn.commit()

        return jsonify({
            "success": True,
            "message": "Security settings saved successfully."
        })

    finally:

        conn.close()


# ============================================================
# VIOLATION HISTORY
# ============================================================

@app.route("/api/violations")
def violations_api():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                v.id,
                d.device_name,
                d.ip_address,
                v.domain,
                c.name AS category,
                v.violation_type,
                v.action_taken,
                v.created_at

            FROM violation_history v

            JOIN devices d
                ON v.device_id = d.id

            LEFT JOIN categories c
                ON v.category_id = c.id

            ORDER BY v.id DESC

            LIMIT 100

        """).fetchall()

        return jsonify([
            dict(row) for row in rows
        ])

    finally:

        conn.close()


# ============================================================
# QUOTA HISTORY PAGE
# ============================================================

@app.route("/quota-history")
def quota_history_page():

    return render_template("quota_history.html")


# ============================================================
# APPLICATION INITIALIZATION
# ============================================================

if __name__ == "__main__":

    print("=" * 60)

    print(" SMART WEB ACCESS MANAGEMENT AND PROTECTION SYSTEM")

    print(" APPLICATION STARTING")

    print("=" * 60)

    # DATABASE INITIALIZATION

    init_database()

    init_stage8_database()

    init_quota_database()

    print("[OK] Main database initialized.")

    print("[OK] Stage 8 database initialized.")

    print("[OK] Quota database initialized.")

    # START QUOTA RUNTIME

    try:

        start_quota_runtime()

        print("[OK] Quota background scheduler started.")

    except Exception as error:

        print("[QUOTA RUNTIME ERROR]", error)

    # SHOW REGISTERED FIREWALL ENDPOINTS

    print("\nREGISTERED FIREWALL ENDPOINTS:")

    for route in app.url_map.iter_rules():

        if "firewall" in route.rule:

            print("[OK]", route.rule)

    # SHOW QUOTA ENDPOINTS

    print("\nREGISTERED QUOTA ENDPOINTS:")

    for route in app.url_map.iter_rules():

        if "quota" in route.rule:

            print("[OK]", route.rule)

    # START BACKGROUND SCANNER

    scanner = threading.Thread(
        target=background_scanner,
        daemon=True,
        name="DeviceScanner"
    )

    scanner.start()

    # START FLASK

    print("\nSERVER STARTING...\n")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )