"""Regression: SafeSearch answers carry target addresses; UDP-only upstreams work over TCP.

Uses a fake UDP-only upstream on loopback (no real network, no host DNS change).
"""

from __future__ import annotations

import socket
import struct
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.dns_filter import (  # noqa: E402
    LocalDnsFilteringProxy, _address_records, _read_name, _read_tcp_message, _write_tcp_message,
)
from app.schemas.domains import DomainFilterPolicy  # noqa: E402
from app.schemas.safe_search import SafeSearchPolicy  # noqa: E402

CATALOG = Path(__file__).resolve().parents[1] / "catalogs" / "safe_search_policy_strict.json"
ADDRESSES = {
    "forcesafesearch.google.com": "216.239.38.120",
    "restrict.youtube.com": "216.239.38.119",
    "strict.bing.com": "204.79.197.220",
    "allowed-demo.example": "192.0.2.10",
}


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def encode(name: str) -> bytes:
    return b"".join(bytes((len(p),)) + p.encode() for p in name.split(".")) + b"\x00"


def query(name: str, qtype: int = 1, tid: int = 0x4242) -> bytes:
    return struct.pack("!HHHHHH", tid, 0x0100, 1, 0, 0, 0) + encode(name) + struct.pack("!HH", qtype, 1)


def fake_upstream(sock: socket.socket, stop: threading.Event) -> None:
    sock.settimeout(0.2)
    while not stop.is_set():
        try:
            packet, peer = sock.recvfrom(4096)
        except TimeoutError:
            continue
        except OSError:
            return
        name, end = _read_name(packet, 12)
        qtype = struct.unpack("!H", packet[end : end + 2])[0]
        question = packet[12 : end + 4]
        ip = ADDRESSES.get(name.lower())
        if ip is None or qtype != 1:
            reply = struct.pack("!HHHHHH", struct.unpack("!H", packet[:2])[0], 0x8183, 1, 0, 0, 0) + question
        else:
            # Compressed owner name (pointer to the question), as real resolvers send.
            answer = b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 300, 4) + socket.inet_aton(ip)
            reply = struct.pack("!HHHHHH", struct.unpack("!H", packet[:2])[0], 0x8180, 1, 1, 0, 0) + question + answer
        sock.sendto(reply, peer)


def parse_answers(reply: bytes) -> tuple[int, list[tuple[str, int, str]]]:
    rcode = reply[3] & 0x0F
    an_count = struct.unpack("!H", reply[6:8])[0]
    _name, offset = _read_name(reply, 12)
    offset += 4
    out = []
    for _ in range(an_count):
        name, offset = _read_name(reply, offset)
        rtype, _cls, _ttl, length = struct.unpack("!HHIH", reply[offset : offset + 10])
        offset += 10
        if rtype == 5:
            value = _read_name(reply, offset)[0]
        elif rtype == 1:
            value = socket.inet_ntoa(reply[offset : offset + 4])
        else:
            value = reply[offset : offset + length].hex()
        offset += length
        out.append((name, rtype, value))
    return rcode, out


def main() -> None:
    upstream = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    upstream.bind(("127.0.0.1", 0))
    port = upstream.getsockname()[1]  # no TCP listener on this port -> TCP is refused
    stop = threading.Event()
    threading.Thread(target=fake_upstream, args=(upstream, stop), daemon=True).start()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
    proxy = LocalDnsFilteringProxy(
        policy=DomainFilterPolicy(blocked_domains=["blocked-demo.example"]),
        upstream_ip="127.0.0.1", upstream_port=port, bind_port=free_port,
        safe_search_policy=SafeSearchPolicy.model_validate_json(CATALOG.read_text(encoding="utf-8")),
        upstream_timeout=1.0,
    )
    tcp = proxy.tcp_listener()
    for server in (proxy, tcp):
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    host, bind_port = proxy.server_address

    def ask(name: str, *, via_tcp: bool, qtype: int = 1) -> bytes:
        message = query(name, qtype)
        if via_tcp:
            with socket.create_connection((host, bind_port), timeout=3) as sock, sock.makefile("rwb") as stream:
                _write_tcp_message(stream, message)
                return _read_tcp_message(stream)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(3)
            sock.sendto(message, (host, bind_port))
            return sock.recv(4096)

    try:
        cases = [
            ("www.google.com", "forcesafesearch.google.com"),
            ("www.google.com.vn", "forcesafesearch.google.com"),
            ("www.youtube.com", "restrict.youtube.com"),
            ("m.youtube.com", "restrict.youtube.com"),
            ("www.bing.com", "strict.bing.com"),
        ]
        for via_tcp in (False, True):
            label = "TCP" if via_tcp else "UDP"
            for name, target in cases:
                rcode, answers = parse_answers(ask(name, via_tcp=via_tcp))
                check(rcode == 0, f"{label} {name}: rcode {rcode}")
                check(answers[0] == (name, 5, target), f"{label} {name}: first answer {answers[:1]}")
                check((target, 1, ADDRESSES[target]) in answers, f"{label} {name}: target A missing {answers}")
            print(f"SafeSearch {label}: CNAME plus target A record for 5/5 hostnames: PASS")
            rcode, answers = parse_answers(ask("allowed-demo.example", via_tcp=via_tcp))
            check(rcode == 0 and answers == [("allowed-demo.example", 1, "192.0.2.10")], f"{label} allowed: {answers}")
            rcode, answers = parse_answers(ask("www.blocked-demo.example", via_tcp=via_tcp))
            check(rcode == 5 and not answers, f"{label} blocked subdomain not refused")
            print(f"Allowed forwarded and blocked subdomain refused over {label} (UDP-only upstream): PASS")
        rcode, answers = parse_answers(ask("www.google.com", via_tcp=False, qtype=16))
        check(rcode == 0 and answers == [("www.google.com", 5, "forcesafesearch.google.com")], "TXT rewrite should be CNAME only")
        print("Non-address query types keep the CNAME-only rewrite: PASS")

        stop.set()
        upstream.close()
        reply = ask("allowed-demo.example", via_tcp=True)
        rcode, answers = parse_answers(reply)  # parses only if the question section is present
        check(rcode == 2 and not answers and struct.unpack("!H", reply[4:6])[0] == 1, "SERVFAIL lacks question")
        rcode, answers = parse_answers(ask("www.youtube.com", via_tcp=False))
        check(rcode == 0 and answers == [("www.youtube.com", 5, "restrict.youtube.com")], "offline rewrite failed")
        print("Upstream down: SERVFAIL keeps question; SafeSearch falls back to CNAME only: PASS")

        # Compression pointers in upstream CNAME chains are rewritten safely.
        chain = (
            struct.pack("!HHHHHH", 1, 0x8180, 1, 2, 0, 0) + encode("strict.bing.com") + struct.pack("!HH", 1, 1)
            + b"\xc0\x0c" + struct.pack("!HHIH", 5, 1, 60, 10) + b"\x04edge\x03net\x00"
            + b"\xc0\x2d" + struct.pack("!HHIH", 1, 1, 60, 4) + socket.inet_aton("192.0.2.77")
        )
        records = _address_records(chain)
        check(len(records) == 2 and records[0].startswith(encode("strict.bing.com")) and records[1].startswith(encode("edge.net")), "chain decode")
        print("Upstream CNAME chain with compression re-encoded: PASS")
    finally:
        stop.set()
        for server in (proxy, tcp):
            server.shutdown()
            server.server_close()
        upstream.close()
    print("TASK-054 DNS answer regression: PASS (loopback fake upstream; no real DNS changed)")


if __name__ == "__main__":
    main()
