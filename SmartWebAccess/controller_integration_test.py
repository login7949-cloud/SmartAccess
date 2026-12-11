# ============================================================
# SMARTACCESS CONTROLLER INTEGRATION TEST
# STAGE 14.19
# ============================================================

import bandwidth_controller as controller


REQUIRED_FIELDS = [
    "device_id",
    "download_limit",
    "upload_limit",
    "access_status",
    "quota_mb",
    "used_bytes",
    "quota_enabled",
    "last_reset"
]


def report(name, success, detail=""):

    print(
        f"[{'PASS' if success else 'FAIL'}] "
        f"{name} {detail}"
    )

    return success


def main():

    results = []

    print("=" * 60)
    print(" SMARTACCESS CONTROLLER INTEGRATION TEST")
    print("=" * 60)

    # TEST 1: REFRESH CONFIGURATION

    try:

        controller.refresh_configuration()

        results.append(
            report(
                "Configuration refresh",
                True
            )
        )

    except Exception as error:

        results.append(
            report(
                "Configuration refresh",
                False,
                str(error)
            )
        )

        print("[STOP] Configuration loading failed.")
        return

    # GET LOADED CONFIGURATION

    with controller.config_lock:

        configs = {
            address: config.copy()
            for address, config
            in controller.device_configs.items()
        }

    # TEST 2: DEVICE CONFIGURATION EXISTS

    results.append(
        report(
            "Hotspot device configuration",
            len(configs) > 0,
            f"Devices: {len(configs)}"
        )
    )

    # TEST 3: VALID HOTSPOT IP

    valid_ips = all(
        controller.is_hotspot_client(address)
        for address in configs
    )

    results.append(
        report(
            "Hotspot IP validation",
            valid_ips
        )
    )

    # TEST 4: REQUIRED CONFIGURATION FIELDS

    missing_fields = []

    for address, config in configs.items():

        for field in REQUIRED_FIELDS:

            if field not in config:

                missing_fields.append(
                    f"{address}: {field}"
                )

    results.append(
        report(
            "Configuration field integrity",
            len(missing_fields) == 0,
            f"Missing: {len(missing_fields)}"
        )
    )

    # TEST 5: UNIQUE DEVICE IDS

    device_ids = [
        config["device_id"]
        for config in configs.values()
    ]

    unique_ids = len(device_ids) == len(set(device_ids))

    results.append(
        report(
            "Unique device identification",
            unique_ids
        )
    )

    # TEST 6: QUOTA CONFIGURATION

    valid_quota = all(

        isinstance(config["quota_mb"], (int, float))
        and config["quota_mb"] >= 0
        and isinstance(config["used_bytes"], (int, float))
        and config["used_bytes"] >= 0
        and config["quota_enabled"] in (0, 1)

        for config in configs.values()
    )

    results.append(
        report(
            "Quota configuration integration",
            valid_quota
        )
    )

    # TEST 7: BANDWIDTH CONFIGURATION

    valid_bandwidth = all(

        config["download_limit"] >= 0
        and config["upload_limit"] >= 0

        for config in configs.values()
    )

    results.append(
        report(
            "Bandwidth configuration integration",
            valid_bandwidth
        )
    )

    # TEST 8: DEVICE ACCESS CONFIGURATION

    valid_access = all(

        config["access_status"] in [
            "ALLOWED",
            "DENIED",
            "PENDING",
            "SUSPENDED"
        ]

        for config in configs.values()
    )

    results.append(
        report(
            "Device access integration",
            valid_access
        )
    )

    # DEVICE DETAILS

    print("\nDEVICE CONFIGURATION DETAILS")

    for address, config in configs.items():

        print("-" * 45)

        print("IP:", address)

        print("Device ID:", config["device_id"])

        print(
            "Download:",
            config["download_limit"],
            "Mbps"
        )

        print(
            "Upload:",
            config["upload_limit"],
            "Mbps"
        )

        print(
            "Quota:",
            config["quota_mb"],
            "MB"
        )

        print(
            "Usage:",
            config["used_bytes"],
            "Bytes"
        )

        print(
            "Quota Enabled:",
            config["quota_enabled"]
        )

        print(
            "Access:",
            config["access_status"]
        )

    # FINAL SUMMARY

    passed = sum(results)
    failed = len(results) - passed

    print("\n" + "=" * 60)

    print("CONTROLLER INTEGRATION SUMMARY")

    print("TOTAL:", len(results))
    print("PASSED:", passed)
    print("FAILED:", failed)

    if failed == 0:

        print("[READY] Controller configuration validated.")

    else:

        print("[WARNING] Integration requires correction.")

    print("=" * 60)


if __name__ == "__main__":

    main()