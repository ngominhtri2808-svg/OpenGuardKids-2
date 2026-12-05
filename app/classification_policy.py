"""Evaluate approved category policy while keeping OS enforcement separate."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.schemas.classification_policy import ClassificationPolicy
from app.schemas.safety import SafetyExceptionPolicy
from app.safety_exceptions import is_safety_exception


def evaluate_category_access(
    category_code: str,
    policy: ClassificationPolicy | Mapping[str, object],
    *,
    target_domain: str | None = None,
    safety_policy: SafetyExceptionPolicy | Mapping[str, object] | None = None,
    quota_allows: bool | None = None,
    schedule_allows: bool | None = None,
    globally_locked: bool = False,
    parent_approved: bool = False,
) -> dict[str, Any]:
    """Return the access decision for a category, quota/schedule and parent approval.

    This pure evaluator does not terminate applications, change DNS, or lock
    Windows. The caller must supply parent approval from an authenticated flow.
    """
    parsed = policy if isinstance(policy, ClassificationPolicy) else ClassificationPolicy.model_validate(policy)
    if not isinstance(parent_approved, bool) or not isinstance(globally_locked, bool):
        raise ValueError("approval and lock states must be boolean")
    if quota_allows is not None and not isinstance(quota_allows, bool):
        raise ValueError("quota_allows must be bool or None")
    if schedule_allows is not None and not isinstance(schedule_allows, bool):
        raise ValueError("schedule_allows must be bool or None")

    rule = next((item for item in parsed.category_actions if item.category_code == category_code), None)
    if rule is None:
        raise ValueError("unknown category")
    base = {
        "policy_id": parsed.policy_id,
        "category_code": category_code,
        "category_action": rule.default_action,
        "target_domain": target_domain,
    }

    if target_domain is not None:
        safety = (
            safety_policy
            if isinstance(safety_policy, SafetyExceptionPolicy)
            else SafetyExceptionPolicy.model_validate(safety_policy or {})
        )
        if is_safety_exception("school_portal", target_domain, policy=safety) or is_safety_exception(
            "rescue_service", target_domain, policy=safety
        ):
            return {**base, "access_allowed": True, "reason": "safety_exception"}

    if globally_locked or quota_allows is False or schedule_allows is False:
        return {**base, "access_allowed": False, "reason": "time_policy_denied"}

    if rule.default_action == "ALLOW":
        return {**base, "access_allowed": True, "reason": "category_allow"}
    if rule.default_action == "BLOCK":
        return {**base, "access_allowed": False, "reason": "category_block"}
    if rule.default_action == "REVIEW":
        if parent_approved:
            return {**base, "access_allowed": True, "reason": "parent_approved_review"}
        return {**base, "access_allowed": False, "reason": "pending_parent_approval"}

    # LIMIT relies on any configured quota/schedule gates. With neither gate,
    # access remains denied until the authenticated parent explicitly approves.
    limit_configured = quota_allows is not None or schedule_allows is not None
    if limit_configured:
        return {**base, "access_allowed": True, "reason": "allowed_with_existing_limits"}
    if parent_approved:
        return {**base, "access_allowed": True, "reason": "parent_approved_limit"}
    return {**base, "access_allowed": False, "reason": "limit_needs_configuration_or_approval"}
