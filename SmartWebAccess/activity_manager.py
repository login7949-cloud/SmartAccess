from flask import (
    Blueprint,
    render_template,
    jsonify,
    request
)

from database import get_connection


activity_bp = Blueprint(
    "activity",
    __name__
)


# ============================================================
# ACTIVITY LOGS PAGE
# ============================================================

@activity_bp.route("/activity-logs")
def activity_logs_page():

    return render_template(
        "activity_logs.html"
    )


# ============================================================
# ACTIVITY LOGS API
# ============================================================

@activity_bp.route("/api/activity-logs")
def activity_logs_api():

    search = request.args.get(
        "search", ""
    ).strip()

    action = request.args.get(
        "action", ""
    ).upper()

    device_id = request.args.get(
        "device_id", type=int
    )

    page = max(
        1,
        request.args.get("page", 1, type=int)
    )

    limit = 50

    offset = (page - 1) * limit

    conditions = []

    parameters = []

    if search:

        conditions.append("""
            (
                a.domain LIKE ?
                OR d.device_name LIKE ?
                OR d.ip_address LIKE ?
            )
        """)

        keyword = f"%{search}%"

        parameters.extend([
            keyword,
            keyword,
            keyword
        ])

    if action in [
        "ALLOW",
        "BLOCK",
        "WARNING"
    ]:

        conditions.append("a.action = ?")

        parameters.append(action)

    if device_id is not None:

        conditions.append("a.device_id = ?")

        parameters.append(device_id)

    where_clause = ""

    if conditions:

        where_clause = (
            "WHERE " + " AND ".join(conditions)
        )

    conn = get_connection()

    try:

        total = conn.execute(f"""
            SELECT COUNT(*)

            FROM activity_logs a

            LEFT JOIN devices d
                ON a.device_id = d.id

            {where_clause}

        """, parameters).fetchone()[0]

        rows = conn.execute(f"""
            SELECT
                a.id,
                a.device_id,

                COALESCE(
                    d.device_name,
                    'Unknown Device'
                ) AS device_name,

                d.ip_address,

                COALESCE(
                    r.name,
                    'Unassigned'
                ) AS role,

                a.domain,
                a.action,
                a.reason,

                COALESCE(
                    (
                        SELECT c.name

                        FROM websites w

                        JOIN categories c
                            ON w.category_id = c.id

                        WHERE
                            LOWER(a.domain) =
                                LOWER(w.domain)

                            OR SUBSTR(
                                LOWER(a.domain),
                                -(LENGTH(w.domain) + 1)
                            ) = '.' || LOWER(w.domain)

                        ORDER BY LENGTH(w.domain) DESC

                        LIMIT 1
                    ),
                    'Other'
                ) AS category,

                datetime(
                    a.timestamp,
                    'localtime'
                ) AS timestamp

            FROM activity_logs a

            LEFT JOIN devices d
                ON a.device_id = d.id

            LEFT JOIN roles r
                ON d.role_id = r.id

            {where_clause}

            ORDER BY a.id DESC

            LIMIT ? OFFSET ?

        """, parameters + [
            limit,
            offset
        ]).fetchall()

        return jsonify({

            "success": True,

            "logs": [
                dict(row)
                for row in rows
            ],

            "total": total,

            "page": page,

            "total_pages": max(
                1,
                (total + limit - 1) // limit
            )

        })

    finally:

        conn.close()


# ============================================================
# ACTIVITY STATISTICS
# ============================================================

