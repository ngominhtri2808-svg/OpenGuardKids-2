"""Loopback DNS filtering proxy and pure packet-policy helpers."""

from __future__ import annotations

import ipaddress
import socket
import socketserver
import struct
from collections.abc import Callable, Mapping
from typing import Any

from app.schemas.domains import DomainFilterPolicy
from app.schemas.safe_search import SafeSearchPolicy
from app.schemas.safety import SafetyExceptionPolicy
from app.safe_search import safe_search_cname_target
from app.safety_exceptions import is_safety_exception


class DnsQueryError(ValueError):
    """Malformed or unsupported DNS query packet."""


def _canonical_hostname(value: str) -> str:
    hostname = value[:-1] if value.endswith(".") else value
    hostname = hostname.lower()
    if not hostname or len(hostname) > 253 or not hostname.isascii():
        raise DnsQueryError("invalid DNS hostname")
    labels = hostname.split(".")
    if any(
        not label
        or len(label) > 63
        or not label[0].isalnum()
        or not label[-1].isalnum()
        or any(not (char.isascii() and (char.isalnum() or char == "-")) for char in label)
        for label in labels
    ):
        raise DnsQueryError("invalid DNS hostname")
    return hostname


def parse_dns_question(packet: bytes) -> tuple[str, int]:
    """Return the first QNAME and end offset; only one-question queries are accepted."""
    if len(packet) < 17:
        raise DnsQueryError("DNS packet is too short")
    _transaction, flags, question_count, answer_count, authority_count, _additional_count = struct.unpack(
        "!HHHHHH", packet[:12]
    )
    if flags & 0x8000 or question_count != 1 or answer_count or authority_count:
        raise DnsQueryError("expected a single DNS query question")

    labels: list[str] = []
    offset = 12
    while True:
        if offset >= len(packet):
            raise DnsQueryError("truncated DNS QNAME")
        size = packet[offset]
        offset += 1
        if size == 0:
            break
        if size & 0xC0 or size > 63 or offset + size > len(packet):
            raise DnsQueryError("unsupported or malformed DNS label")
        try:
            label = packet[offset : offset + size].decode("ascii")
        except UnicodeDecodeError as exc:
            raise DnsQueryError("DNS labels must be ASCII/punycode") from exc
        labels.append(label)
        offset += size
        if len(labels) > 127:
            raise DnsQueryError("DNS QNAME has too many labels")
    if offset + 4 > len(packet):
        raise DnsQueryError("truncated DNS question type/class")
    return _canonical_hostname(".".join(labels)), offset + 4


def _parse_dns_question_details(packet: bytes) -> tuple[str, int, int, int]:
    hostname, question_end = parse_dns_question(packet)
    qtype, qclass = struct.unpack("!HH", packet[question_end - 4 : question_end])
    return hostname, question_end, qtype, qclass


def _domain_matches(hostname: str, rule_domain: str) -> bool:
    return hostname == rule_domain or hostname.endswith("." + rule_domain)


def decide_domain(
    hostname: str,
    policy: DomainFilterPolicy | Mapping[str, object],
    *,
    safety_policy: SafetyExceptionPolicy | Mapping[str, object] | None = None,
) -> dict[str, str | bool]:
    """Apply safety exceptions, then most-specific allow/block domain rule."""
    host = _canonical_hostname(hostname)
    domain_policy = policy if isinstance(policy, DomainFilterPolicy) else DomainFilterPolicy.model_validate(policy)
    safe_policy = (
        safety_policy
        if isinstance(safety_policy, SafetyExceptionPolicy)
        else SafetyExceptionPolicy.model_validate(safety_policy or {})
    )
    if is_safety_exception("school_portal", host, policy=safe_policy) or is_safety_exception(
        "rescue_service", host, policy=safe_policy
    ):
        return {"hostname": host, "action": "allow", "reason": "safety_exception", "matched_domain": host}

    matches: list[tuple[int, str, str]] = []
    for rule in domain_policy.blocked_domains:
        if _domain_matches(host, rule):
            matches.append((rule.count("."), "block", rule))
    for rule in domain_policy.allowed_domains:
        if _domain_matches(host, rule):
            matches.append((rule.count("."), "allow", rule))
    if not matches:
        return {"hostname": host, "action": "forward", "reason": "no_matching_rule", "matched_domain": ""}

    # A more specific rule wins; allow wins if specificity is exactly tied.
    specificity = max(match[0] for match in matches)
    best = [match for match in matches if match[0] == specificity]
    selected = next((match for match in best if match[1] == "allow"), best[0])
    action, rule = selected[1], selected[2]
    return {
        "hostname": host,
        "action": action,
        "reason": f"{action}_rule",
        "matched_domain": rule,
    }


def _response_header(query: bytes, *, rcode: int) -> bytes:
    if len(query) < 12:
        raise DnsQueryError("DNS packet is too short")
    transaction, request_flags, question_count = struct.unpack("!HHH", query[:6])
    opcode = request_flags & 0x7800
    recursion_desired = request_flags & 0x0100
    response_flags = 0x8000 | opcode | recursion_desired | (rcode & 0xF)
    return struct.pack("!HHHHHH", transaction, response_flags, question_count, 0, 0, 0)


def blocked_dns_response(query: bytes) -> bytes:
    """Return a DNS REFUSED response for a syntactically valid blocked query."""
    _hostname, question_end = parse_dns_question(query)
    return _response_header(query, rcode=5) + query[12:question_end]


