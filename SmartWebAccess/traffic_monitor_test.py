# ============================================================
# SMARTACCESS TRAFFIC MONITOR TEST
# STAGE 14.18
# ============================================================

import traffic_monitor as monitor


TEST_DEVICE = -999999


def run_test(name, condition):

    print(
        f"[{'PASS' if condition else 'FAIL'}] {name}"
    )

    return condition


def main():

    print("=" * 60)
    print(" SMARTACCESS TRAFFIC MONITOR TEST")
    print("=" * 60)

    results = []

    # CLEAN TEST DATA

    with monitor.traffic_lock:

        monitor.traffic_buffer.pop(TEST_DEVICE, None)
        monitor.traffic_rates.pop(TEST_DEVICE, None)

    # TEST 1: DOWNLOAD RECORDING

    monitor.record_traffic(
        TEST_DEVICE,
        "download",
        500000
    )

    results.append(
        run_test(
            "Download traffic recording",
            monitor.get_pending_usage(TEST_DEVICE) == 500000
        )
    )

    # TEST 2: UPLOAD RECORDING

    monitor.record_traffic(
        TEST_DEVICE,
        "upload",
        300000
    )

    results.append(
        run_test(
            "Upload traffic recording",
            monitor.get_pending_usage(TEST_DEVICE) == 800000
        )
    )

    # TEST 3: TOTAL TRAFFIC

    results.append(
        run_test(
            "Combined traffic calculation",
            monitor.get_pending_usage(TEST_DEVICE) == 800000
        )
    )

    # TEST 4: INVALID DIRECTION

    monitor.record_traffic(
        TEST_DEVICE,
        "invalid",
        100000
    )

    results.append(
        run_test(
            "Invalid direction rejection",
            monitor.get_pending_usage(TEST_DEVICE) == 800000
        )
    )

    # TEST 5: ZERO BYTE REJECTION

    monitor.record_traffic(
        TEST_DEVICE,
        "download",
        0
    )

    results.append(
        run_test(
            "Zero byte rejection",
            monitor.get_pending_usage(TEST_DEVICE) == 800000
        )
    )

    # TEST 6: NEGATIVE BYTE REJECTION

    monitor.record_traffic(
        TEST_DEVICE,
        "upload",
        -100
    )

    results.append(
        run_test(
            "Negative byte rejection",
            monitor.get_pending_usage(TEST_DEVICE) == 800000
        )
    )

    # CLEANUP TEST DATA

    with monitor.traffic_lock:

        monitor.traffic_buffer.pop(TEST_DEVICE, None)
        monitor.traffic_rates.pop(TEST_DEVICE, None)

    print("\n" + "=" * 60)
    print(" TRAFFIC MONITOR TEST SUMMARY")
    print("=" * 60)

    print("TOTAL:", len(results))
    print("PASSED:", sum(results))
    print("FAILED:", len(results) - sum(results))

    if all(results):

        print("[READY] Traffic recording tests passed.")

    else:

        print("[WARNING] Traffic monitor needs correction.")

    print("=" * 60)


if __name__ == "__main__":

    main()