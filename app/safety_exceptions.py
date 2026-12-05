"""Evaluate approved safety exceptions before any lock/block decision."""

from __future__ import annotations

from collections.abc import Collection, Mapping

from app.schemas.safety import SafetyExceptionPolicy, SafetyTargetKind
from app.schemas.events import is_second_level_domain


def _policy(value: SafetyExceptionPolicy | Mapping[str, object] | None) -> SafetyExceptionPolicy:
    if value is None:
        return SafetyExceptionPolicy()
    if isinstance(value, SafetyExceptionPolicy):
        return value
    return SafetyExceptionPolicy.model_validate(value)


def is_safety_exception(
    target_kind: SafetyTargetKind,
    target_value: str | None = None,
    *,
    policy: SafetyExceptionPolicy | Mapping[str, object] | None = None,
) -> bool:
    """Use exact configured domains; OS emergency calls and 111 are mandatory."""
    if target_kind == "os_emergency_call":
        return True
    exceptions = _policy(policy)
    if target_kind == "helpline_111":
        return target_value == "111" and "111" in exceptions.helpline_numbers
    if target_kind == "school_portal":
        return (
            target_value is not None
            and is_second_level_domain(target_value)
            and target_value in exceptions.school_portal_domains
        )
    if target_kind == "rescue_service":
        if target_value in exceptions.rescue_service_numbers:
            return True
        return (
            target_value is not None
            and is_second_level_domain(target_value)
            and target_value in exceptions.rescue_service_domains
        )
    return False


def should_block_access(
    target_kind: SafetyTargetKind,
    target_value: str | None = None,
    *,
    globally_locked: bool = False,
    blocked_domains: Collection[str] = (),
    safety_policy: SafetyExceptionPolicy | Mapping[str, object] | None = None,
) -> bool:
    """Simulate the safe ordering: permanent exceptions precede lock/block rules."""
    if is_safety_exception(target_kind, target_value, policy=safety_policy):
        return False
    if globally_locked:
        return True
    if target_kind in {"school_portal", "rescue_service", "ordinary"}:
        return target_value in blocked_domains
    return False
