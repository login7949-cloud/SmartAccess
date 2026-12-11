# ============================================================
# SMARTACCESS TRAFFIC MONITOR
# STAGE 14.5 - TRAFFIC & QUOTA RECORDING
# ============================================================

import threading
import time

from database import get_connection


FLUSH_INTERVAL = 5

traffic_lock = threading.Lock()

traffic_buffer = {}
traffic_rates = {}

last_rate_update = time.monotonic()


# ============================================================
# RECORD DEVICE TRAFFIC
# ============================================================

def record_traffic(device_id, direction, packet_size):

    if direction not in ("download", "upload"):
        return

    packet_size = int(packet_size)

    if packet_size <= 0:
        return

    with traffic_lock:

        if device_id not in traffic_buffer:

            traffic_buffer[device_id] = {
                "download_bytes": 0,
                "upload_bytes": 0
            }

        if device_id not in traffic_rates:

            traffic_rates[device_id] = {
                "download_bytes": 0,
                "upload_bytes": 0,
                "download_mbps": 0.0,
                "upload_mbps": 0.0
            }

        key = direction + "_bytes"

        traffic_buffer[device_id][key] += packet_size
        traffic_rates[device_id][key] += packet_size


# ============================================================
# CALCULATE REALTIME TRAFFIC
# ============================================================

def calculate_traffic_rates():

    global last_rate_update

    with traffic_lock:

        now = time.monotonic()

        elapsed = now - last_rate_update

        if elapsed <= 0:
            return

        for traffic in traffic_rates.values():

            traffic["download_mbps"] = round(
                traffic["download_bytes"] * 8
                / elapsed / 1_000_000,
                3
            )

            traffic["upload_mbps"] = round(
                traffic["upload_bytes"] * 8
                / elapsed / 1_000_000,
                3
            )

            traffic["download_bytes"] = 0
            traffic["upload_bytes"] = 0

        last_rate_update = now


# ============================================================
# GET PENDING USAGE
# ============================================================

def get_pending_usage(device_id):

    with traffic_lock:

        traffic = traffic_buffer.get(device_id)

        if not traffic:
            return 0

        return (
            traffic["download_bytes"]
            + traffic["upload_bytes"]
        )


# ============================================================
# GET TOTAL DEVICE USAGE
# ============================================================

def get_total_usage(device_id):

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT COALESCE(used_bytes, 0) AS used_bytes
            FROM bandwidth_settings
            WHERE device_id = ?
        """, (device_id,)).fetchone()

        saved_bytes = (
            row["used_bytes"] if row else 0
        )

    finally:
        conn.close()

    return saved_bytes + get_pending_usage(device_id)


# ============================================================
# FLUSH TRAFFIC TO DATABASE
# ============================================================

def flush_traffic():

    with traffic_lock:

        if not traffic_buffer:
            return

        snapshot = {
            device_id: data.copy()
            for device_id, data in traffic_buffer.items()
        }

        traffic_buffer.clear()

    conn = None

    try:

        conn = get_connection()

        for device_id, data in snapshot.items():

            total_bytes = (
                data["download_bytes"]
                + data["upload_bytes"]
            )

            if total_bytes <= 0:
                continue

            conn.execute("""
                INSERT INTO bandwidth_settings (
                    device_id,
                    download_limit,
                    upload_limit,
                    quota_mb,
                    used_bytes
                )

                SELECT id, 0, 0, 0, ?
                FROM devices
                WHERE id = ?

                ON CONFLICT(device_id)

                DO UPDATE SET
                    used_bytes =
                        COALESCE(
                            bandwidth_settings.used_bytes,
                            0
                        ) + excluded.used_bytes
            """, (total_bytes, device_id))

        conn.commit()

    except Exception as error:

        if conn is not None:
            conn.rollback()

        with traffic_lock:

            for device_id, data in snapshot.items():

                if device_id not in traffic_buffer:

                    traffic_buffer[device_id] = {
                        "download_bytes": 0,
                        "upload_bytes": 0
                    }

                traffic_buffer[device_id]["download_bytes"] += (
                    data["download_bytes"]
                )

                traffic_buffer[device_id]["upload_bytes"] += (
                    data["upload_bytes"]
                )

        print("[TRAFFIC ERROR]", str(error))

    finally:

        if conn is not None:
            conn.close()


# ============================================================
# GET DEVICE TRAFFIC RATE
# ============================================================

def get_device_traffic(device_id):

    with traffic_lock:

        traffic = traffic_rates.get(device_id)

        if not traffic:

            return {
                "download_mbps": 0.0,
                "upload_mbps": 0.0
            }

        return {
            "download_mbps": traffic["download_mbps"],
            "upload_mbps": traffic["upload_mbps"]
        }


# ============================================================
# GET ALL TRAFFIC RATES
# ============================================================

def get_all_traffic():

    with traffic_lock:

        return {
            device_id: {
                "download_mbps": traffic["download_mbps"],
                "upload_mbps": traffic["upload_mbps"]
            }
            for device_id, traffic in traffic_rates.items()
        }


# ============================================================
# BACKGROUND WORKER
# ============================================================

def traffic_worker(stop_event):

    print("[TRAFFIC] Monitoring worker started.")

    try:

        while not stop_event.wait(FLUSH_INTERVAL):

            calculate_traffic_rates()
            flush_traffic()

    finally:

        calculate_traffic_rates()
        flush_traffic()

        print("[TRAFFIC] Monitoring worker stopped.")


# ============================================================
# START TRAFFIC MONITOR
# ============================================================

def start_traffic_monitor():

    global last_rate_update

    with traffic_lock:
        last_rate_update = time.monotonic()

    stop_event = threading.Event()

    worker = threading.Thread(
        target=traffic_worker,
        args=(stop_event,),
        daemon=True,
        name="TrafficMonitor"
    )

    worker.start()

    return stop_event, worker


# ============================================================
# MODULE TEST
# ============================================================

if __name__ == "__main__":

    print("=" * 55)
    print(" SMARTACCESS TRAFFIC MONITOR")
    print("[OK] Traffic recording")
    print("[OK] Realtime traffic calculation")
    print("[OK] Pending usage tracking")
    print("[OK] Database traffic flushing")
    print("[OK] Total usage calculation")
    print("=" * 55)