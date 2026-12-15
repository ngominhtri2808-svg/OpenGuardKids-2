"""Loopback DNS filtering proxy and pure packet-policy helpers."""

from __future__ import annotations

import ipaddress
import socket
import socketserver
import struct
import time
from collections.abc import Callable, Mapping
from typing import Any, BinaryIO

from app.schemas.domains import DomainFilterPolicy
from app.schemas.events import registrable_domain
from app.schemas.safe_search import SafeSearchPolicy
from app.schemas.safety import SafetyExceptionPolicy
from app.safe_search import safe_search_cname_target
from app.safety_exceptions import is_safety_exception


class DnsQueryError(ValueError):
    """Malformed or unsupported DNS query packet."""


REVIEW_UNKNOWN_DOMAINS = "review_unknown_domains"
REVIEW_REASON = "Trang này chưa được phân loại. Hãy gửi yêu cầu để phụ huynh duyệt."
REVIEW_RULE_SET_BY = "Quy tắc chờ duyệt trang web"
LOCAL_DOMAIN_SUFFIXES = {"arpa", "home", "internal", "lan", "local", "localdomain"}
LOCAL_DOMAINS = {"mshome.net"}


class ReviewedDomainPolicy(DomainFilterPolicy):
    """Agent-side derived rules. Catalogue and Backend exceptions are local inputs."""

    catalogued_hosts: frozenset[str]
    control_host: str | None = None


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
    labels = host.split(".")
    # A school or rescue entry names a registrable domain; its sites, such as www, are the service itself.
    if any(
        is_safety_exception(kind, ".".join(labels[index:]), policy=safe_policy)
        for index in range(len(labels) - 1)
        for kind in ("school_portal", "rescue_service")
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
        if isinstance(domain_policy, ReviewedDomainPolicy) and host != domain_policy.control_host:
            domain = registrable_domain(host)
            suffixes = (".".join(labels[index:]) for index in range(len(labels) - 1))
            if (domain and domain not in LOCAL_DOMAINS and labels[-1] not in LOCAL_DOMAIN_SUFFIXES
                    and not any(suffix in domain_policy.catalogued_hosts for suffix in suffixes)):
                return {"hostname": host, "action": "block", "reason": "pending_parent_approval",
                        "matched_domain": domain}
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


def _encode_name(hostname: str) -> bytes:
    return b"".join(
        bytes((len(label),)) + label.encode("ascii") for label in _canonical_hostname(hostname).split(".")
    ) + b"\x00"


def _read_name(message: bytes, offset: int) -> tuple[str, int]:
    """Decode a possibly compressed DNS name; return it and the offset after it."""
    labels: list[str] = []
    end: int | None = None
    for _ in range(128):
        if offset >= len(message):
            raise DnsQueryError("truncated DNS name")
        size = message[offset]
        if size & 0xC0 == 0xC0:
            if offset + 1 >= len(message):
                raise DnsQueryError("truncated DNS name pointer")
            if end is None:
                end = offset + 2
            offset = ((size & 0x3F) << 8) | message[offset + 1]
            continue
        if size & 0xC0:
            raise DnsQueryError("unsupported DNS label type")
        offset += 1
        if size == 0:
            return ".".join(labels), end if end is not None else offset
        if offset + size > len(message):
            raise DnsQueryError("truncated DNS label")
        labels.append(message[offset : offset + size].decode("ascii", "replace"))
        offset += size
    raise DnsQueryError("DNS name compression loop")


def _address_records(response: bytes, *, max_records: int = 16) -> list[bytes]:
    """Re-encode A, AAAA and CNAME answers of an upstream reply without compression."""
    if len(response) < 12:
        raise DnsQueryError("DNS reply is too short")
    _tid, flags, qd_count, an_count = struct.unpack("!HHHH", response[:8])
    if not flags & 0x8000 or flags & 0x000F:
        return []
    offset = 12
    for _ in range(qd_count):
        _name, offset = _read_name(response, offset)
        offset += 4
    records: list[bytes] = []
    for _ in range(an_count):
        name, offset = _read_name(response, offset)
        if offset + 10 > len(response):
            raise DnsQueryError("truncated DNS record")
        rtype, rclass, ttl, rd_length = struct.unpack("!HHIH", response[offset : offset + 10])
        offset += 10
        rdata = response[offset : offset + rd_length]
        if len(rdata) != rd_length:
            raise DnsQueryError("truncated DNS record data")
        rdata_offset = offset
        offset += rd_length
        if rclass != 1 or len(records) >= max_records:
            continue
        if rtype == 5:
            rdata = _encode_name(_read_name(response, rdata_offset)[0])
        elif not ((rtype == 1 and rd_length == 4) or (rtype == 28 and rd_length == 16)):
            continue
        records.append(_encode_name(name) + struct.pack("!HHIH", rtype, 1, ttl, len(rdata)) + rdata)
    return records


def _target_query(query: bytes, target: str, qtype: int) -> bytes:
    transaction, request_flags = struct.unpack("!HH", query[:4])
    return (
        struct.pack("!HHHHHH", transaction, request_flags & 0x0100, 1, 0, 0, 0)
        + _encode_name(target) + struct.pack("!HH", qtype, 1)
    )


def cname_dns_response(
    query: bytes, target: str, *, ttl: int = 60, target_records: list[bytes] | None = None,
) -> bytes:
    """Return a DNS CNAME answer for an approved SafeSearch rewrite.

    ``target_records`` are uncompressed A/AAAA/CNAME records for the rewrite target, so
    stub resolvers that do not chase CNAMEs (such as the Windows DNS client) still get
    an address for the SafeSearch endpoint.
    """
    _hostname, question_end, qtype, qclass = _parse_dns_question_details(query)
    if qclass != 1:
        raise DnsQueryError("SafeSearch CNAME applies only to the IN DNS class")
    if not 0 <= ttl <= 86400:
        raise ValueError("DNS TTL must be between 0 and one day")
    encoded_target = _encode_name(target)
    extra = list(target_records or [])
    transaction, request_flags, question_count = struct.unpack("!HHH", query[:6])
    response_flags = 0x8000 | 0x0080 | (request_flags & 0x0100)
    header = struct.pack("!HHHHHH", transaction, response_flags, question_count, 1 + len(extra), 0, 0)
    answer = (
        b"\xc0\x0c"
        + struct.pack("!HHIH", 5, 1, ttl, len(encoded_target))
        + encoded_target
    )
    return header + query[12:question_end] + answer + b"".join(extra)


def _formerr_response(query: bytes) -> bytes:
    return _response_header(query, rcode=1) + query[12:]


def _servfail_response(query: bytes) -> bytes:
    """SERVFAIL that keeps the question section so stub resolvers can parse it."""
    _hostname, question_end = parse_dns_question(query)
    return _response_header(query, rcode=2) + query[12:question_end]


def _read_tcp_message(stream: BinaryIO) -> bytes:
    header = stream.read(2)
    if len(header) != 2:
        raise EOFError("Missing DNS message length")
    length = int.from_bytes(header, "big")
    message = stream.read(length)
    if length < 12 or len(message) != length:
        raise EOFError("Incomplete DNS message")
    return message


def _write_tcp_message(stream: BinaryIO, message: bytes) -> None:
    stream.write(len(message).to_bytes(2, "big") + message)
    stream.flush()


class _FilteringDnsHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        query, client_socket = self.request
        if len(query) >= 12:
            response = getattr(self.server, "resolver", self.server).resolve_dns(query)
            client_socket.sendto(response, self.client_address)


class _TcpDnsHandler(socketserver.StreamRequestHandler):
    timeout = 3

    def handle(self) -> None:
        try:
            while True:
                query = _read_tcp_message(self.rfile)
                answer = self.server.resolver.resolve_dns(query, tcp=True)
                _write_tcp_message(self.wfile, answer)
        except (EOFError, OSError):
            return


class _TcpDnsListener(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, resolver: LocalDnsFilteringProxy, *, ipv6: bool = False) -> None:
        self.resolver = resolver
        self.address_family = socket.AF_INET6 if ipv6 else socket.AF_INET
        super().__init__(("::1", resolver.server_address[1]) if ipv6 else resolver.server_address, _TcpDnsHandler)


class _UdpIpv6Listener(socketserver.ThreadingUDPServer):
    allow_reuse_address = False
    daemon_threads = True
    max_packet_size = 65535
    address_family = socket.AF_INET6

    def __init__(self, resolver: LocalDnsFilteringProxy) -> None:
        self.resolver = resolver
        super().__init__(("::1", resolver.server_address[1]), _FilteringDnsHandler)


class LocalDnsFilteringProxy(socketserver.ThreadingUDPServer):
    """Loopback DNS resolver with an optional TCP listener on the same port."""

    # Avoid silently sharing UDP DNS ports with wildcard listeners such as mDNS.
    allow_reuse_address = False
    daemon_threads = True
    max_packet_size = 65535

    def __init__(
        self,
        *,
        policy: DomainFilterPolicy,
        upstream_ip: str | None,
        upstream_port: int = 53,
        safety_policy: SafetyExceptionPolicy | None = None,
        safe_search_policy: SafeSearchPolicy | None = None,
        bind_ip: str = "127.0.0.1",
        bind_port: int = 53,
        upstream_timeout: float = 2.0,
        debug: bool = False,
        on_blocked_domain: Callable[[str, str, str], None] | None = None,
        on_resolved_domain: Callable[[str], None] | None = None,
        block_reason: str = "Tên miền này nằm trong danh sách bị chặn.",
        block_rule_set_by: str = "Phụ huynh",
        policy_provider: Callable[[], tuple[DomainFilterPolicy, SafetyExceptionPolicy, SafeSearchPolicy]] | None = None,
    ) -> None:
        try:
            bind_address = ipaddress.ip_address(bind_ip)
            upstream_address = None if upstream_ip is None else ipaddress.ip_address(upstream_ip)
        except ValueError as exc:
            raise ValueError("bind_ip and upstream_ip must be IP addresses") from exc
        if bind_address.version != 4 or not bind_address.is_loopback:
            raise ValueError("DNS proxy may bind only to a loopback address")
        if upstream_address is not None and upstream_address.version != 4:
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
        # None answers SERVFAIL until use_upstream() supplies the resolver of the current network.
        self.upstream = None if upstream_address is None else (str(upstream_address), upstream_port)
        self._upstream_port = upstream_port
        self.upstream_timeout = upstream_timeout
        self.debug = debug
        self.on_blocked_domain = on_blocked_domain
        self.on_resolved_domain = on_resolved_domain
        self.block_reason = block_reason
        self.block_rule_set_by = block_rule_set_by
        self.policy_provider = policy_provider
        self._upstream_tcp_retry_at = 0.0
        super().__init__((str(bind_address), bind_port), _FilteringDnsHandler)

    def current_policies(self) -> tuple[DomainFilterPolicy, SafetyExceptionPolicy, SafeSearchPolicy]:
        if self.policy_provider is not None:
            return self.policy_provider()
        return self.policy, self.safety_policy, self.safe_search_policy

    def use_upstream(self, upstream_ip: str) -> None:
        """Follow the resolver of the current network; loopback would loop back here."""
        address = ipaddress.IPv4Address(upstream_ip)
        if address.is_loopback or address.is_unspecified:
            raise ValueError("upstream_ip must be another IPv4 resolver")
        self.upstream = (str(address), self._upstream_port)
        self._upstream_tcp_retry_at = 0.0

    def tcp_listener(self) -> socketserver.ThreadingTCPServer:
        return _TcpDnsListener(self)

    def ipv6_listeners(self) -> list[socketserver.BaseServer]:
        """The same filter on ::1, for networks that also hand out an IPv6 resolver."""
        udp = _UdpIpv6Listener(self)
        try:
            return [udp, _TcpDnsListener(self, ipv6=True)]
        except OSError:
            udp.server_close()
            raise

    def _note_resolved(self, hostname: str, qtype: int, qclass: int, decision: Mapping[str, object]) -> None:
        """Report an answered address lookup, never one for a school or rescue service."""
        if (
            self.on_resolved_domain is None or qtype not in {1, 28} or qclass != 1
            or decision["reason"] == "safety_exception"
        ):
            return
        try:
            self.on_resolved_domain(hostname)
        except Exception as exc:
            if self.debug:
                print(f"Resolved-domain callback failed: {type(exc).__name__}", flush=True)

    def resolve_dns(self, query: bytes, *, tcp: bool = False) -> bytes:
        try:
            hostname, _, qtype, qclass = _parse_dns_question_details(query)
            policy, safety, safe_search = self.current_policies()
            decision = decide_domain(hostname, policy, safety_policy=safety)
        except (DnsQueryError, ValueError):
            return _formerr_response(query)
        if self.debug:
            print(f"DNS query: {hostname} type={qtype} class={qclass}", flush=True)
        if decision["action"] == "block":
            needs_review = decision["reason"] == "pending_parent_approval"
            if self.on_blocked_domain is not None and (not needs_review or (qclass == 1 and qtype in {1, 28})):
                try:
                    self.on_blocked_domain(
                        str(decision["matched_domain"]),
                        REVIEW_REASON if needs_review else self.block_reason,
                        REVIEW_RULE_SET_BY if needs_review else self.block_rule_set_by,
                    )
                except Exception as exc:
                    if self.debug:
                        print(f"Block notice callback failed: {type(exc).__name__}", flush=True)
            return blocked_dns_response(query)
        if decision["reason"] != "safety_exception" and qclass == 1:
            target = safe_search_cname_target(hostname, safe_search)
            if target is not None:
                records: list[bytes] = []
                if qtype in {1, 28}:
                    try:
                        target_query = _target_query(query, target, qtype)
                        reply = self._forward(target_query, tcp=tcp)
                        if len(reply) >= 12 and reply[:2] == target_query[:2]:
                            records = _address_records(reply)
                    except (OSError, EOFError, DnsQueryError, UnicodeError):
                        records = []
                if records:
                    self._note_resolved(hostname, qtype, qclass, decision)
                return cname_dns_response(query, target, target_records=records)
        try:
            response = self._forward(query, tcp=tcp)
            if len(response) < 12 or response[:2] != query[:2] or not (response[2] & 0x80):
                raise OSError("Invalid DNS upstream reply")
            if not response[3] & 0x0F and response[6:8] != b"\x00\x00":
                self._note_resolved(hostname, qtype, qclass, decision)
            return response
        except (OSError, EOFError):
            return _servfail_response(query)

    def _forward(self, query: bytes, *, tcp: bool) -> bytes:
        upstream = self.upstream
        if upstream is None:
            raise OSError("No DNS upstream is known yet")
        if tcp and time.monotonic() >= self._upstream_tcp_retry_at:
            try:
                upstream_socket = socket.create_connection(upstream, timeout=self.upstream_timeout)
            except OSError:
                # Some lab resolvers (e.g. Hyper-V Default Switch/ICS) serve UDP only.
                self._upstream_tcp_retry_at = time.monotonic() + 300
            else:
                with upstream_socket, upstream_socket.makefile("rwb") as stream:
                    _write_tcp_message(stream, query)
                    return _read_tcp_message(stream)
        if tcp:
            # A UDP answer is complete unless it is truncated; then report failure.
            reply = self._forward(query, tcp=False)
            if len(reply) >= 4 and reply[2] & 0x02:
                raise OSError("Upstream answer truncated and TCP is unavailable")
            return reply
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as upstream_socket:
            upstream_socket.settimeout(self.upstream_timeout)
            upstream_socket.connect(upstream)
            upstream_socket.send(query)
            return upstream_socket.recv(self.max_packet_size)
