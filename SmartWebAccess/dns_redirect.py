# ============================================================
# SMARTACCESS DNS FILTERING
# FULL BLOCK MODE
# ============================================================

import ctypes
import ipaddress
import threading

import pydivert

from dnslib import DNSRecord, RCODE

from database import get_connection

from domain_filter import (
    evaluate_domain,
    log_domain_activity
)

from violation_manager import (
    init_violation_manager,
    register_violation,
    recover_suspended_devices
)

HOTSPOT_IP = "192.168.137.1"

HOTSPOT_NETWORK = ipaddress.ip_network(
    "192.168.137.0/24"
)

RECOVERY_INTERVAL = 5


# ============================================================
# ADMIN CHECK
# ============================================================

def is_admin():

    try:
        return bool(
            ctypes.windll.shell32.IsUserAnAdmin()
        )
    except Exception:
        return False


# ============================================================
# DEVICE LOOKUP
# ============================================================

def find_device(ip):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT id
            FROM devices
            WHERE ip_address = ?
        """, (ip,)).fetchall()

        if len(rows) == 1:
            return rows[0]["id"]

        return None

    finally:
        conn.close()


# ============================================================
# RECOVERY WORKER
# ============================================================

def recovery_worker(stop_event):

    while not stop_event.wait(RECOVERY_INTERVAL):

        try:
            recover_suspended_devices()

        except Exception as error:
            print("[RECOVERY ERROR]", error)


# ============================================================
# SEND NXDOMAIN BLOCK RESPONSE
# ============================================================

def send_block_response(request, packet, driver):

    response = request.reply()

    response.header.rcode = RCODE.NXDOMAIN

    # Preserve original packet addressing.
    packet.payload = response.pack()

    driver.send(
        packet,
        recalculate_checksum=True
    )


# ============================================================
# PROCESS DNS PACKET
# ============================================================

def process_packet(packet, driver):

    try:

        client_ip = packet.src_addr

        ip = ipaddress.ip_address(client_ip)

        if (
            ip not in HOTSPOT_NETWORK
            or client_ip == HOTSPOT_IP
        ):
            driver.send(packet)
            return

        try:
            request = DNSRecord.parse(packet.payload)
        except Exception:
            driver.send(packet)
            return

        if request.header.qr or not request.questions:
            driver.send(packet)
            return

        domain = str(
            request.q.qname
        ).lower().rstrip(".")

        device_id = find_device(client_ip)

        if device_id is None:
            driver.send(packet)
            return

        # ==================================
        # EVALUATE ACCESS POLICY
        # ==================================

        result = evaluate_domain(
            device_id,
            domain
        )

        action = result["action"]
        category = result.get("category", "Other")
        role = result.get("role", "Unknown")
        reason = result.get(
            "reason",
            "Network access policy"
        )

        # ==================================
        # ACTIVITY LOGGING
        # ==================================

        try:

            log_domain_activity(
                device_id,
                domain,
                action,
                reason
            )

        except Exception as error:

            print("[LOG ERROR]", error)

        # ==================================
        # ALLOW
        # ==================================

        if result["allowed"]:

            print(
                f"[ALLOW] {client_ip} | "
                f"{role} | {category} | {domain}"
            )

            driver.send(packet)
            return

        # ==================================
        # BLOCK
        # ==================================

        print(
            f"[BLOCK] {client_ip} | "
            f"{role} | {category} | {domain}"
        )

        send_block_response(
            request,
            packet,
            driver
        )

        # ==================================
        # MALICIOUS VIOLATION
        # ==================================

        if str(category).lower() == "malicious":

            try:

                violation = register_violation(
                    device_id,
                    domain
                )

                if not violation:
                    return

                if violation.get("duplicate"):
                    return

                print(
                    "[SECURITY VIOLATION]",
                    violation
                )

            except Exception as error:

                print(
                    "[VIOLATION ERROR]",
                    error
                )

    except Exception as error:

        print("[DNS PROCESS ERROR]", error)

        # Fail open on unexpected processing errors.
        try:
            driver.send(packet)
        except Exception:
            pass


# ============================================================
# MAIN
# ============================================================

def main():

    if not is_admin():

        print(
            "[ERROR] Run PowerShell as Administrator."
        )
        return

    init_violation_manager()

    stop_event = threading.Event()

    recovery_thread = threading.Thread(
        target=recovery_worker,
        args=(stop_event,),
        daemon=True
    )

    recovery_thread.start()

    packet_filter = (
        "inbound and ip and udp "
        "and udp.DstPort == 53 "
        "and ip.DstAddr == 192.168.137.1 "
        "and ip.SrcAddr >= 192.168.137.2 "
        "and ip.SrcAddr <= 192.168.137.254"
    )

    print("=" * 55)
    print(" SMARTACCESS DNS FULL BLOCK")
    print("=" * 55)

    print("[ACTIVE] ALLOW = Normal access")
    print("[ACTIVE] BLOCK = NXDOMAIN")
    print("[ACTIVE] No DNS redirect")
    print("[ACTIVE] Violation Manager")
    print("[ACTIVE] Automatic recovery")

    try:

        with pydivert.WinDivert(
            packet_filter
        ) as driver:

            print("[OK] DNS filtering active.")

            for packet in driver:

                process_packet(
                    packet,
                    driver
                )

    except KeyboardInterrupt:

        print("[STOP] DNS filtering stopped.")

    except Exception as error:

        print("[FATAL]", error)

    finally:

        stop_event.set()
        recovery_thread.join(timeout=5)


if __name__ == "__main__":
    main()