def cname_dns_response(query: bytes, target: str, *, ttl: int = 60) -> bytes:
    """Return a DNS CNAME answer for an approved SafeSearch rewrite."""
    _hostname, question_end, qtype, qclass = _parse_dns_question_details(query)
    if qclass != 1:
        raise DnsQueryError("SafeSearch CNAME applies only to the IN DNS class")
    if not 0 <= ttl <= 86400:
        raise ValueError("DNS TTL must be between 0 and one day")
    canonical_target = _canonical_hostname(target)
    encoded_target = b"".join(
        bytes((len(label),)) + label.encode("ascii")
        for label in canonical_target.split(".")
    ) + b"\x00"
    transaction, request_flags, question_count = struct.unpack("!HHH", query[:6])
    response_flags = 0x8000 | 0x0080 | (request_flags & 0x0100)
    header = struct.pack("!HHHHHH", transaction, response_flags, question_count, 1, 0, 0)
    answer = (
        b"\xc0\x0c"
        + struct.pack("!HHIH", 5, 1, ttl, len(encoded_target))
        + encoded_target
    )
    return header + query[12:question_end] + answer


def _formerr_response(query: bytes) -> bytes:
    return _response_header(query, rcode=1) + query[12:]


class _FilteringDnsHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        query, client_socket = self.request
        if len(query) < 12:
            return
        try:
            hostname, _question_end = parse_dns_question(query)
            decision = decide_domain(hostname, self.server.policy, safety_policy=self.server.safety_policy)
        except (DnsQueryError, ValueError):
            client_socket.sendto(_formerr_response(query), self.client_address)
            return
        _hostname, _question_end, qtype, qclass = _parse_dns_question_details(query)
        if self.server.debug:
            print(
                f"DNS query from {self.client_address[0]}: {hostname} type={qtype} class={qclass}",
                flush=True,
            )
        if decision["reason"] != "safety_exception":
            target = safe_search_cname_target(hostname, self.server.safe_search_policy)
            if target is not None and qclass == 1:
                try:
                    response = cname_dns_response(query, target)
                except (DnsQueryError, ValueError):
                    client_socket.sendto(_formerr_response(query), self.client_address)
                    return
                client_socket.sendto(response, self.client_address)
                if self.server.debug:
                    print(f"SafeSearch CNAME: {hostname} -> {target}", flush=True)
                return
        if decision["action"] == "block":
            callback = self.server.on_blocked_domain
            if self.server.debug:
                print(
                    f"Blocked domain: {decision['matched_domain']} by {self.server.block_rule_set_by}; "
                    f"reason={self.server.block_reason}",
                    flush=True,
                )
            if callback is not None:
                try:
                    callback(
                        str(decision["matched_domain"]),
                        self.server.block_reason,
                        self.server.block_rule_set_by,
                    )
                except Exception as exc:
                    if self.server.debug:
                        print(f"Block notice callback failed: {type(exc).__name__}", flush=True)
            client_socket.sendto(blocked_dns_response(query), self.client_address)
            return

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as upstream_socket:
                upstream_socket.settimeout(self.server.upstream_timeout)
                upstream_socket.sendto(query, self.server.upstream)
                response, _address = upstream_socket.recvfrom(4096)
            client_socket.sendto(response, self.client_address)
        except OSError:
            client_socket.sendto(_response_header(query, rcode=2), self.client_address)


class LocalDnsFilteringProxy(socketserver.ThreadingUDPServer):
    """UDP DNS proxy fixed to loopback; never binds to a LAN/public interface."""

    # Avoid silently sharing UDP DNS ports with wildcard listeners such as mDNS.
    allow_reuse_address = False
    daemon_threads = True

    def __init__(
        self,
        *,
        policy: DomainFilterPolicy,
        upstream_ip: str,
        upstream_port: int = 53,
        safety_policy: SafetyExceptionPolicy | None = None,
        safe_search_policy: SafeSearchPolicy | None = None,
        bind_ip: str = "127.0.0.1",
        bind_port: int = 53,
        upstream_timeout: float = 2.0,
        debug: bool = False,
        on_blocked_domain: Callable[[str, str, str], None] | None = None,
        block_reason: str = "Tên miền này nằm trong danh sách bị chặn.",
        block_rule_set_by: str = "Phụ huynh",
    ) -> None:
        try:
            bind_address = ipaddress.ip_address(bind_ip)
            upstream_address = ipaddress.ip_address(upstream_ip)
        except ValueError as exc:
            raise ValueError("bind_ip and upstream_ip must be IP addresses") from exc
        if bind_address.version != 4 or not bind_address.is_loopback:
            raise ValueError("DNS proxy may bind only to a loopback address")
        if upstream_address.version != 4:
            raise ValueError("this prototype requires an IPv4 upstream resolver")
        if not 1 <= bind_port <= 65535 or not 1 <= upstream_port <= 65535:
            raise ValueError("DNS ports must be between 1 and 65535")
        if upstream_timeout <= 0:
            raise ValueError("upstream_timeout must be positive")
        self.policy = policy if isinstance(policy, DomainFilterPolicy) else DomainFilterPolicy.model_validate(policy)
        self.safety_policy = safety_policy or SafetyExceptionPolicy()
        self.safe_search_policy = (
            safe_search_policy
            if isinstance(safe_search_policy, SafeSearchPolicy)
            else SafeSearchPolicy.model_validate(safe_search_policy or {})
        )
        self.upstream = (str(upstream_address), upstream_port)
        self.upstream_timeout = upstream_timeout
        self.debug = debug
        self.on_blocked_domain = on_blocked_domain
        self.block_reason = block_reason
        self.block_rule_set_by = block_rule_set_by
        super().__init__((str(bind_address), bind_port), _FilteringDnsHandler)