@activity_bp.route("/api/activity-statistics")
def activity_statistics_api():

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT

                COUNT(*) AS total,

                COALESCE(
                    SUM(
                        CASE WHEN action = 'ALLOW'
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS allowed,

                COALESCE(
                    SUM(
                        CASE WHEN action = 'BLOCK'
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS blocked,

                COALESCE(
                    SUM(
                        CASE WHEN action = 'WARNING'
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS warnings

            FROM activity_logs

        """).fetchone()

        return jsonify(dict(row))

    finally:

        conn.close()


# ============================================================
# DEVICE FILTER
# ============================================================

@activity_bp.route("/api/activity-devices")
def activity_devices_api():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                id,
                device_name,
                ip_address

            FROM devices

            ORDER BY device_name, id

        """).fetchall()

        return jsonify([
            dict(row)
            for row in rows
        ])

    finally:

        conn.close()


# ============================================================
# SECURITY ALERTS PAGE
# ============================================================

@activity_bp.route("/security-alerts")
def security_alerts_page():

    return render_template(
        "security_alerts.html"
    )


# ============================================================
# SECURITY ALERTS API
# ============================================================

@activity_bp.route("/api/security-alerts")
def security_alerts_api():

    search = request.args.get(
        "search", ""
    ).strip()

    severity = request.args.get(
        "severity", ""
    ).upper()

    device_id = request.args.get(
        "device_id", type=int
    )

    page = max(
        1,
        request.args.get("page", 1, type=int)
    )

    limit = 50

    offset = (page - 1) * limit

    conditions = []

    parameters = []

    if search:

        conditions.append("""
            (
                s.domain LIKE ?
                OR d.device_name LIKE ?
                OR d.ip_address LIKE ?
                OR s.threat_type LIKE ?
            )
        """)

        keyword = f"%{search}%"

        parameters.extend([
            keyword,
            keyword,
            keyword,
            keyword
        ])

    if severity in [
        "LOW",
        "MEDIUM",
        "HIGH",
        "CRITICAL"
    ]:

        conditions.append("s.severity = ?")

        parameters.append(severity)

    if device_id is not None:

        conditions.append("s.device_id = ?")

        parameters.append(device_id)

    where_clause = ""

    if conditions:

        where_clause = (
            "WHERE " + " AND ".join(conditions)
        )

    conn = get_connection()

    try:

        total = conn.execute(f"""
            SELECT COUNT(*)

            FROM security_alerts s

            LEFT JOIN devices d
                ON s.device_id = d.id

            {where_clause}

        """, parameters).fetchone()[0]

        rows = conn.execute(f"""
            SELECT

                s.id,
                s.device_id,

                COALESCE(
                    d.device_name,
                    'Unknown Device'
                ) AS device_name,

                d.ip_address,

                COALESCE(
                    r.name,
                    'Unassigned'
                ) AS role,

                s.domain,
                s.threat_type,
                s.severity,

                COALESCE(
                    a.violation_count,
                    0
                ) AS violation_count,

                COALESCE(
                    a.access_status,
                    'ALLOWED'
                ) AS access_status,

                datetime(
                    a.suspension_until,
                    'localtime'
                ) AS suspension_until,

                datetime(
                    s.timestamp,
                    'localtime'
                ) AS timestamp

            FROM security_alerts s

            LEFT JOIN devices d
                ON s.device_id = d.id

            LEFT JOIN roles r
                ON d.role_id = r.id

            LEFT JOIN device_access a
                ON d.id = a.device_id

            {where_clause}

            ORDER BY s.id DESC

            LIMIT ? OFFSET ?

        """, parameters + [
            limit,
            offset
        ]).fetchall()

        return jsonify({

            "success": True,

            "alerts": [
                dict(row)
                for row in rows
            ],

            "total": total,

            "page": page,

            "total_pages": max(
                1,
                (total + limit - 1) // limit
            )

        })

    finally:

        conn.close()


# ============================================================
# SECURITY STATISTICS
# ============================================================

@activity_bp.route("/api/security-statistics")
def security_statistics_api():

    conn = get_connection()

    try:

        alerts = conn.execute("""
            SELECT

                COUNT(*) AS total,

                COALESCE(
                    SUM(
                        CASE WHEN severity = 'HIGH'
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS high,

                COALESCE(
                    SUM(
                        CASE WHEN severity = 'CRITICAL'
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS critical

            FROM security_alerts

        """).fetchone()

        suspended = conn.execute("""
            SELECT COUNT(*)

            FROM device_access

            WHERE access_status = 'SUSPENDED'

        """).fetchone()[0]

        violations = conn.execute("""
            SELECT COUNT(*)

            FROM violation_history

        """).fetchone()[0]

        return jsonify({

            "total": alerts["total"],

            "high": alerts["high"],

            "critical": alerts["critical"],

            "suspended": suspended,

            "violations": violations

        })

    finally:

        conn.close()