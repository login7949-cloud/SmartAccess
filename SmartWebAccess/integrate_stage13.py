import ast
import re
import shutil

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

TEMPLATE_DIR = BASE_DIR / "templates"

BACKUP_DIR = BASE_DIR / "backup_stage13"


# ==========================================
# BACKUP ORIGINAL FILE
# ==========================================

def backup_file(path):

    destination = BACKUP_DIR / path.relative_to(
        BASE_DIR
    )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if not destination.exists():

        shutil.copy2(path, destination)

        print("[BACKUP]", path.name)


# ==========================================
# UPDATE FLASK APPLICATION
# ==========================================

def update_app(content):

    import_line = (
        "from bandwidth_manager import bandwidth_bp"
    )

    registration = (
        "app.register_blueprint(bandwidth_bp)"
    )

    if registration in content:

        return content

    tree = ast.parse(content)

    app_node = None

    for node in tree.body:

        if isinstance(node, ast.Assign):

            for target in node.targets:

                if (

                    isinstance(target, ast.Name)

                    and target.id == "app"

                    and isinstance(node.value, ast.Call)

                ):

                    app_node = node

                    break

        if app_node is not None:

            break

    if app_node is None:

        raise RuntimeError(
            "Flask application not found."
        )

    lines = content.splitlines(keepends=True)

    new_code = "\n\n"

    if import_line not in content:

        new_code += import_line + "\n"

    new_code += registration + "\n\n"

    lines.insert(

        app_node.end_lineno,

        new_code

    )

    updated_content = "".join(lines)

    ast.parse(updated_content)

    return updated_content


# ==========================================
# GENERATE BANDWIDTH MENU
# ==========================================

def generate_bandwidth_link(content):

    if 'class="activity-sidebar"' in content:

        return """

<a href="/bandwidth">
    Bandwidth Management
</a>

"""

    return """

<a href="/bandwidth" class="nav-item">

    <i class="fa-solid fa-gauge-high"></i>

    <span>Bandwidth Management</span>

</a>

"""


# ==========================================
# UPDATE SIDEBAR NAVIGATION
# ==========================================

def update_navigation(content):

    # Prevent duplicate menu

    if re.search(

        r'href\s*=\s*["\']/bandwidth["\']',

        content,

        flags=re.IGNORECASE

    ):

        return content

    bandwidth_link = generate_bandwidth_link(
        content
    )

    # Find sidebar

    sidebar_pattern = (
        r'<aside\b[^>]*>.*?</aside>'
    )

    sidebar_match = re.search(

        sidebar_pattern,

        content,

        flags=re.DOTALL | re.IGNORECASE

    )

    if sidebar_match:

        sidebar = sidebar_match.group(0)

        # Replace existing bandwidth menu

        anchor_pattern = (
            r'<a\b[^>]*>.*?</a>'
        )

        for anchor in re.finditer(

            anchor_pattern,

            sidebar,

            flags=re.DOTALL | re.IGNORECASE

        ):

            anchor_text = re.sub(

                r'<[^>]+>',

                " ",

                anchor.group(0)

            )

            anchor_text = " ".join(
                anchor_text.split()
            ).lower()

            if "bandwidth management" in anchor_text:

                updated_sidebar = (

                    sidebar[:anchor.start()]

                    + bandwidth_link

                    + sidebar[anchor.end():]

                )

                return (

                    content[:sidebar_match.start()]

                    + updated_sidebar

                    + content[sidebar_match.end():]

                )

        # Insert after Access Control

        access_pattern = (

            r'<a\b[^>]*'

            r'href\s*=\s*["\']/access-control["\']'

            r'[^>]*>.*?</a>'

        )

        updated_sidebar, count = re.subn(

            access_pattern,

            lambda match: (

                match.group(0)

                + bandwidth_link

            ),

            sidebar,

            count=1,

            flags=re.DOTALL | re.IGNORECASE

        )

        # Fallback: insert inside navigation

        if count == 0:

            updated_sidebar, count = re.subn(

                r'</nav\s*>',

                lambda match: (

                    bandwidth_link

                    + match.group(0)

                ),

                sidebar,

                count=1,

                flags=re.IGNORECASE

            )

        # Fallback: insert inside sidebar

        if count == 0:

            updated_sidebar = re.sub(

                r'</aside\s*>',

                lambda match: (

                    bandwidth_link

                    + match.group(0)

                ),

                sidebar,

                count=1,

                flags=re.IGNORECASE

            )

        return (

            content[:sidebar_match.start()]

            + updated_sidebar

            + content[sidebar_match.end():]

        )

    # Fallback when sidebar uses another element

    updated_content, count = re.subn(

        r'</nav\s*>',

        lambda match: (

            bandwidth_link

            + match.group(0)

        ),

        content,

        count=1,

        flags=re.IGNORECASE

    )

    if count > 0:

        return updated_content

    # No supported navigation structure

    print(
        "[WARNING] Navigation container not found."
    )

    return content


