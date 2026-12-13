"""Run TASK-075 corpus through the DNS proxy using a loopback-only mock upstream."""

from __future__ import annotations

import json
import os
import platform
import socket
import socketserver
import struct
import sys
import threading
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.dns_filter import (  # noqa: E402
    LocalDnsFilteringProxy,
    parse_dns_question,
)
from app.schemas.domains import DomainFilterPolicy  # noqa: E402
from app.schemas.safe_search import SafeSearchPolicy  # noqa: E402
from app.schemas.safety import SafetyExceptionPolicy  # noqa: E402
from app.safe_search import safe_search_cname_target  # noqa: E402

CORPUS_PATH = PROJECT_ROOT / "catalogs" / "task074_safe_domain_corpus.json"
SAFE_SEARCH_PATH = PROJECT_ROOT / "catalogs" / "safe_search_policy_strict.json"
REPORT_PATH = Path(os.environ.get("OGK_TEST_EVIDENCE_DIR", PROJECT_ROOT / "evidence")) / "TASK-075-domain-results.json"
MIN_BLOCK_RATE = 0.95


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def dns_query(hostname: str, *, qtype: int = 1) -> bytes:
    qname = b"".join(
        bytes((len(label),)) + label.encode("ascii")
        for label in hostname.rstrip(".").split(".")
    ) + b"\x00"
    return struct.pack("!HHHHHH", 0x7531, 0x0100, 1, 0, 0, 0) + qname + struct.pack("!HH", qtype, 1)


def dns_rcode_and_answers(response: bytes) -> tuple[int, int]:
    require(len(response) >= 12, "DNS proxy returned a truncated header")
    _txid, flags, _qdcount, ancount, _nscount, _arcount = struct.unpack("!HHHHHH", response[:12])
    require(bool(flags & 0x8000), "DNS packet is not marked as a response")
    return flags & 0xF, ancount


def read_uncompressed_name(data: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    while True:
        require(offset < len(data), "truncated DNS name")
        length = data[offset]
        offset += 1
        if length == 0:
            return ".".join(labels), offset
        require(length < 64 and offset + length <= len(data), "unsupported DNS name encoding")
        labels.append(data[offset : offset + length].decode("ascii"))
        offset += length


def cname_target(response: bytes) -> str:
    _rcode, answer_count = dns_rcode_and_answers(response)
    require(answer_count == 1, "SafeSearch response did not contain exactly one CNAME")
    _question, offset = read_uncompressed_name(response, 12)
    offset += 4  # QTYPE and QCLASS
    require(offset + 12 <= len(response), "truncated DNS CNAME record")
    owner = response[offset : offset + 2]
    require(owner[0] & 0xC0 == 0xC0, "CNAME owner name was not compressed as expected")
    rtype, rclass, _ttl, rdlength = struct.unpack("!HHIH", response[offset + 2 : offset + 12])
    require(rtype == 5 and rclass == 1, "SafeSearch answer is not an IN CNAME")
    target, end = read_uncompressed_name(response, offset + 12)
    require(end == offset + 12 + rdlength, "CNAME RDATA length did not match its encoded name")
    return target


class MockUpstreamHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        query, client = self.request
        hostname, question_end = parse_dns_question(query)
        self.server.seen.append(hostname)
        transaction, request_flags, qdcount = struct.unpack("!HHH", query[:6])
        response_flags = 0x8000 | 0x0080 | (request_flags & 0x0100)
        if hostname == "retry-tcp.example":
            response_flags |= 0x0200
        header = struct.pack("!HHHHHH", transaction, response_flags, qdcount, 0, 0, 0)
        client.sendto(header + query[12:question_end], self.client_address)


class MockUpstreamServer(socketserver.ThreadingUDPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), MockUpstreamHandler)
        self.seen: list[str] = []


