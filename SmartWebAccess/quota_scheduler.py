# ============================================================
# SMARTACCESS AUTOMATIC QUOTA RESET SCHEDULER
# STAGE 14.6
# ============================================================

import threading
import time

from datetime import datetime, timedelta

from database import get_connection


CHECK_INTERVAL = 60

scheduler_stop = threading.Event()


# ============================================================
# CHECK RESET PERIOD
# ============================================================

def get_reset_time(last_reset, period):

    if not last_reset:
        return True

    try:

        last = datetime.fromisoformat(last_reset)

    except (ValueError, TypeError):

        return True

    now = datetime.now()

    if period == "DAILY":

        return now >= last + timedelta(days=1)

    if period == "WEEKLY":

        return now >= last + timedelta(days=7)

    if period == "MONTHLY":

        next_month = last.replace(day=1)

        if last.month == 12:
            next_month = next_month.replace(
                year=last.year + 1,
                month=1
            )
        else:
            next_month = next_month.replace(
                month=last.month + 1
            )

        import calendar

        day = min(
            last.day,
            calendar.monthrange(
                next_month.year,
                next_month.month
            )[1]
        )

        next_month = next_month.replace(day=day)

        return now >= next_month

    return False


# ============================================================
# PROCESS AUTOMATIC RESETS
# ============================================================

def process_quota_resets():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                q.device_id,
                q.reset_period,
                q.last_reset,
                b.quota_mb,
                b.used_bytes

            FROM quota_settings q

            JOIN bandwidth_settings b
                ON q.device_id = b.device_id

            WHERE q.is_enabled = 1
              AND q.reset_period != 'NEVER'
              AND b.quota_mb > 0

        """).fetchall()

        reset_devices = []

        for row in rows:

            if not get_reset_time(
                row["last_reset"],
                row["reset_period"]
            ):
                continue

            reset_devices.append({
                "device_id": row["device_id"],
                "quota_mb": row["quota_mb"],
                "used_bytes": row["used_bytes"]
            })

        for device in reset_devices:

            conn.execute("""
                INSERT INTO quota_history (
                    device_id,
                    quota_mb,
                    used_bytes,
                    action
                )
                VALUES (?, ?, ?, 'AUTOMATIC_RESET')
            """, (
                device["device_id"],
                device["quota_mb"],
                device["used_bytes"]
            ))

            conn.execute("""
                UPDATE bandwidth_settings
                SET used_bytes = 0
                WHERE device_id = ?
            """, (device["device_id"],))

            conn.execute("""
                UPDATE quota_settings
                SET
                    last_reset = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE device_id = ?
            """, (device["device_id"],))

        conn.commit()

        if reset_devices:

            print(
                "[QUOTA RESET] Automatically reset",
                len(reset_devices),
                "devices."
            )

        return len(reset_devices)

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ============================================================
# BACKGROUND SCHEDULER
# ============================================================

def scheduler_worker():

    print("[QUOTA] Automatic reset scheduler started.")

    while not scheduler_stop.is_set():

        try:

            process_quota_resets()

        except Exception as error:

            print("[QUOTA SCHEDULER ERROR]", str(error))

        scheduler_stop.wait(CHECK_INTERVAL)

    print("[QUOTA] Scheduler stopped.")


# ============================================================
# START SCHEDULER
# ============================================================

def start_quota_scheduler():

    scheduler_stop.clear()

    worker = threading.Thread(
        target=scheduler_worker,
        daemon=True,
        name="QuotaResetScheduler"
    )

    worker.start()

    return scheduler_stop, worker


# ============================================================
# MODULE TEST
# ============================================================

if __name__ == "__main__":

    print("=" * 55)
    print(" SMARTACCESS QUOTA RESET SCHEDULER")
    print("=" * 55)

    try:

        count = process_quota_resets()

        print("[SUCCESS] Reset check completed.")
        print("[SUCCESS] Devices reset:", count)

    except Exception as error:

        print("[ERROR]", str(error))