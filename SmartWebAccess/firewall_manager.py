# ============================================================
# SMARTACCESS FIREWALL MANAGER
# WINDOWS DEFENDER FIREWALL INTEGRATION
# ============================================================

import subprocess
import ctypes
import ipaddress
import json

from database import get_connection
from device_scanner import HOTSPOT_IP


RULE_PREFIX = "SmartAccess-Device"
RULE_GROUP = "SmartAccess Network Protection"


# ============================================================
# ADMINISTRATOR CHECK
# ============================================================

def is_admin():

    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0

    except Exception:
        return False


# ============================================================
# POWERSHELL EXECUTION
# ============================================================

def run_powershell(command):

    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            command
        ],
        capture_output=True,
        text=True,
        timeout=30
    )

    if result.returncode != 0:

        raise RuntimeError(
            result.stderr.strip()
            or result.stdout.strip()
            or "PowerShell execution failed."
        )

    return result.stdout.strip()


# ============================================================
# GET HOTSPOT INTERFACE
# ============================================================

def get_hotspot_interface():

    hotspot_ip = str(ipaddress.IPv4Address(HOTSPOT_IP))

    command = f"""
    $adapter = Get-NetIPAddress `
        -AddressFamily IPv4 `
        -IPAddress '{hotspot_ip}' `
        -ErrorAction Stop

    $adapter.InterfaceAlias
    """

    result = run_powershell(command)

    if not result:

        raise RuntimeError(
            "Windows hotspot interface not found."
        )

    return result.splitlines()[-1].strip()


# ============================================================
# VALIDATE IP ADDRESS
# ============================================================

def validate_ip(ip_address):

    try:

        return str(
            ipaddress.IPv4Address(ip_address)
        )

    except Exception:

        raise ValueError(
            f"Invalid IPv4 address: {ip_address}"
        )


# ============================================================
# GET RESTRICTED DEVICES
# ============================================================

def get_restricted_devices():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                d.id,
                d.ip_address,
                d.mac_address,

                COALESCE(
                    a.access_status,
                    'ALLOWED'
                ) AS access_status

            FROM devices d

            LEFT JOIN device_access a
                ON d.id = a.device_id

        """).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


# ============================================================
# CREATE FIREWALL RULES
# ============================================================

def block_device(device_id, ip_address):

    if not is_admin():

        raise PermissionError(
            "Run SmartAccess as Administrator."
        )

    ip_address = validate_ip(ip_address)

    interface = get_hotspot_interface()

    interface = interface.replace("'", "''")

    rule_in = f"{RULE_PREFIX}-{device_id}-IN"
    rule_out = f"{RULE_PREFIX}-{device_id}-OUT"

    command = f"""

    $rules = @(
        @{{
            Name = '{rule_in}'
            Direction = 'Inbound'
        }},
        @{{
            Name = '{rule_out}'
            Direction = 'Outbound'
        }}
    )

    foreach ($rule in $rules) {{

        Get-NetFirewallRule `
            -Name $rule.Name `
            -ErrorAction SilentlyContinue |
            Remove-NetFirewallRule

        New-NetFirewallRule `
            -Name $rule.Name `
            -DisplayName $rule.Name `
            -Group '{RULE_GROUP}' `
            -Direction $rule.Direction `
            -Action Block `
            -RemoteAddress '{ip_address}' `
            -InterfaceAlias '{interface}' `
            -Profile Any `
            -Enabled True `
            -ErrorAction Stop | Out-Null

    }}

    """

    run_powershell(command)

    return True


# ============================================================
# REMOVE FIREWALL RULES
# ============================================================

def unblock_device(device_id):

    if not is_admin():

        raise PermissionError(
            "Run SmartAccess as Administrator."
        )

    rule_in = f"{RULE_PREFIX}-{device_id}-IN"
    rule_out = f"{RULE_PREFIX}-{device_id}-OUT"

    command = f"""

    @('{rule_in}', '{rule_out}') |

    ForEach-Object {{

        Get-NetFirewallRule `
            -Name $_ `
            -ErrorAction SilentlyContinue |

            Remove-NetFirewallRule

    }}

    """

    run_powershell(command)

    return True


# ============================================================
# SYNCHRONIZE FIREWALL RULES
# ============================================================

def sync_firewall_rules():

    if not is_admin():

        raise PermissionError(
            "Administrator privileges required."
        )

    devices = get_restricted_devices()

    active_rule_ids = set()

    for device in devices:

        device_id = device["id"]

        ip_address = device["ip_address"]

        status = device["access_status"]

        if status in [
            "DENIED",
            "SUSPENDED",
            "PENDING"
        ]:

            if not ip_address:
                continue

            block_device(
                device_id,
                ip_address
            )

            active_rule_ids.add(device_id)

        elif status == "ALLOWED":

            unblock_device(device_id)

    # REMOVE RULES FOR DELETED DEVICES

    command = f"""

    Get-NetFirewallRule `
        -Group '{RULE_GROUP}' `
        -ErrorAction SilentlyContinue |

    Where-Object {{

        $_.Name -like '{RULE_PREFIX}-*'

    }} |

    ForEach-Object {{

        if ($_.Name -match
            '^{RULE_PREFIX}-(\\d+)-(IN|OUT)$') {{

            $deviceId = [int]$Matches[1]

            $activeIds = @(
                {','.join(map(str, sorted(active_rule_ids)))}
            )

            if ($deviceId -notin $activeIds) {{

                Remove-NetFirewallRule `
                    -Name $_.Name

            }}

        }}

    }}

    """

    run_powershell(command)

    return True


# ============================================================
# FIREWALL STATUS
# ============================================================

def get_firewall_status():

    administrator = is_admin()

    try:

        interface = get_hotspot_interface()

        interface_error = None

    except Exception as error:

        interface = None

        interface_error = str(error)

    try:

        command = f"""

        Get-NetFirewallRule `
            -Group '{RULE_GROUP}' `
            -ErrorAction SilentlyContinue |

        Where-Object {{
            $_.Enabled -eq 'True'
        }} |

        Select-Object Name, Direction, Action |

        ConvertTo-Json -Compress

        """

        result = run_powershell(command)

        rules = json.loads(result) if result else []

        if isinstance(rules, dict):
            rules = [rules]

        active_rules = len(rules)

    except Exception:

        active_rules = 0

    return {

        "administrator": administrator,

        "hotspot_ip": HOTSPOT_IP,

        "hotspot_interface": interface,

        "interface_error": interface_error,

        "firewall_available": interface is not None,

        "active_rules": active_rules

    }