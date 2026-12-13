"""Independent per-day usage counters for explicitly assigned app groups."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.local_store import LocalStateStore
from app.schemas.applications import ApplicationPolicy


def evaluate_group_usage(
    policy: ApplicationPolicy,
    *,
    group_id: str,
    used_seconds: int,
    extra_seconds: int = 0,
) -> dict[str, Any]:
    """Compare usage with the group's limit plus any time the parent granted today."""
    if isinstance(used_seconds, bool) or not isinstance(used_seconds, int) or used_seconds < 0:
        raise ValueError("used_seconds must be a nonnegative integer")
    if group_id not in {"study", "games"}:
        raise ValueError("unknown application usage group")
    limit_minutes = (
        policy.study_limit_minutes if group_id == "study" else policy.games_limit_minutes
    )
    limit_seconds = None if limit_minutes is None else limit_minutes * 60 + extra_seconds
    return {
        "group_id": group_id,
        "used_seconds": used_seconds,
        "limit_seconds": limit_seconds,
        "remaining_seconds": None if limit_seconds is None else max(0, limit_seconds - used_seconds),
        "limit_reached": limit_seconds is not None and used_seconds >= limit_seconds,
    }


def record_application_group_usage(
    store: LocalStateStore,
    policy: ApplicationPolicy,
    *,
    app_id: str,
    local_day: date,
    additional_seconds: int,
    extra_seconds: int = 0,
) -> dict[str, Any]:
    """Count allowed apps assigned to a group; unknown, blocked, or ungrouped apps are ignored."""
    rule = next((item for item in policy.rules if item.app_id == app_id), None)
    if rule is None or rule.action != "allow" or rule.group_id is None:
        return {"tracked": False, "reason": "no_allowed_group_assignment", "app_id": app_id}
    limit_minutes = policy.study_limit_minutes if rule.group_id == "study" else policy.games_limit_minutes
    limit_seconds = None if limit_minutes is None else limit_minutes * 60 + extra_seconds
    persisted = store.add_application_group_usage(
        local_day.isoformat(), rule.group_id, additional_seconds, cap_seconds=limit_seconds
    )
    return {
        "tracked": True,
        "app_id": app_id,
        **evaluate_group_usage(policy, group_id=rule.group_id, used_seconds=persisted["used_seconds"],
                               extra_seconds=extra_seconds),
    }


def evaluate_application_group_budget(
    store: LocalStateStore,
    policy: ApplicationPolicy,
    *,
    app_id: str,
    local_day: date,
) -> dict[str, Any]:
    """Evaluate only the assigned group's budget; app allow/block remains a separate decision."""
    rule = next((item for item in policy.rules if item.app_id == app_id), None)
    if rule is None or rule.action != "allow" or rule.group_id is None:
        return {"app_id": app_id, "budget_applies": False, "budget_allowed": True,
                "reason": "no_allowed_group_assignment"}
    row = store.application_group_usage(local_day.isoformat(), rule.group_id)
    used_seconds = int(row["used_seconds"]) if row is not None else 0
    result = evaluate_group_usage(policy, group_id=rule.group_id, used_seconds=used_seconds)
    result.update({
        "app_id": app_id,
        "budget_applies": True,
        "budget_allowed": not result["limit_reached"],
    })
    return result


def stored_application_group_usage(
    store: LocalStateStore, *, local_day: date, group_id: str
) -> dict[str, Any] | None:
    row = store.application_group_usage(local_day.isoformat(), group_id)
    if row is None:
        return None
    return {"group_id": group_id, **row}
