"""Resolve the local policy cache while server verification is unavailable."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.local_store import LocalStateStore
from app.schemas.safety import SafetyExceptionPolicy


MAX_OFFLINE_SECONDS = 7 * 24 * 60 * 60


def _parse_utc(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def offline_policy_status(
    store: LocalStateStore,
    *,
    now: datetime | None = None,
    remote_only: bool = False,
) -> dict[str, Any]:
    """Return cached policy, its remaining timer, and offline expiry posture.

    A verified remote policy remains usable for seven days after the most recent
    successful server verification. At the exact boundary, hard enforcement is
    disabled while the cached policy remains available for display. The local
    demo policy never enables real enforcement.
    """
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    current = current.astimezone(timezone.utc)
    connection_state = store.server_connectivity()
    server_connectivity = connection_state["connectivity"] if connection_state else "unknown"

    policy = store.latest_remote_policy() if remote_only else store.latest_policy()
    if policy is None:
        return {
            "policy": None,
            "effective_policy": {
                "mode": "no_verified_policy",
                "safety_exceptions": [],
                "safety_exception_policy": SafetyExceptionPolicy().model_dump(mode="json"),
                "emergency_calls_allowed": True,
            },
            "policy_status": "unavailable",
            "offline_age_seconds": None,
            "remaining_seconds": None,
            "enforcement_enabled": False,
            "safety_exceptions_preserved": True,
            "emergency_calls_allowed": True,
            "server_connectivity": server_connectivity,
        }

    payload = policy.get("payload")
    if not isinstance(payload, dict):
        payload = {}
    safety_exceptions = payload.get("safety_exceptions", [])
    if not isinstance(safety_exceptions, (list, dict)):
        # Keep only JSON list/object legacy data; malformed values grant nothing.
        safety_exceptions = []
    try:
        safety_exception_policy = SafetyExceptionPolicy.model_validate(
            payload.get("safety_exception_policy", {})
        )
    except ValidationError:
        # A malformed/corrupt registry cannot create a broad exemption.
        safety_exception_policy = SafetyExceptionPolicy()
    safety_exception_policy_payload = safety_exception_policy.model_dump(mode="json")
    source = policy.get("source")
    if source != "remote":
        state = "demo"
        offline_age = None
        enforcement_enabled = False
        effective_policy = dict(payload)
    else:
        verified_at = _parse_utc(policy.get("verified_at"))
        if verified_at is None:
            # Missing/corrupt freshness metadata must not extend hard enforcement.
            offline_age = MAX_OFFLINE_SECONDS
        else:
            offline_age = max(0, int((current - verified_at).total_seconds()))
        expires_at = _parse_utc(policy.get("expires_at"))
        expired = expires_at is not None and current >= expires_at
        enforcement_enabled = offline_age < MAX_OFFLINE_SECONDS and not expired
        state = "policy_expired" if expired else "cached_valid" if enforcement_enabled else "limited_fail_open"
        if enforcement_enabled:
            effective_policy = dict(payload)
        else:
            # Do not expose expired quota/schedule/block rules as actionable.
            # Preserve only exceptions and OS emergency-call access.
            effective_policy = {
                "mode": "limited_fail_open",
                "safety_exceptions": safety_exceptions,
                "safety_exception_policy": safety_exception_policy_payload,
            }

    effective_policy["safety_exceptions"] = safety_exceptions
    effective_policy["safety_exception_policy"] = safety_exception_policy_payload
    effective_policy["emergency_calls_allowed"] = True

    remaining = payload.get("remaining_seconds")
    updated_at = _parse_utc(policy.get("updated_at"))
    if isinstance(remaining, int) and not isinstance(remaining, bool) and remaining >= 0:
        elapsed = max(0, int((current - updated_at).total_seconds())) if updated_at else 0
        remaining = max(0, remaining - elapsed)
    else:
        remaining = None

    return {
        "policy": policy,
        "effective_policy": effective_policy,
        "policy_status": state,
        "offline_age_seconds": offline_age,
        "remaining_seconds": remaining,
        "enforcement_enabled": enforcement_enabled,
        "safety_exceptions_preserved": effective_policy["safety_exceptions"] == safety_exceptions,
        "emergency_calls_allowed": True,
        "server_connectivity": server_connectivity,
    }
