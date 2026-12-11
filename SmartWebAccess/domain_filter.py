# ============================================================
# SMARTACCESS DOMAIN FILTERING ENGINE
# ============================================================

import re

from urllib.parse import urlsplit
from database import get_connection


# ============================================================
# DOMAIN VALIDATION
# ============================================================

def normalize_domain(domain):

    if not isinstance(domain, str):
        raise ValueError("Invalid domain.")

    domain = domain.strip().lower()

    if "://" not in domain:
        domain = "//" + domain

    domain = urlsplit(domain).hostname

    if not domain:
        raise ValueError("Invalid domain.")

    domain = domain.rstrip(".")
    domain = domain.encode("idna").decode("ascii")

    if len(domain) > 253:
        raise ValueError("Invalid domain length.")

    pattern = (
        r"(?:[a-z0-9]"
        r"(?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
        r"[a-z0-9-]{2,63}"
    )

    if not re.fullmatch(pattern, domain):
        raise ValueError("Invalid domain format.")

    return domain


# ============================================================
# DOMAIN MATCHING
# ============================================================

def domain_matches(domain, target):

    target = target.lower().rstrip(".")

    return (
        domain == target
        or domain.endswith("." + target)
    )


# ============================================================
# GET DEVICE
# ============================================================

def get_device(device_id):

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT
                d.id,
                d.device_name,
                d.ip_address,
                d.mac_address,
                d.role_id,
                r.name AS role_name

            FROM devices d

            LEFT JOIN roles r
                ON d.role_id = r.id

            WHERE d.id = ?
        """, (device_id,)).fetchone()

        return dict(row) if row else None

    finally:

        conn.close()


# ============================================================
# GET DOMAIN RULE
# ============================================================

def get_domain_rule(domain):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                id,
                domain,
                rule_type,
                reason

            FROM domain_rules

            ORDER BY LENGTH(domain) DESC
        """).fetchall()

        for row in rows:

            if domain_matches(domain, row["domain"]):

                return dict(row)

        return None

    finally:

        conn.close()


# ============================================================
# GET WEBSITE CATEGORY
# ============================================================

def get_website_category(domain):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                w.domain,
                c.id AS category_id,
                c.name AS category_name

            FROM websites w

            LEFT JOIN categories c
                ON w.category_id = c.id

            ORDER BY LENGTH(w.domain) DESC
        """).fetchall()

        for row in rows:

            if domain_matches(domain, row["domain"]):

                return dict(row)

        row = conn.execute("""
            SELECT
                id AS category_id,
                name AS category_name

            FROM categories

            WHERE name = 'Other'
        """).fetchone()

        return dict(row) if row else None

    finally:

        conn.close()


# ============================================================
# EVALUATE DOMAIN ACCESS
# ============================================================

def evaluate_domain(device_id, requested_domain):

    try:

        domain = normalize_domain(requested_domain)

    except ValueError as error:

        return {
            "allowed": False,
            "action": "BLOCK",
            "reason": str(error),
            "domain": requested_domain
        }

    device = get_device(device_id)

    if not device:

        return {
            "allowed": False,
            "action": "BLOCK",
            "reason": "Unknown device.",
            "domain": domain
        }

    conn = get_connection()

    try:

        access = conn.execute("""
            SELECT access_status
            FROM device_access
            WHERE device_id = ?
        """, (device_id,)).fetchone()

        if access and access["access_status"] != "ALLOWED":

            return {
                "allowed": False,
                "action": "BLOCK",
                "reason": "Device permission denied.",
                "domain": domain
            }

        category = get_website_category(domain)

        # MALICIOUS CATEGORY PROTECTION

        if category:

            if category["category_name"] == "Malicious":

                return {
                    "allowed": False,
                    "action": "BLOCK",
                    "reason": "Malicious website category.",
                    "domain": domain,
                    "category": "Malicious"
                }

        # BLACKLIST AND WHITELIST

        rule = get_domain_rule(domain)

        if rule:

            if rule["rule_type"] == "BLACKLIST":

                return {
                    "allowed": False,
                    "action": "BLOCK",
                    "reason": (
                        rule["reason"]
                        or "Domain is blacklisted."
                    ),
                    "domain": domain
                }

            if rule["rule_type"] == "WHITELIST":

                return {
                    "allowed": True,
                    "action": "ALLOW",
                    "reason": "Domain is whitelisted.",
                    "domain": domain
                }

        # ROLE-BASED POLICY

        if category:

            policy = conn.execute("""
                SELECT action

                FROM access_policies

                WHERE role_id = ?
                AND category_id = ?
            """, (
                device["role_id"],
                category["category_id"]
            )).fetchone()

            if policy:

                action = policy["action"]

                return {
                    "allowed": action != "BLOCK",
                    "action": action,
                    "reason": "Role-based category policy.",
                    "domain": domain,
                    "category": category["category_name"],
                    "role": device["role_name"]
                }

        # DEFAULT ACCESS

        return {
            "allowed": True,
            "action": "ALLOW",
            "reason": "No blocking policy found.",
            "domain": domain,
            "role": device["role_name"]
        }

    finally:

        conn.close()


# ============================================================
# ACTIVITY LOGGING
# ============================================================

def log_domain_activity(
    device_id,
    domain,
    action,
    reason
):

    conn = get_connection()

    try:

        conn.execute("""
            INSERT INTO activity_logs (
                device_id,
                domain,
                action,
                reason
            )

            VALUES (?, ?, ?, ?)
        """, (
            device_id,
            domain,
            action,
            reason
        ))

        conn.commit()

    finally:

        conn.close()


# ============================================================
# ADD DOMAIN RULE
# ============================================================

def add_domain_rule(
    domain,
    rule_type,
    reason=""
):

    domain = normalize_domain(domain)

    rule_type = rule_type.strip().upper()

    if rule_type not in (
        "BLACKLIST",
        "WHITELIST"
    ):

        raise ValueError("Invalid rule type.")

    conn = get_connection()

    try:

        conn.execute("""
            INSERT INTO domain_rules (
                domain,
                rule_type,
                reason
            )

            VALUES (?, ?, ?)

            ON CONFLICT(domain)

            DO UPDATE SET
                rule_type = excluded.rule_type,
                reason = excluded.reason
        """, (
            domain,
            rule_type,
            reason
        ))

        conn.commit()

        return True

    finally:

        conn.close()


# ============================================================
# DELETE DOMAIN RULE
# ============================================================

def delete_domain_rule(rule_id):

    conn = get_connection()

    try:

        cursor = conn.execute("""
            DELETE FROM domain_rules
            WHERE id = ?
        """, (rule_id,))

        conn.commit()

        return cursor.rowcount > 0

    finally:

        conn.close()


# ============================================================
# GET ALL DOMAIN RULES
# ============================================================

def get_domain_rules():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                id,
                domain,
                rule_type,
                reason,
                created_at

            FROM domain_rules

            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:

        conn.close()


# ============================================================
# MODULE TEST
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print(" SMARTACCESS DOMAIN FILTERING ENGINE")
    print("=" * 60)

    print("[SUCCESS] evaluate_domain available")
    print("[SUCCESS] log_domain_activity available")
    print("[SUCCESS] Domain filtering module loaded")

    print("=" * 60)