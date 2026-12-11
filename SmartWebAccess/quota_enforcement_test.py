# ============================================================
# SMARTACCESS QUOTA ENFORCEMENT TEST
# STAGE 14.16
# ============================================================

import bandwidth_controller as controller


def run_test(name, used, packet, quota, expected):

    controller.quota_usage_state[1] = {
        "used_bytes": used,
        "last_reset": None
    }

    config = {
        "quota_mb": quota,
        "quota_enabled": 1
    }

    result = controller.allow_quota(
        config,
        1,
        packet
    )

    passed = result == expected

    print(
        f"[{'PASS' if passed else 'FAIL'}] "
        f"{name} | Result: {result}"
    )

    return passed


def main():

    print("=" * 60)
    print(" SMARTACCESS QUOTA ENFORCEMENT TEST")
    print("=" * 60)

    results = []

    results.append(
        run_test(
            "Usage below quota",
            500000,
            100000,
            1,
            True
        )
    )

    results.append(
        run_test(
            "Usage reaches exact quota",
            900000,
            100000,
            1,
            True
        )
    )

    results.append(
        run_test(
            "Usage exceeds quota",
            950000,
            100000,
            1,
            False
        )
    )

    results.append(
        run_test(
            "Usage already exceeded",
            1000000,
            1,
            1,
            False
        )
    )

    controller.quota_usage_state[1] = {
        "used_bytes": 1000000,
        "last_reset": None
    }

    unlimited = controller.allow_quota(
        {
            "quota_mb": 0,
            "quota_enabled": 1
        },
        1,
        100000
    )

    results.append(unlimited)

    print(
        f"[{'PASS' if unlimited else 'FAIL'}] "
        "Unlimited quota"
    )

    disabled = controller.allow_quota(
        {
            "quota_mb": 1,
            "quota_enabled": 0
        },
        1,
        100000
    )

    results.append(disabled)

    print(
        f"[{'PASS' if disabled else 'FAIL'}] "
        "Disabled quota"
    )

    print("\n" + "=" * 60)

    print("QUOTA ENFORCEMENT SUMMARY")

    print("TOTAL:", len(results))
    print("PASSED:", sum(results))
    print("FAILED:", len(results) - sum(results))

    if all(results):
        print("[READY] All quota logic tests passed.")
    else:
        print("[WARNING] Quota logic needs correction.")

    print("=" * 60)


if __name__ == "__main__":
    main()