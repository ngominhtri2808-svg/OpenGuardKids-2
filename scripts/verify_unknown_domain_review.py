"""Verify pending review without changing Windows DNS or contacting an upstream."""

import socket
from unittest.mock import Mock

from app.category_filter import effective_domain_policy
from app.dns_filter import REVIEW_REASON, REVIEW_RULE_SET_BY, LocalDnsFilteringProxy, decide_domain
from app.schemas.safety import SafetyExceptionPolicy
from scripts.verify_task075_filter_acceptance import dns_query


def main():
    settings = {
        "review_unknown_domains": True,
        "domain_filter_policy": {"allowed_domains": ["allowed.example"], "blocked_domains": ["deny.example"]},
    }
    policy, _ = effective_domain_policy(settings, None, control_host="guard.example")
    safety = SafetyExceptionPolicy(school_portal_domains=["school.example"],
                                  rescue_service_domains=["tongdai111.vn"])
    for host, reason in (
        ("news.pending.example", "pending_parent_approval"),
        ("www.allowed.example", "allow_rule"),
        ("deny.example", "block_rule"),
        ("www.school.example", "safety_exception"),
        ("www.tongdai111.vn", "safety_exception"),
        ("guard.example", "no_matching_rule"),
        ("other.guard.example", "pending_parent_approval"),
        ("office.local", "no_matching_rule"),
        ("4.3.2.1.in-addr.arpa", "no_matching_rule"),
    ):
        assert decide_domain(host, policy, safety_policy=safety)["reason"] == reason, host
    assert decide_domain("news.pending.example", effective_domain_policy({}, None)[0])["action"] == "forward"
    known = next(iter(policy.catalogued_hosts))
    assert decide_domain(known, policy, safety_policy=safety)["reason"] != "pending_parent_approval"
    assert decide_domain(f"www.{known}.example", policy)["reason"] == "pending_parent_approval"

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as port_probe:
        port_probe.bind(("127.0.0.1", 0))
        port = port_probe.getsockname()[1]
    notices = Mock()
    with LocalDnsFilteringProxy(policy=policy, upstream_ip=None, bind_port=port, on_blocked_domain=notices) as dns:
        dns._forward = Mock(side_effect=AssertionError("Review lookup must not be forwarded"))
        for tcp in (False, True):
            assert dns.resolve_dns(dns_query("news.pending.example"), tcp=tcp)[3] & 15 == 5
        assert dns.resolve_dns(dns_query("news.pending.example", qtype=65))[3] & 15 == 5
        assert notices.call_count == 2
        assert all(call.args == ("pending.example", REVIEW_REASON, REVIEW_RULE_SET_BY) for call in notices.call_args_list)
        dns._forward.assert_not_called()
    print("PASS: opt-in, DNS REFUSED, registrable domain only, known sites and safety exceptions.")


if __name__ == "__main__":
    main()
