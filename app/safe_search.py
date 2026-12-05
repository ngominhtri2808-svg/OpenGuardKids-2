"""SafeSearch DNS rewrite decisions."""

from __future__ import annotations

from collections.abc import Mapping

from app.schemas.safe_search import SafeSearchPolicy


def safe_search_cname_target(
    hostname: str,
    policy: SafeSearchPolicy | Mapping[str, object] | None,
) -> str | None:
    """Return an approved CNAME target for an exact search endpoint."""
    if policy is None:
        return None
    configured = policy if isinstance(policy, SafeSearchPolicy) else SafeSearchPolicy.model_validate(policy)
    if not configured.enabled:
        return None
    host = hostname.lower().removesuffix(".")
    for rule in configured.rules:
        if host == rule.query_hostname:
            return rule.cname_target
    return None