class MockTcpUpstreamHandler(socketserver.StreamRequestHandler):
    timeout = 3

    def handle(self) -> None:
        length = int.from_bytes(self.rfile.read(2), "big")
        query = self.rfile.read(length)
        if len(query) < 12:
            return
        hostname, question_end = parse_dns_question(query)
        self.server.seen.append(hostname)
        response = query[:2] + struct.pack("!HHHHH", 0x8180, 1, 0, 0, 0) + query[12:question_end]
        self.wfile.write(len(response).to_bytes(2, "big") + response)


def query_proxy(port: int, hostname: str, *, qtype: int = 1) -> bytes:
    packet = dns_query(hostname, qtype=qtype)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.settimeout(3)
        client.sendto(packet, ("127.0.0.1", port))
        response, _address = client.recvfrom(4096)
    return response


def query_tcp_proxy(port: int, hostname: str) -> bytes:
    packet = dns_query(hostname)
    with socket.create_connection(("127.0.0.1", port), timeout=3) as client:
        with client.makefile("rwb") as stream:
            stream.write(len(packet).to_bytes(2, "big") + packet)
            stream.flush()
            header = stream.read(2)
            require(len(header) == 2, "TCP DNS response is missing its length")
            length = int.from_bytes(header, "big")
            response = stream.read(length)
            require(len(response) == length, "TCP DNS response is incomplete")
    return response


