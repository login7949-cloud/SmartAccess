# ============================================================
# SMARTACCESS BANDWIDTH & QUOTA CONTROLLER
# STAGE 14.13
# ============================================================

import ctypes
import ipaddress
import threading
import time

import pydivert

from database import get_connection

from bandwidth_manager import (
    init_bandwidth_manager,
    get_bandwidth_map
)

from traffic_monitor import (
    record_traffic,
    start_traffic_monitor,
    get_pending_usage
)


# ============================================================
# CONFIGURATION
# ============================================================

HOTSPOT_IP = "192.168.137.1"

HOTSPOT_NETWORK = ipaddress.ip_network(
    "192.168.137.0/24"
)

CONFIG_REFRESH_INTERVAL = 2

BURST_DURATION = 0.1

MINIMUM_BURST_BYTES = 65535

BYTES_PER_MB = 1_000_000


# ============================================================
# GLOBAL VARIABLES
# ============================================================

config_lock = threading.RLock()

device_configs = {}

quota_usage_state = {}

token_buckets = {}

controller_stop = threading.Event()


# ============================================================
# ADMINISTRATOR CHECK
# ============================================================

def is_admin():

    try:

        return bool(
            ctypes.windll.shell32.IsUserAnAdmin()
        )

    except Exception:

        return False


# ============================================================
# VALIDATE HOTSPOT CLIENT
# ============================================================

def is_hotspot_client(address):

    try:

        ip = ipaddress.ip_address(address)

        return (
            ip in HOTSPOT_NETWORK
            and ip != ipaddress.ip_address(HOTSPOT_IP)
            and ip != HOTSPOT_NETWORK.network_address
            and ip != HOTSPOT_NETWORK.broadcast_address
        )

    except ValueError:

        return False


# ============================================================
# GET QUOTA CONFIGURATION
# ============================================================

