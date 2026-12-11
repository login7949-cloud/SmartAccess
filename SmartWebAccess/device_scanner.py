import subprocess
import re
import ipaddress
import time
import os
import json

from concurrent.futures import ThreadPoolExecutor

HOTSPOT_IP = "192.168.137.1"
HOTSPOT_NETWORK = ipaddress.ip_network("192.168.137.0/24")
REFRESH_INTERVAL = 5


def valid_device(ip, mac):

    try:
        address = ipaddress.ip_address(ip)

        if address not in HOTSPOT_NETWORK:
            return False

        if address in (
            HOTSPOT_NETWORK.network_address,
            HOTSPOT_NETWORK.broadcast_address
        ):
            return False

        if ip == HOTSPOT_IP:
            return False

        if not re.fullmatch(
            r"[0-9A-F]{2}(?:-[0-9A-F]{2}){5}",
            mac
        ):
            return False

        if mac == "00-00-00-00-00-00":
            return False

        if int(mac[:2], 16) & 1:
            return False

        return True

    except ValueError:
        return False


def check_device(ip):

    try:
        result = subprocess.run(
            ["ping", "-n", "1", "-w", "1000", ip],
            capture_output=True,
            text=True,
            timeout=4
        )

        return "TTL=" in result.stdout.upper()

    except Exception:
        return False


def get_network_neighbors():

    command = """
    $interface = Get-NetIPAddress `
        -IPAddress '192.168.137.1' `
        -AddressFamily IPv4 `
        -ErrorAction Stop |
        Select-Object -First 1

    Get-NetNeighbor `
        -InterfaceIndex $interface.InterfaceIndex `
        -AddressFamily IPv4 |
        Select-Object IPAddress, LinkLayerAddress,
        @{Name='State';Expression={$_.State.ToString()}} |
        ConvertTo-Json -Compress
    """

    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            command
        ],
        capture_output=True,
        text=True,
        timeout=15
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr or result.stdout
        )

    if not result.stdout.strip():
        return {}

    data = json.loads(result.stdout)

    if isinstance(data, dict):
        data = [data]

    devices = {}

    for item in data:

        ip = item.get("IPAddress", "")
        mac = item.get("LinkLayerAddress", "")
        state = item.get("State", "Unknown")

        mac = mac.upper().replace(":", "-")

        if not valid_device(ip, mac):
            continue

        if state.upper() == "INCOMPLETE":
            continue

        devices[ip] = {
            "ip": ip,
            "mac": mac,
            "state": state.upper()
        }

    return devices


def get_arp_devices():

    result = subprocess.run(
        ["arp", "-a", "-N", HOTSPOT_IP],
        capture_output=True,
        text=True,
        timeout=5
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr or result.stdout
        )

    devices = {}

    pattern = (
        r"(\d+\.\d+\.\d+\.\d+)\s+"
        r"([0-9a-fA-F-]{17})\s+(\w+)"
    )

    for ip, mac, entry_type in re.findall(
        pattern, result.stdout
    ):

        mac = mac.upper()

        if not valid_device(ip, mac):
            continue

        devices[ip] = {
            "ip": ip,
            "mac": mac,
            "state": "UNKNOWN"
        }

    return devices


def scan_devices():

    devices = get_arp_devices()

    neighbors = get_network_neighbors()

    devices.update(neighbors)

    if not devices:
        return []

    device_list = list(devices.values())

    with ThreadPoolExecutor(max_workers=10) as executor:

        results = list(
            executor.map(
                check_device,
                [device["ip"] for device in device_list]
            )
        )

    neighbors = get_network_neighbors()

    for device, responsive in zip(
        device_list, results
    ):

        ip = device["ip"]

        neighbor = neighbors.get(ip, {})

        state = neighbor.get(
            "state", "UNKNOWN"
        )

        same_mac = (
            neighbor.get("mac") == device["mac"]
        )

        if responsive:
            device["status"] = "ONLINE"

        elif state == "REACHABLE" and same_mac:
            device["status"] = "ONLINE"

        else:
            device["status"] = "UNKNOWN"

    return device_list


def display_devices():

    devices = scan_devices()

    os.system("cls")

    print("=" * 75)
    print(" SMART WEB ACCESS MANAGEMENT AND PROTECTION SYSTEM")
    print(" DEVICE SCANNER V4")
    print("=" * 75)

    print(f"Hotspot IP       : {HOTSPOT_IP}")
    print(f"Detected Devices : {len(devices)}")

    print("-" * 75)

    print(
        f"{'No':<5}"
        f"{'IP Address':<20}"
        f"{'MAC Address':<25}"
        f"{'Status'}"
    )

    print("-" * 75)

    for number, device in enumerate(devices, 1):

        print(
            f"{number:<5}"
            f"{device['ip']:<20}"
            f"{device['mac']:<25}"
            f"{device['status']}"
        )

    if not devices:
        print("No devices detected.")

    print("-" * 75)
    print(f"Refreshing every {REFRESH_INTERVAL} seconds...")
    print("Press CTRL + C to stop.")


if __name__ == "__main__":

    try:

        while True:

            display_devices()

            time.sleep(REFRESH_INTERVAL)

    except KeyboardInterrupt:

        print("\nDevice scanner stopped.")

    except Exception as error:

        print(f"\nError: {error}")