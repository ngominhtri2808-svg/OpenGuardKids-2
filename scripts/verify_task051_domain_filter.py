"""Verify domain-policy matching and DNS refusal using synthetic reserved domains."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pydantic import ValidationError  # noqa: E402

from app.dns_filter import (  # noqa: E402
    DnsQueryError,
    LocalDnsFilteringProxy,
    blocked_dns_response,
    decide_domain,
    parse_dns_question,
)
from app.schemas.domains import DomainFilterPolicy  # noqa: E402
from app.schemas.safety import SafetyExceptionPolicy  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def dns_query(hostname: str) -> bytes:
    labels = hostname.rstrip(".").encode("ascii").split(b".")
    qname = b"".join(bytes([len(label)]) + label for label in labels) + b"\0"
    return struct.pack("!HHHHHH", 0x1234, 0x0100, 1, 0, 0, 0) + qname + struct.pack("!HH", 1, 1)


def main() -> None:
    blocked_domains = [f"blocked-{index:02}.example" for index in range(1, 51)]
    education_domains = [f"education-{index:02}.example" for index in range(1, 21)]
    policy = DomainFilterPolicy(
        blocked_domains=blocked_domains + ["school-portal.example"],
        allowed_domains=education_domains,
    )
    safety = SafetyExceptionPolicy(school_portal_domains=["school-portal.example"])

    for domain in blocked_domains:
        require(decide_domain(domain, policy)["action"] == "block", f"root did not block: {domain}")
    for domain in education_domains:
        require(decide_domain(domain, policy)["action"] == "allow", f"allowed root did not pass: {domain}")
        require(decide_domain(f"classroom.{domain}", policy)["action"] == "allow",
                f"allowed subdomain did not pass: {domain}")
    print("Synthetic 50-domain block set and 20-domain allow set: PASS")
    print("Allowed education roots and subdomains pass without false positives: PASS")

    blocked_root = decide_domain("blocked-01.example", policy)
    blocked_child = decide_domain("classroom.blocked-01.example", policy)
    near_match = decide_domain("notblocked-01.example", policy)
    require(blocked_root["action"] == blocked_child["action"] == "block",
            "root/subdomain block matching failed")
    require(near_match["action"] == "forward", "suffix lookalike was incorrectly blocked")
    allowed_child = decide_domain("www.education-01.example", policy)
    require(allowed_child["action"] == "allow", "allowed subdomain was blocked")
    print("Blocked root and child match; lookalike suffix does not: PASS")

    exempt = decide_domain("school-portal.example", policy, safety_policy=safety)
    require(exempt["action"] == "allow" and exempt["reason"] == "safety_exception",
            "configured safety domain did not bypass block rule")
    print("Approved safety portal is passed before the explicit block rule: PASS")

    query = dns_query("classroom.blocked-01.example")
    parsed, _end = parse_dns_question(query)
    response = blocked_dns_response(query)
    _tx, flags, qdcount, ancount, _nscount, _arcount = struct.unpack("!HHHHHH", response[:12])
    require(parsed == "classroom.blocked-01.example", "DNS question parser returned the wrong host")
    require(flags & 0x8000 and (flags & 0xF) == 5 and qdcount == 1 and ancount == 0,
            "blocked DNS response is not a valid REFUSED response")
    print("Blocked DNS question receives a REFUSED DNS response: PASS")

    try:
        DomainFilterPolicy(blocked_domains=["*.example"])
    except ValidationError:
        pass
    else:
        raise RuntimeError("wildcard domain rule was accepted")
    try:
        parse_dns_question(b"short")
    except DnsQueryError:
        pass
    else:
        raise RuntimeError("malformed DNS packet was accepted")
    print("Wildcard policy rules and malformed DNS packets are rejected: PASS")

    try:
        LocalDnsFilteringProxy(
            policy=policy,
            upstream_ip="1.1.1.1",
            bind_ip="0.0.0.0",
        )
    except ValueError as exc:
        require("loopback" in str(exc), "non-loopback bind failed for an unexpected reason")
    else:
        raise RuntimeError("DNS proxy accepted a non-loopback bind address")
    print("DNS proxy refuses a non-loopback bind address: PASS")
    print("TASK-051 domain-filter verification: PASS (reserved synthetic domains; no DNS traffic sent)")


if __name__ == "__main__":
    main()
