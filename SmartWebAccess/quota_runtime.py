# ============================================================
# SMARTACCESS QUOTA RUNTIME
# STAGE 14.8
# ============================================================

import threading

from quota_scheduler import (
    process_quota_resets
)


# ============================================================
# GLOBAL STATE
# ============================================================

quota_runtime_stop = threading.Event()
quota_runtime_thread = None


# ============================================================
# SCHEDULER WORKER
# ============================================================

def quota_runtime_worker():

    print("[QUOTA] Runtime started.")

    while not quota_runtime_stop.is_set():

        try:

            count = process_quota_resets()

            if count:
                print(
                    f"[QUOTA] {count} device(s) reset."
                )

        except Exception as error:

            print(
                "[QUOTA ERROR]",
                str(error)
            )

        quota_runtime_stop.wait(60)

    print("[QUOTA] Runtime stopped.")


# ============================================================
# START RUNTIME
# ============================================================

def start_quota_runtime():

    global quota_runtime_thread

    if (
        quota_runtime_thread is not None
        and quota_runtime_thread.is_alive()
    ):
        return False

    quota_runtime_stop.clear()

    quota_runtime_thread = threading.Thread(
        target=quota_runtime_worker,
        daemon=True,
        name="SmartAccessQuotaRuntime"
    )

    quota_runtime_thread.start()

    return True


# ============================================================
# STOP RUNTIME
# ============================================================

def stop_quota_runtime():

    quota_runtime_stop.set()

    if quota_runtime_thread is not None:

        quota_runtime_thread.join(timeout=5)

    return True


# ============================================================
# MODULE TEST
# ============================================================

if __name__ == "__main__":

    try:

        start_quota_runtime()

        print("[OK] Quota runtime active.")

        quota_runtime_thread.join()

    except KeyboardInterrupt:

        stop_quota_runtime()

        print("[STOP] Quota runtime stopped.")