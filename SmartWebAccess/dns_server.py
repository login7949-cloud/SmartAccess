# ============================================================
# SMARTACCESS DNS FILTERING SERVER
# ============================================================

import socket
import time

from dnslib import DNSRecord, RCODE, QTYPE
from dnslib.server import BaseResolver, DNSServer, DNSLogger

from database import (
    get_connection,
    init_database,
    init_stage8_database
)

from domain_filter import (
    evaluate_domain,
    log_domain_activity
)

from device_scanner import HOTSPOT_IP


# ============================================================
# DNS CONFIGURATION
# ============================================================

DNS_HOST = HOTSPOT_IP
DNS_PORT = 5353

UPSTREAM_DNS = "1.1.1.1"
UPSTREAM_PORT = 53

DNS_TIMEOUT = 5


# ============================================================
# FIND DEVICE BY IP ADDRESS
# ============================================================

def find_device(ip_address):

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT id, device_name, role_id
            FROM devices
            WHERE ip_address = ?
        """, (ip_address,)).fetchall()

        if len(rows) != 1:
            return None

        return dict(rows[0])

    finally:
        conn.close()


# ============================================================
# FORWARD DNS REQUEST
# ============================================================

def forward_dns(request):

    response = request.send(
        UPSTREAM_DNS,
        UPSTREAM_PORT,
        tcp=False,
        timeout=DNS_TIMEOUT
    )

    result = DNSRecord.parse(response)

    if result.header.tc:

        response = request.send(
            UPSTREAM_DNS,
            UPSTREAM_PORT,
            tcp=True,
            timeout=DNS_TIMEOUT
        )

        result = DNSRecord.parse(response)

    return result


# ============================================================
# BLOCK DNS REQUEST
# ============================================================

def block_dns(request):

    reply = request.reply()

    reply.header.rcode = RCODE.REFUSED

    return reply


# ============================================================
# DNS RESOLVER
# ============================================================

class SmartAccessResolver(BaseResolver):

    def resolve(self, request, handler):

        client_ip = handler.client_address[0]

        domain = str(
            request.q.qname
        ).rstrip(".").lower()

        query_type = QTYPE[request.q.qtype]

        print(
            f"[REQUEST] {client_ip} | "
            f"{domain} | {query_type}"
        )

        try:

            device = find_device(client_ip)

            # UNKNOWN DEVICE

            if device is None:

                print(
                    f"[BLOCK] {client_ip} | "
                    "Unknown or ambiguous device"
                )

                return block_dns(request)

            device_id = device["id"]

            # EVALUATE DOMAIN

            result = evaluate_domain(
                device_id,
                domain
            )

            action = result["action"]
            reason = result["reason"]

            # BLOCKED DOMAIN

            if not result["allowed"]:

                log_domain_activity(
                    device_id,
                    domain,
                    "BLOCK",
                    reason
                )

                print(
                    f"[BLOCK] {client_ip} | "
                    f"{domain} | {reason}"
                )

                return block_dns(request)

            # ALLOWED OR WARNING DOMAIN

            response = forward_dns(request)

            log_domain_activity(
                device_id,
                domain,
                action,
                reason
            )

            print(
                f"[{action}] {client_ip} | "
                f"{domain} | {reason}"
            )

            return response

        except Exception as error:

            print("[DNS ERROR]", str(error))

            reply = request.reply()

            reply.header.rcode = RCODE.SERVFAIL

            return reply


# ============================================================
# START DNS SERVER
# ============================================================

def start_dns_server():

    resolver = SmartAccessResolver()

    logger = DNSLogger(
        log="-request,-reply,-truncated,-error",
        prefix=False
    )

    udp_server = DNSServer(
        resolver,
        port=DNS_PORT,
        address=DNS_HOST,
        tcp=False,
        logger=logger
    )

    tcp_server = DNSServer(
        resolver,
        port=DNS_PORT,
        address=DNS_HOST,
        tcp=True,
        logger=logger
    )

    udp_server.start_thread()
    tcp_server.start_thread()

    print("=" * 60)
    print(" SMARTACCESS DNS FILTERING SERVER")
    print("=" * 60)

    print(f"DNS Address  : {DNS_HOST}")
    print(f"DNS Port     : {DNS_PORT}")
    print(f"Upstream DNS : {UPSTREAM_DNS}")
    print("Protocol     : UDP / TCP")
    print("Status       : RUNNING")

    print("=" * 60)

    return udp_server, tcp_server


# ============================================================
# APPLICATION START
# ============================================================

if __name__ == "__main__":

    try:

        init_database()
        init_stage8_database()

        udp_server, tcp_server = start_dns_server()

        while True:

            if not udp_server.isAlive():
                raise RuntimeError("UDP DNS server stopped.")

            if not tcp_server.isAlive():
                raise RuntimeError("TCP DNS server stopped.")

            time.sleep(1)

    except KeyboardInterrupt:

        print("\nDNS server stopped.")

    except Exception as error:

        print("\n[SERVER ERROR]", str(error))