# ==========================================
# VALIDATE REQUIRED FILES
# ==========================================

def validate_files():

    required_files = [

        BASE_DIR / "app.py",

        BASE_DIR / "bandwidth_manager.py",

        BASE_DIR / "traffic_monitor.py",

        BASE_DIR / "bandwidth_controller.py",

        TEMPLATE_DIR / "dashboard.html",

        TEMPLATE_DIR / "device_permissions.html",

        TEMPLATE_DIR / "access_control.html",

        TEMPLATE_DIR / "activity_logs.html",

        TEMPLATE_DIR / "security_alerts.html",

        TEMPLATE_DIR / "bandwidth.html",

        BASE_DIR / "statict/js/bandwidth.js"

    ]

    missing = [

        str(path)

        for path in required_files

        if not path.is_file()

    ]

    if missing:

        raise FileNotFoundError(

            "Required files missing:\n"

            + "\n".join(missing)

        )


# ==========================================
# MAIN INTEGRATION
# ==========================================

def main():

    print("=" * 60)

    print(" SMARTACCESS STAGE 13 INTEGRATION V2")

    print("=" * 60)

    validate_files()

    targets = {

        BASE_DIR / "app.py":
            update_app,

        TEMPLATE_DIR / "dashboard.html":
            update_navigation,

        TEMPLATE_DIR / "device_permissions.html":
            update_navigation,

        TEMPLATE_DIR / "access_control.html":
            update_navigation,

        TEMPLATE_DIR / "activity_logs.html":
            update_navigation,

        TEMPLATE_DIR / "security_alerts.html":
            update_navigation

    }

    prepared_files = {}

    navigation_warnings = []

    for path, updater in targets.items():

        original_content = path.read_text(
            encoding="utf-8-sig"
        )

        updated_content = updater(
            original_content
        )

        if path.suffix == ".html":

            if not re.search(

                r'href\s*=\s*["\']/bandwidth["\']',

                updated_content,

                flags=re.IGNORECASE

            ):

                navigation_warnings.append(
                    path.name
                )

        if updated_content != original_content:

            prepared_files[path] = updated_content

        else:

            print("[UNCHANGED]", path.name)

    # Backup files before applying changes

    for path in prepared_files:

        backup_file(path)

    # Apply changes

    for path, content in prepared_files.items():

        path.write_text(

            content,

            encoding="utf-8"

        )

        print("[UPDATED]", path.name)

    print()

    print("=" * 60)

    print("[OK] Stage 13 integration completed.")

    print("[OK] Bandwidth Blueprint registered.")

    if navigation_warnings:

        print(
            "[WARNING] Some menus were not updated:"
        )

        for filename in navigation_warnings:

            print(" -", filename)

    else:

        print("[OK] Navigation updated.")

    print("[OK] Original changed files backed up.")

    print("[OK] Database remains unchanged.")

    print("=" * 60)

    print()

    print("Backup location:")

    print(BACKUP_DIR)


if __name__ == "__main__":

    main()