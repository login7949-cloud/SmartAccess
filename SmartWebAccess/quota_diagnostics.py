# ============================================================
# SMARTACCESS QUOTA SYSTEM DIAGNOSTICS
# STAGE 14.14
# ============================================================

import importlib
import traceback

from database import get_connection


# ============================================================
# REQUIRED MODULES
# ============================================================

REQUIRED_MODULES = [
    "database",
    "bandwidth_manager",
    "traffic_monitor",
    "quota_manager",
    "quota_scheduler",
    "quota_runtime",
    "quota_history",
    "quota_integration",
    "bandwidth_controller"
]


# ============================================================
# REQUIRED DATABASE TABLES
# ============================================================

REQUIRED_TABLES = {

    "devices": [
        "id",
        "device_name",
        "ip_address"
    ],

    "bandwidth_settings": [
        "device_id",
        "download_limit",
        "upload_limit",
        "quota_mb",
        "used_bytes"
    ],

    "quota_settings": [
        "device_id",
        "warning_threshold",
        "reset_period",
        "is_enabled",
        "last_reset"
    ],

    "quota_history": [
        "id",
        "device_id",
        "quota_mb",
        "used_bytes",
        "action",
        "created_at"
    ],

    "device_access": [
        "device_id",
        "access_status"
    ]

}


# ============================================================
# DIAGNOSTIC RESULTS
# ============================================================

results = []


def report(name, success, message=""):

    results.append(success)

    status = "PASS" if success else "FAIL"

    print(
        f"[{status}] {name}",
        f"- {message}" if message else ""
    )


# ============================================================
# CHECK PYTHON MODULES
# ============================================================

def check_modules():

    print("\n[1] PYTHON MODULE CHECK")

    for module_name in REQUIRED_MODULES:

        try:

            importlib.import_module(module_name)

            report(
                module_name,
                True,
                "Module loaded."
            )

        except Exception as error:

            report(
                module_name,
                False,
                str(error)
            )


# ============================================================
# CHECK DATABASE TABLES
# ============================================================

def check_database():

    print("\n[2] DATABASE TABLE CHECK")

    conn = None

    try:

        conn = get_connection()

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        available_tables = {
            row["name"] for row in tables
        }

        for table, required_columns in REQUIRED_TABLES.items():

            if table not in available_tables:

                report(
                    table,
                    False,
                    "Table does not exist."
                )

                continue

            columns = conn.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()

            available_columns = {
                row["name"] for row in columns
            }

            missing = [
                column
                for column in required_columns
                if column not in available_columns
            ]

            if missing:

                report(
                    table,
                    False,
                    "Missing columns: " + ", ".join(missing)
                )

            else:

                report(
                    table,
                    True,
                    "All required columns available."
                )

    except Exception as error:

        report(
            "DATABASE CONNECTION",
            False,
            str(error)
        )

    finally:

        if conn is not None:
            conn.close()


# ============================================================
# CHECK QUOTA FUNCTIONS
# ============================================================

def check_quota_functions():

    print("\n[3] QUOTA FUNCTION CHECK")

    checks = {

        "quota_manager": [
            "init_quota_database",
            "get_device_quota",
            "get_quota_settings",
            "validate_quota",
            "is_quota_exceeded"
        ],

        "quota_scheduler": [
            "process_quota_resets"
        ],

        "quota_runtime": [
            "start_quota_runtime",
            "stop_quota_runtime"
        ],

        "quota_history": [
            "get_quota_history",
            "get_device_quota_history"
        ],

        "bandwidth_manager": [
            "init_bandwidth_manager",
            "get_bandwidth_map",
            "get_bandwidth_settings",
            "update_traffic_usage"
        ],

        "traffic_monitor": [
            "record_traffic",
            "get_pending_usage",
            "flush_traffic",
            "start_traffic_monitor"
        ],

        "bandwidth_controller": [
            "refresh_configuration",
            "allow_packet",
            "allow_quota",
            "process_packet",
            "main"
        ]

    }

    for module_name, functions in checks.items():

        try:

            module = importlib.import_module(
                module_name
            )

            for function_name in functions:

                available = callable(
                    getattr(
                        module,
                        function_name,
                        None
                    )
                )

                report(
                    f"{module_name}.{function_name}",
                    available,
                    "Available." if available else "Function missing."
                )

        except Exception as error:

            report(
                module_name,
                False,
                str(error)
            )


# ============================================================
# CHECK QUOTA RECORDS
# ============================================================

def check_quota_records():

    print("\n[4] QUOTA RECORD CHECK")

    conn = None

    try:

        conn = get_connection()

        devices = conn.execute("""
            SELECT COUNT(*) AS total
            FROM devices
        """).fetchone()["total"]

        quota_records = conn.execute("""
            SELECT COUNT(*) AS total
            FROM quota_settings
        """).fetchone()["total"]

        bandwidth_records = conn.execute("""
            SELECT COUNT(*) AS total
            FROM bandwidth_settings
        """).fetchone()["total"]

        history_records = conn.execute("""
            SELECT COUNT(*) AS total
            FROM quota_history
        """).fetchone()["total"]

        report(
            "Device records",
            True,
            str(devices)
        )

        report(
            "Quota settings",
            quota_records >= 0,
            str(quota_records)
        )

        report(
            "Bandwidth settings",
            bandwidth_records >= 0,
            str(bandwidth_records)
        )

        report(
            "Quota history",
            history_records >= 0,
            str(history_records)
        )

        missing_quota = conn.execute("""
            SELECT COUNT(*)
            FROM devices d
            LEFT JOIN quota_settings q
                ON d.id = q.device_id
            WHERE q.device_id IS NULL
        """).fetchone()[0]

        missing_bandwidth = conn.execute("""
            SELECT COUNT(*)
            FROM devices d
            LEFT JOIN bandwidth_settings b
                ON d.id = b.device_id
            WHERE b.device_id IS NULL
        """).fetchone()[0]

        report(
            "Quota device synchronization",
            missing_quota == 0,
            f"Missing records: {missing_quota}"
        )

        report(
            "Bandwidth device synchronization",
            missing_bandwidth == 0,
            f"Missing records: {missing_bandwidth}"
        )

    except Exception as error:

        report(
            "QUOTA RECORD CHECK",
            False,
            str(error)
        )

    finally:

        if conn is not None:
            conn.close()


# ============================================================
# FINAL SUMMARY
# ============================================================

def show_summary():

    print("\n" + "=" * 60)

    print(" SMARTACCESS QUOTA DIAGNOSTIC SUMMARY")

    print("=" * 60)

    passed = sum(results)

    failed = len(results) - passed

    print(f"TOTAL CHECKS : {len(results)}")

    print(f"PASSED       : {passed}")

    print(f"FAILED       : {failed}")

    if failed == 0:

        print("\n[READY] All diagnostic checks passed.")

    else:

        print("\n[WARNING] Some components need attention.")

    print("=" * 60)


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 60)

    print(" SMARTACCESS QUOTA SYSTEM DIAGNOSTICS")

    print(" STAGE 14.14")

    print("=" * 60)

    check_modules()

    check_database()

    check_quota_functions()

    check_quota_records()

    show_summary()


if __name__ == "__main__":

    main()