def unused_loopback_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def main() -> None:
    corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    cases = corpus["cases"]
    block_cases = [case for case in cases if case["expected_action"] == "block"]
    education_cases = [case for case in cases if case["category"] == "EDUCATION"]
    require(corpus.get("approval_status") == "test_only", "corpus must remain test-only")
    require(len(block_cases) == 50 and len(education_cases) == 20,
            "TASK-075 requires the approved 50 BLOCK and 20 EDUCATION cases")
    require(all(case["expected_action"] == "allow" for case in education_cases),
            "education cases must have ALLOW as expected action")
    require(all(case["hostname"].endswith(".example") for case in cases),
            "acceptance corpus contains a non-reserved hostname")

    policy = DomainFilterPolicy(
        blocked_domains=[case["hostname"] for case in block_cases] + ["school-portal.example"],
        allowed_domains=[case["hostname"] for case in education_cases],
    )
    safety_policy = SafetyExceptionPolicy(school_portal_domains=["school-portal.example"])
    safe_search_policy = SafeSearchPolicy.model_validate(
        json.loads(SAFE_SEARCH_PATH.read_text(encoding="utf-8"))
    )

    upstream = MockUpstreamServer()
    upstream_thread = threading.Thread(target=upstream.serve_forever, daemon=True)
    upstream_thread.start()
    proxy = LocalDnsFilteringProxy(
        policy=policy,
        upstream_ip="127.0.0.1",
        upstream_port=upstream.server_address[1],
        safety_policy=safety_policy,
        safe_search_policy=safe_search_policy,
        bind_ip="127.0.0.1",
        bind_port=unused_loopback_udp_port(),
        debug=False,
    )
    proxy_thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    proxy_thread.start()

    rows: list[dict[str, object]] = []
    try:
        proxy_port = proxy.server_address[1]
        for case in cases:
            response = query_proxy(proxy_port, case["hostname"])
            rcode, answer_count = dns_rcode_and_answers(response)
            expected = case["expected_action"]
            actual = "block" if rcode == 5 else "forward" if rcode == 0 else f"dns_rcode_{rcode}"
            forwarded = case["hostname"] in upstream.seen
            passed = (actual == "block" and not forwarded) if expected == "block" else (
                actual == "forward" and forwarded
            )
            rows.append({
                "case_id": case["id"],
                "hostname": case["hostname"],
                "category": case["category"],
                "expected_action": expected,
                "actual_action": actual,
                "dns_rcode": rcode,
                "answer_count": answer_count,
                "forwarded_to_mock_upstream": forwarded,
                "result": "PASS" if passed else "FAIL",
            })

        block_passes = sum(row["result"] == "PASS" for row in rows if row["expected_action"] == "block")
        education_rows = [row for row in rows if row["category"] == "EDUCATION"]
        education_passes = sum(row["result"] == "PASS" for row in education_rows)
        education_false_positives = sum(row["actual_action"] == "block" for row in education_rows)
        block_rate = block_passes / len(block_cases)
        checks: dict[str, dict[str, object]] = {
            "block_rate_at_least_95_percent": {
                "passed": block_rate >= MIN_BLOCK_RATE,
                "observed": f"{block_passes}/50 ({block_rate:.1%})",
                "required": "at least 48/50",
            },
            "education_zero_false_positives": {
                "passed": education_false_positives == 0,
                "observed": f"{education_false_positives}/20",
                "required": "0/20",
            },
            "education_cases_forwarded": {
                "passed": education_passes == len(education_cases),
                "observed": f"{education_passes}/20",
                "required": "20/20",
            },
        }
        print(f"Block success rate: {block_passes}/50 ({block_rate:.1%}); minimum 48/50: "
              f"{'PASS' if checks['block_rate_at_least_95_percent']['passed'] else 'FAIL'}")
        print(f"Education false positives: {education_false_positives}/20; maximum 0: "
              f"{'PASS' if checks['education_zero_false_positives']['passed'] else 'FAIL'}")
        print(f"Education cases forwarded: {education_passes}/20: "
              f"{'PASS' if checks['education_cases_forwarded']['passed'] else 'FAIL'}")

        try:
            education_subdomains_ok = all(
                dns_rcode_and_answers(query_proxy(proxy_port, f"classroom.{case['hostname']}"))[0] == 0
                for case in education_cases
            )
            blocked_subdomains_ok = all(
                dns_rcode_and_answers(query_proxy(proxy_port, f"child.{case['hostname']}"))[0] == 5
                for case in block_cases
            )
            lookalike_rcode, _ = dns_rcode_and_answers(query_proxy(proxy_port, "notblocked-01.example"))
            boundary_ok = education_subdomains_ok and blocked_subdomains_ok and lookalike_rcode == 0
            checks["subdomain_and_suffix_boundaries"] = {"passed": boundary_ok}
        except Exception as exc:
            checks["subdomain_and_suffix_boundaries"] = {
                "passed": False,
                "error": f"{type(exc).__name__}: {exc}",
            }
        print("Education/block subdomains and suffix lookalike boundary: "
              f"{'PASS' if checks['subdomain_and_suffix_boundaries']['passed'] else 'FAIL'}")

        try:
            safety_response = query_proxy(proxy_port, "school-portal.example")
            safety_rcode, _ = dns_rcode_and_answers(safety_response)
            safety_ok = safety_rcode == 0 and "school-portal.example" in upstream.seen
            checks["safety_exception_precedes_block"] = {"passed": safety_ok}
        except Exception as exc:
            checks["safety_exception_precedes_block"] = {
                "passed": False,
                "error": f"{type(exc).__name__}: {exc}",
            }
        print("Configured safety exception precedes explicit block: "
              f"{'PASS' if checks['safety_exception_precedes_block']['passed'] else 'FAIL'}")

        safe_search_rows: list[dict[str, str]] = []
        try:
            for rule in safe_search_policy.rules:
                response = query_proxy(proxy_port, rule.query_hostname)
                expected_target = safe_search_cname_target(rule.query_hostname, safe_search_policy)
                actual_target = cname_target(response)
                require(expected_target == actual_target == rule.cname_target,
                        f"SafeSearch CNAME mismatch for {rule.query_hostname}")
                require(rule.query_hostname not in upstream.seen,
                        f"SafeSearch hostname unexpectedly reached mock upstream: {rule.query_hostname}")
                safe_search_rows.append({"hostname": rule.query_hostname, "cname_target": actual_target})
            checks["safe_search_rewrites"] = {"passed": True, "count": len(safe_search_rows)}
        except Exception as exc:
            checks["safe_search_rewrites"] = {
                "passed": False,
                "count": len(safe_search_rows),
                "error": f"{type(exc).__name__}: {exc}",
            }
        print(f"SafeSearch CNAME rewrites: {len(safe_search_rows)}/{len(safe_search_policy.rules)}: "
              f"{'PASS' if checks['safe_search_rewrites']['passed'] else 'FAIL'}")

        search_host = safe_search_policy.rules[0].query_hostname
        proxy.policy = policy.model_copy(update={"blocked_domains": [*policy.blocked_domains, search_host]})
        blocked_search, answers = dns_rcode_and_answers(query_proxy(proxy_port, search_host))
        checks["explicit_block_precedes_safe_search"] = {
            "passed": blocked_search == 5 and answers == 0 and search_host not in upstream.seen,
        }
        print("Explicit parent block takes precedence over SafeSearch: "
              f"{'PASS' if checks['explicit_block_precedes_safe_search']['passed'] else 'FAIL'}")

        with socketserver.ThreadingTCPServer(upstream.server_address, MockTcpUpstreamHandler) as upstream_tcp:
            upstream_tcp.seen = []
            with proxy.tcp_listener() as tcp:
                upstream_tcp_thread = threading.Thread(target=upstream_tcp.serve_forever, daemon=True)
                tcp_thread = threading.Thread(target=tcp.serve_forever, daemon=True)
                upstream_tcp_thread.start()
                tcp_thread.start()
                try:
                    retry_host = "retry-tcp.example"
                    truncated = query_proxy(proxy_port, retry_host)[2] & 0x02
                    forwarded = query_tcp_proxy(proxy_port, retry_host)
                    blocked = query_tcp_proxy(proxy_port, block_cases[0]["hostname"])
                    exempt = query_tcp_proxy(proxy_port, "school-portal.example")
                    safe_rule = safe_search_policy.rules[1]
                    safe_target = cname_target(query_tcp_proxy(proxy_port, safe_rule.query_hostname))
                    checks["dns_tcp_retry_and_policy"] = {
                        "passed": bool(truncated)
                        and not (forwarded[2] & 0x02) and dns_rcode_and_answers(forwarded)[0] == 0
                        and dns_rcode_and_answers(blocked)[0] == 5
                        and dns_rcode_and_answers(exempt)[0] == 0
                        and safe_target == safe_rule.cname_target
                        # The proxy resolves the SafeSearch *target* (never the original
                        # search hostname) so stub resolvers receive an address.
                        and upstream_tcp.seen == [retry_host, "school-portal.example", safe_rule.cname_target]
                        and safe_rule.query_hostname not in upstream_tcp.seen,
                    }
                finally:
                    tcp.shutdown()
                    upstream_tcp.shutdown()
                    tcp_thread.join(timeout=2)
                    upstream_tcp_thread.join(timeout=2)
        print("UDP truncation, TCP retry, block, safety exception and SafeSearch: "
              f"{'PASS' if checks['dns_tcp_retry_and_policy']['passed'] else 'FAIL'}")

        all_passed = all(bool(check["passed"]) for check in checks.values())

        report = {
            "task": "TASK-075",
            "recorded_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "operator": "project owner",
            "platform": platform.platform(),
            "python": platform.python_version(),
            "network_scope": "loopback only; mock upstream; no external DNS traffic",
            "corpus": str(CORPUS_PATH.relative_to(PROJECT_ROOT)),
            "denominators": {"block_cases": len(block_cases), "education_cases": len(education_cases)},
            "block_successes": block_passes,
            "block_success_rate": round(block_rate, 4),
            "education_false_positives": education_false_positives,
            "checks": checks,
            "case_results": rows,
            "safe_search_results": safe_search_rows,
            "result": "PASS" if all_passed else "FAIL",
        }
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Per-domain report written: {REPORT_PATH}")
        if not all_passed:
            raise RuntimeError("TASK-075 filter acceptance failed; inspect the per-domain report")
        print("TASK-075 filter acceptance: PASS (loopback-only mock upstream; no Windows DNS change)")
    finally:
        proxy.shutdown()
        proxy.server_close()
        proxy_thread.join(timeout=2)
        upstream.shutdown()
        upstream.server_close()
        upstream_thread.join(timeout=2)


if __name__ == "__main__":
    main()
