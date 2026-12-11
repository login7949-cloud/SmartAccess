# ============================================================
# SMARTACCESS BANDWIDTH LIMITER TEST
# STAGE 14.17
# ============================================================

import time
import bandwidth_controller as controller


def test(name, result, expected=True):

    passed = result == expected

    print(
        f"[{'PASS' if passed else 'FAIL'}] "
        f"{name} | Result: {result}"
    )

    return passed


def main():

    print("=" * 60)
    print(" SMARTACCESS BANDWIDTH LIMITER TEST")
    print("=" * 60)

    results = []

    controller.token_buckets.clear()

    # TEST 1: UNLIMITED BANDWIDTH

    result = controller.allow_packet(
        1, "download", 10000, 0
    )

    results.append(
        test("Unlimited bandwidth", result)
    )

    # TEST 2: INITIAL BANDWIDTH ALLOCATION

    result = controller.allow_packet(
        2, "download", 60000, 1
    )

    results.append(
        test("Initial token allocation", result)
    )

    # TEST 3: PACKET LIMIT ENFORCEMENT

    result = controller.allow_packet(
        2, "download", 60000, 1
    )

    results.append(
        test("Bandwidth packet restriction", result, False)
    )

    # TEST 4: INDEPENDENT DEVICE BUCKET

    result = controller.allow_packet(
        3, "download", 60000, 1
    )

    results.append(
        test("Independent device bandwidth", result)
    )

    # TEST 5: INDEPENDENT TRAFFIC DIRECTION

    result = controller.allow_packet(
        2, "upload", 60000, 1
    )

    results.append(
        test("Independent upload bandwidth", result)
    )

    # TEST 6: TOKEN REFILL

    controller.token_buckets[(4, "download")] = {
        "tokens": 0,
        "last_update": time.monotonic() - 1,
        "limit": 1
    }

    result = controller.allow_packet(
        4, "download", 10000, 1
    )

    results.append(
        test("Automatic token refill", result)
    )

    print("\n" + "=" * 60)
    print(" BANDWIDTH TEST SUMMARY")
    print("=" * 60)

    print("TOTAL:", len(results))
    print("PASSED:", sum(results))
    print("FAILED:", len(results) - sum(results))

    if all(results):
        print("[READY] Bandwidth limiter logic passed.")
    else:
        print("[WARNING] Check failed bandwidth tests.")

    print("=" * 60)


if __name__ == "__main__":
    main()