def get_quota_map():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                d.id AS device_id,
                d.ip_address,

                COALESCE(b.quota_mb, 0) AS quota_mb,

                COALESCE(b.used_bytes, 0) AS used_bytes,

                COALESCE(q.is_enabled, 1) AS quota_enabled,

                q.last_reset

            FROM devices d

            LEFT JOIN bandwidth_settings b
                ON d.id = b.device_id

            LEFT JOIN quota_settings q
                ON d.id = q.device_id

        """).fetchall()

        result = {}

        for row in rows:

            if not row["ip_address"]:
                continue

            result[row["ip_address"]] = {

                "device_id": row["device_id"],

                "quota_mb": row["quota_mb"],

                "used_bytes": row["used_bytes"],

                "quota_enabled": row["quota_enabled"],

                "last_reset": row["last_reset"]

            }

        return result

    finally:

        conn.close()


# ============================================================
# REFRESH DEVICE CONFIGURATION
# ============================================================

def refresh_configuration():

    global device_configs
    global quota_usage_state

    bandwidth_configs = get_bandwidth_map()

    quota_configs = get_quota_map()

    valid_configs = {}

    new_usage_state = {}

    for address, config in bandwidth_configs.items():

        if not is_hotspot_client(address):
            continue

        device_id = config["device_id"]

        quota = quota_configs.get(address, {})

        merged = config.copy()

        merged.update({

            "quota_mb": quota.get("quota_mb", 0),

            "used_bytes": quota.get("used_bytes", 0),

            "quota_enabled": quota.get(
                "quota_enabled", 1
            ),

            "last_reset": quota.get("last_reset")

        })

        pending = get_pending_usage(device_id)

        database_usage = (
            int(merged["used_bytes"] or 0)
            + pending
        )

        with config_lock:

            previous = quota_usage_state.get(device_id)

            if (
                previous is None
                or previous["last_reset"] != merged["last_reset"]
            ):

                current_usage = database_usage

            else:

                current_usage = max(
                    previous["used_bytes"],
                    database_usage
                )

            new_usage_state[device_id] = {

                "used_bytes": current_usage,

                "last_reset": merged["last_reset"]

            }

        valid_configs[address] = merged

    with config_lock:

        quota_usage_state = new_usage_state

        device_configs = valid_configs


# ============================================================
# CONFIGURATION WORKER
# ============================================================

def configuration_worker():

    print("[CONFIG] Configuration worker started.")

    while not controller_stop.wait(
        CONFIG_REFRESH_INTERVAL
    ):

        try:

            refresh_configuration()

        except Exception as error:

            print("[CONFIG ERROR]", str(error))

    print("[CONFIG] Configuration worker stopped.")


# ============================================================
# GET DEVICE CONFIGURATION
# ============================================================

def get_device_configuration(address):

    with config_lock:

        config = device_configs.get(address)

        if config is not None:
            return config.copy()

        return None


# ============================================================
# IDENTIFY TRAFFIC DIRECTION
# ============================================================

def identify_traffic(packet):

    source = packet.src_addr

    destination = packet.dst_addr

    source_client = is_hotspot_client(source)

    destination_client = is_hotspot_client(destination)

    if source_client and destination_client:

        return None, None

    if source_client:

        return source, "upload"

    if destination_client:

        return destination, "download"

    return None, None


# ============================================================
# TOKEN BUCKET BANDWIDTH LIMITER
# ============================================================

def allow_packet(
    device_id,
    direction,
    packet_size,
    limit_mbps
):

    limit_mbps = float(limit_mbps or 0)

    key = (device_id, direction)

    if limit_mbps <= 0:

        token_buckets.pop(key, None)

        return True

    bytes_per_second = (
        limit_mbps * 1_000_000 / 8
    )

    capacity = max(
        bytes_per_second * BURST_DURATION,
        MINIMUM_BURST_BYTES
    )

    now = time.monotonic()

    bucket = token_buckets.get(key)

    if bucket is None:

        bucket = {

            "tokens": capacity,

            "last_update": now,

            "limit": limit_mbps

        }

        token_buckets[key] = bucket

    if bucket["limit"] != limit_mbps:

        bucket["tokens"] = min(
            bucket["tokens"],
            capacity
        )

        bucket["last_update"] = now

        bucket["limit"] = limit_mbps

    elapsed = now - bucket["last_update"]

    bucket["tokens"] = min(
        capacity,
        bucket["tokens"] + elapsed * bytes_per_second
    )

    bucket["last_update"] = now

    if bucket["tokens"] >= packet_size:

        bucket["tokens"] -= packet_size

        return True

    return False


# ============================================================
# GET CURRENT QUOTA USAGE
# ============================================================

def get_current_quota_usage(device_id):

    with config_lock:

        state = quota_usage_state.get(device_id)

        if state is None:
            return 0

        return state["used_bytes"]


# ============================================================
# INCREMENT QUOTA USAGE
# ============================================================

def increment_quota_usage(device_id, packet_size):

    with config_lock:

        if device_id not in quota_usage_state:

            quota_usage_state[device_id] = {

                "used_bytes": 0,

                "last_reset": None

            }

        quota_usage_state[device_id]["used_bytes"] += (
            packet_size
        )


# ============================================================
# QUOTA ENFORCEMENT
# ============================================================

def allow_quota(config, device_id, packet_size):

    quota_mb = int(
        config.get("quota_mb", 0) or 0
    )

    enabled = int(
        config.get("quota_enabled", 1)
    )

    if not enabled or quota_mb <= 0:

        return True

    quota_bytes = quota_mb * BYTES_PER_MB

    current_usage = get_current_quota_usage(
        device_id
    )

    if current_usage + packet_size > quota_bytes:

        return False

    return True


# ============================================================
# PROCESS NETWORK PACKET
# ============================================================

def process_packet(packet, driver):

    address, direction = identify_traffic(packet)

    if address is None:

        driver.send(packet)

        return

    config = get_device_configuration(address)

    if config is None:

        driver.send(packet)

        return

    device_id = config["device_id"]

    # DEVICE ACCESS CONTROL

    if config.get("access_status", "ALLOWED") != "ALLOWED":

        return

    packet_size = len(packet.raw)

    # QUOTA CONTROL

    if not allow_quota(
        config,
        device_id,
        packet_size
    ):

        return

    # BANDWIDTH CONTROL

    if direction == "download":

        limit = config["download_limit"]

    else:

        limit = config["upload_limit"]

    permitted = allow_packet(
        device_id,
        direction,
        packet_size,
        limit
    )

    if not permitted:

        return

    # FORWARD PERMITTED PACKET

    driver.send(packet)

    # UPDATE QUOTA USAGE

    increment_quota_usage(
        device_id,
        packet_size
    )

    # RECORD TRAFFIC

    record_traffic(
        device_id,
        direction,
        packet_size
    )


# ============================================================
# CLEANUP
# ============================================================

def cleanup_controller(
    traffic_stop=None,
    traffic_thread=None,
    config_thread=None
):

    controller_stop.set()

    if traffic_stop is not None:

        traffic_stop.set()

    if config_thread is not None:

        config_thread.join(timeout=5)

    if traffic_thread is not None:

        traffic_thread.join(timeout=10)

    with config_lock:

        device_configs.clear()

        quota_usage_state.clear()

    token_buckets.clear()

    print("[OK] Controller shutdown completed.")


# ============================================================
# MAIN CONTROLLER
# ============================================================

def main():

    if not is_admin():

        print(
            "[ERROR] Run PowerShell as Administrator."
        )

        return

    print("=" * 60)

    print(" SMARTACCESS BANDWIDTH & QUOTA CONTROLLER")

    print("=" * 60)

    traffic_stop = None

    traffic_thread = None

    config_thread = None

    controller_stop.clear()

    try:

        # INITIALIZE BANDWIDTH DATABASE

        init_bandwidth_manager()

        print("[OK] Bandwidth manager initialized.")

        # LOAD INITIAL CONFIGURATION

        refresh_configuration()

        print("[OK] Device configuration loaded.")

        # START TRAFFIC MONITOR

        traffic_stop, traffic_thread = (
            start_traffic_monitor()
        )

        print("[OK] Traffic monitor initialized.")

        # START CONFIGURATION WORKER

        config_thread = threading.Thread(
            target=configuration_worker,
            daemon=True,
            name="BandwidthConfiguration"
        )

        config_thread.start()

        # WINDIVERT FILTER

        packet_filter = (
            "ip and ("
            "(ip.SrcAddr >= 192.168.137.2 and "
            "ip.SrcAddr <= 192.168.137.254)"
            " or "
            "(ip.DstAddr >= 192.168.137.2 and "
            "ip.DstAddr <= 192.168.137.254)"
            ")"
        )

        # START PACKET INTERCEPTION

        with pydivert.WinDivert(
            packet_filter,
            layer=pydivert.Layer.NETWORK_FORWARD
        ) as driver:

            print("[OK] WinDivert initialized.")

            print("[OK] Bandwidth management active.")

            print("[OK] Quota enforcement active.")

            print("[OK] Device access control active.")

            print("[OK] Traffic monitoring active.")

            print("[OK] Automatic configuration refresh active.")

            print()
            print("Waiting for hotspot traffic...")
            print("Press CTRL+C to stop.")

            for packet in driver:

                if controller_stop.is_set():

                    break

                try:

                    process_packet(
                        packet,
                        driver
                    )

                except Exception as error:

                    print(
                        "[PACKET ERROR]",
                        str(error)
                    )

                    # FAIL-OPEN RECOVERY

                    try:

                        driver.send(packet)

                    except Exception:

                        pass

    except KeyboardInterrupt:

        print("\n[STOP] Controller stopped.")

    except Exception as error:

        print(
            "[CONTROLLER ERROR]",
            str(error)
        )

    finally:

        cleanup_controller(
            traffic_stop,
            traffic_thread,
            config_thread
        )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()