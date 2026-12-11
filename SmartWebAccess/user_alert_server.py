# ============================================================
# SMARTACCESS USER BLOCK ALERT SERVER
# STAGE 15.4
# ============================================================

from flask import Flask, request, render_template_string
from urllib.parse import urlsplit
import re

app = Flask(__name__)

HOTSPOT_IP = "192.168.137.1"

BLOCK_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">

<title>Access Blocked | SmartAccess</title>

<style>
* { box-sizing: border-box; }

body {
    margin: 0;
    min-height: 100vh;
    display: flex;
    justify-content: center;
    align-items: center;
    padding: 20px;
    background: #f1f5f9;
    font-family: Arial, sans-serif;
    color: #172033;
}

.container {
    width: 100%;
    max-width: 480px;
    background: white;
    border-radius: 18px;
    padding: 32px 26px;
    text-align: center;
    box-shadow: 0 12px 40px rgba(0,0,0,.08);
}

.logo {
    font-size: 14px;
    font-weight: bold;
    letter-spacing: 2px;
    margin-bottom: 30px;
}

.icon {
    width: 82px;
    height: 82px;
    margin: auto;
    border-radius: 50%;
    background: #fee2e2;
    color: #dc2626;
    display: flex;
    justify-content: center;
    align-items: center;
    font-size: 42px;
    font-weight: bold;
}

h1 {
    color: #dc2626;
    margin: 22px 0 10px;
    font-size: 29px;
}

.subtitle {
    color: #64748b;
    line-height: 1.6;
    font-size: 14px;
}

.details {
    text-align: left;
    background: #f8fafc;
    padding: 18px;
    border-radius: 12px;
    margin-top: 25px;
}

.label {
    color: #64748b;
    font-size: 11px;
    font-weight: bold;
    margin-top: 14px;
    letter-spacing: 1px;
}

.label:first-child { margin-top: 0; }

.value {
    font-size: 14px;
    font-weight: bold;
    margin-top: 6px;
    overflow-wrap: anywhere;
}

.category {
    display: inline-block;
    padding: 7px 12px;
    background: #fee2e2;
    color: #b91c1c;
    border-radius: 20px;
    font-size: 12px;
}

.notice {
    margin-top: 22px;
    font-size: 13px;
    line-height: 1.6;
    color: #64748b;
}

.footer {
    margin-top: 28px;
    color: #64748b;
    font-size: 11px;
    letter-spacing: 1px;
}
</style>
</head>

<body>
<div class="container">

    <div class="logo">SMARTACCESS PROTECTION</div>

    <div class="icon">!</div>

    <h1>Access Blocked</h1>

    <p class="subtitle">
        This website is not allowed to be accessed
        through your current network.
    </p>

    <div class="details">

        <div class="label">BLOCKED WEBSITE</div>
        <div class="value">{{ domain }}</div>

        <div class="label">CATEGORY</div>
        <div class="value">
            <span class="category">{{ category }}</span>
        </div>

        <div class="label">REASON</div>
        <div class="value">{{ reason }}</div>

    </div>

    <p class="notice">
        Access has been restricted by your network
        administrator to maintain network security.
        Contact your administrator if you believe
        this is a mistake.
    </p>

    <div class="footer">
        PROTECTED BY SMARTACCESS
    </div>

</div>
</body>
</html>
"""


def safe_domain(value):

    if not isinstance(value, str):
        return "Unknown website"

    value = value.strip()

    if len(value) > 253:
        return "Unknown website"

    parsed = urlsplit(
        value if "://" in value else "//" + value
    )

    hostname = parsed.hostname

    if not hostname:
        return "Unknown website"

    if not re.fullmatch(r"[a-zA-Z0-9.-]+", hostname):
        return "Unknown website"

    return hostname.lower()


def get_category(domain):

    from database import get_connection

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                c.name AS category_name,
                w.domain

            FROM websites w

            JOIN categories c
                ON w.category_id = c.id

            ORDER BY LENGTH(w.domain) DESC

        """).fetchall()

        for row in rows:

            target = row["domain"].lower().rstrip(".")

            if (
                domain == target
                or domain.endswith("." + target)
            ):

                return row["category_name"]

        return "Restricted Website"

    finally:

        conn.close()


def get_reason(category):

    reasons = {
        "Malicious": "This domain is classified as a malicious website.",
        "Social Media": "Social media access is restricted by network policy.",
        "Gaming": "Gaming websites are restricted by network policy.",
        "Entertainment": "Entertainment access is restricted by network policy.",
        "Shopping": "Shopping websites are restricted by network policy."
    }

    return reasons.get(
        category,
        "This website is blocked by the network administrator."
    )


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def blocked(path):

    domain = safe_domain(
        request.host.split(":")[0]
    )

    category = get_category(domain)

    reason = get_reason(category)

    print(
        f"[USER ALERT] {domain} | {category}",
        flush=True
    )

    return render_template_string(
        BLOCK_PAGE,
        domain=domain,
        category=category,
        reason=reason
    ), 403


@app.route("/health")
def health():

    return {
        "success": True,
        "service": "SmartAccess User Block Alert"
    }


if __name__ == "__main__":

    print("=" * 55)
    print(" SMARTACCESS USER BLOCK ALERT")
    print("=" * 55)

    print("[OK] User block page initialized.")
    print("[OK] HTTP interception page ready.")
    print("[SERVER] http://0.0.0.0:80")

    app.run(
        host="0.0.0.0",
        port=80,
        debug=False,
        threaded=True
    )