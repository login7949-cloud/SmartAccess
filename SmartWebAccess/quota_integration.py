# ============================================================
# SMARTACCESS QUOTA INTEGRATION
# STAGE 14.12
# ============================================================

from flask import Blueprint, render_template, jsonify

from quota_manager import (
    quota_bp,
    init_quota_database,
    get_quota_settings
)

from quota_history import quota_history_bp

from quota_runtime import start_quota_runtime


quota_integration_bp = Blueprint(
    "quota_integration",
    __name__
)


# ============================================================
# REGISTER QUOTA MODULES
# ============================================================

def register_quota_modules(app):

    if "quota" not in app.blueprints:
        app.register_blueprint(quota_bp)

    if "quota_history" not in app.blueprints:
        app.register_blueprint(quota_history_bp)

    if "quota_integration" not in app.blueprints:
        app.register_blueprint(quota_integration_bp)

    return True


# ============================================================
# QUOTA HISTORY PAGE
# ============================================================

@quota_integration_bp.route("/quota-history")
def quota_history_page():

    return render_template("quota_history.html")


# ============================================================
# QUOTA SYSTEM STATUS
# ============================================================

@quota_integration_bp.route("/api/quota-system/status")
def quota_system_status():

    try:

        devices = get_quota_settings()

        return jsonify({

            "success": True,
            "module": "Quota Management",
            "status": "ACTIVE",

            "total_devices": len(devices),

            "limited_devices": sum(
                d["is_enabled"] == 1 and d["quota_mb"] > 0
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
            )

        })

    except Exception as error:

        return jsonify({
            "success": False,
            "status": "ERROR",
            "message": str(error)
        }), 500


# ============================================================
# INITIALIZE QUOTA MODULE
# ============================================================

def initialize_quota_module(app):

    init_quota_database()

    register_quota_modules(app)

    print("[OK] Quota database initialized.")
    print("[OK] Quota management API registered.")
    print("[OK] Quota history API registered.")
    print("[OK] Quota history page registered.")

    return True


# ============================================================
# START QUOTA BACKGROUND RUNTIME
# ============================================================

def start_quota_background():

    started = start_quota_runtime()

    if started:
        print("[OK] Quota scheduler started.")
    else:
        print("[OK] Quota scheduler already running.")

    return started