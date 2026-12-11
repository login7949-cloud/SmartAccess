from pathlib import Path
import re
import shutil


BASE_DIR = Path(__file__).resolve().parent

TEMPLATE_DIR = BASE_DIR / "templates"

BACKUP_DIR = BASE_DIR / "backup_stage12"


# ============================================================
# BACKUP
# ============================================================

def backup_file(path):

    relative_path = path.relative_to(BASE_DIR)

    destination = BACKUP_DIR / relative_path

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if not destination.exists():

        shutil.copy2(path, destination)


# ============================================================
# UPDATE APP.PY
# ============================================================

def update_app(content):

    import_line = (
        "from activity_manager import activity_bp"
    )

    if import_line not in content:

        content = content.replace(
            "import psutil",
            import_line + "\n\nimport psutil",
            1
        )

    registration = (
        "app.register_blueprint(activity_bp)"
    )

    if registration not in content:

        marker = (
            "# ================= GLOBAL VARIABLES ================="
        )

        if marker not in content:

            raise RuntimeError(
                "Application configuration marker not found."
            )

        content = content.replace(

            marker,

            registration + "\n\n\n" + marker,

            1

        )

    if import_line not in content:

        raise RuntimeError(
            "Blueprint import could not be added."
        )

    return content


# ============================================================
# DASHBOARD NAVIGATION
# ============================================================

def dashboard_navigation():

    return """
        <p class="menu-label">WORKSPACE</p>

        <nav class="navigation">

            <a href="/" class="nav-item active">
                <i class="fa-solid fa-chart-pie"></i>
                Dashboard
            </a>

            <a href="/device-permissions" class="nav-item">
                <i class="fa-solid fa-laptop"></i>
                Device Permissions
            </a>

            <a href="/access-control" class="nav-item">
                <i class="fa-solid fa-user-lock"></i>
                Access Control
            </a>

            <button class="nav-item future-menu">
                <i class="fa-solid fa-wifi"></i>
                Hotspot Management
            </button>

        </nav>

        <p class="menu-label">NETWORK & SECURITY</p>

        <nav class="navigation">

            <button class="nav-item future-menu">
                <i class="fa-solid fa-gauge-high"></i>
                Bandwidth Management
            </button>

            <button class="nav-item future-menu">
                <i class="fa-solid fa-database"></i>
                Quota Management
            </button>

            <a href="/security-alerts" class="nav-item">
                <i class="fa-solid fa-shield-virus"></i>
                Security Alerts
            </a>

            <button class="nav-item future-menu">
                <i class="fa-solid fa-ban"></i>
                Domain Rules
            </button>

            <a href="/activity-logs" class="nav-item">
                <i class="fa-solid fa-clock-rotate-left"></i>
                Activity Logs
            </a>

        </nav>

        <p class="menu-label">SYSTEM</p>

        <nav class="navigation">

            <button class="nav-item future-menu">
                <i class="fa-solid fa-gear"></i>
                Settings
            </button>

        </nav>

        """


# ============================================================
# UPDATE DASHBOARD
# ============================================================

def update_dashboard(content):

    start_marker = (
        '<p class="menu-label">WORKSPACE</p>'
    )

    end_marker = (
        '<div class="sidebar-bottom">'
    )

    start = content.index(start_marker)

    end = content.index(end_marker, start)

    content = (

        content[:start]

        + dashboard_navigation().strip()

        + "\n\n        "

        + content[end:]

    )

    content = re.sub(

        r'(<span>DNS Filtering</span>\s*)'
        r'<span class="module-pending">Pending</span>',

        r'\1<span class="module-ready">Integrated</span>',

        content,

        count=1

    )

    content = content.replace(

        "Devices responding to ping",

        "Devices detected as online"

    )

    return content


# ============================================================
# STANDARD NAVIGATION
# ============================================================

def standard_navigation(active_page):

    menus = [

        (
            "/",
            "Dashboard",
            "dashboard"
        ),

        (
            "/device-permissions",
            "Device Permissions",
            "devices"
        ),

        (
            "/access-control",
            "Access Control",
            "access"
        ),

        (
            "/activity-logs",
            "Activity Logs",
            "activity"
        ),

        (
            "/security-alerts",
            "Security Alerts",
            "security"
        )

    ]

    lines = [

        '<nav class="navigation">'

    ]

    for url, label, page in menus:

        css_class = "nav-item"

        if page == active_page:

            css_class += " active"

        lines.append(

            f'        <a href="{url}" '
            f'class="{css_class}">'
            f'{label}</a>'

        )

    lines.append("    </nav>")

    return "\n".join(lines)


# ============================================================
# UPDATE EXISTING PAGES
# ============================================================

def update_page(content, active_page):

    pattern = (

        r'<nav class="navigation">'

        r'.*?'

        r'</nav>'

    )

    updated, count = re.subn(

        pattern,

        lambda match: standard_navigation(active_page),

        content,

        count=1,

        flags=re.DOTALL

    )

    if count != 1:

        raise RuntimeError(
            "Navigation section not found."
        )

    return updated


# ============================================================
# MAIN INTEGRATION
# ============================================================

def main():

    print("=" * 60)

    print(" SMARTACCESS - STAGE 12 INTEGRATION")

    print("=" * 60)

    required_files = [

        BASE_DIR / "app.py",

        BASE_DIR / "activity_manager.py",

        TEMPLATE_DIR / "dashboard.html",

        TEMPLATE_DIR / "device_permissions.html",

        TEMPLATE_DIR / "access_control.html",

        TEMPLATE_DIR / "activity_logs.html",

        TEMPLATE_DIR / "security_alerts.html",

        BASE_DIR / "statict/css/activity.css",

        BASE_DIR / "statict/js/activity_logs.js",

        BASE_DIR / "statict/js/security_alerts.js"

    ]

    for path in required_files:

        if not path.is_file():

            raise FileNotFoundError(
                f"Required file not found: {path.name}"
            )

    targets = {

        BASE_DIR / "app.py":

            update_app,

        TEMPLATE_DIR / "dashboard.html":

            update_dashboard,

        TEMPLATE_DIR / "device_permissions.html":

            lambda content: update_page(
                content,
                "devices"
            ),

        TEMPLATE_DIR / "access_control.html":

            lambda content: update_page(
                content,
                "access"
            )

    }

    updates = {}

    # PREPARE ALL CHANGES

    for path, updater in targets.items():

        content = path.read_text(
            encoding="utf-8-sig"
        )

        updates[path] = updater(content)

    # BACKUP ORIGINAL FILES

    for path in updates:

        backup_file(path)

    # SAVE UPDATED FILES

    for path, content in updates.items():

        path.write_text(
            content,
            encoding="utf-8"
        )

        print("[UPDATED]", path.name)

    print("\n[OK] Stage 12 integration completed.")

    print("[OK] Original files backed up.")

    print("[OK] Database remains unchanged.")

    print("\nBackup location:")

    print(BACKUP_DIR)

    print("=" * 60)


if __name__ == "__main__":

    main()