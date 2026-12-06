"""Evaluate and persist daily quota state without enforcing Windows locks."""

from __future__ import annotations

from datetime import date
from datetime import datetime
from typing import Any, Mapping

from pydantic import ValidationError

from app.local_store import LocalStateStore
from app.schemas.quota import DailyQuotaPolicy


GRACE_SECONDS = 60


class InvalidDailyQuota(ValueError):
    """The policy does not define a valid weekday/weekend quota."""


def _validated_policy(value: DailyQuotaPolicy | Mapping[str, object]) -> DailyQuotaPolicy:
    try:
        return value if isinstance(value, DailyQuotaPolicy) else DailyQuotaPolicy.model_validate(value)
    except ValidationError as exc:
        raise InvalidDailyQuota("invalid_daily_quota") from exc


def quota_limit_seconds(policy: DailyQuotaPolicy | Mapping[str, object], local_day: date) -> int:
    """Return the applicable limit for a date in the agent's configured local calendar."""
    parsed = _validated_policy(policy)
    minutes = parsed.weekend_minutes if local_day.weekday() >= 5 else parsed.weekday_minutes
    return minutes * 60


def evaluate_daily_quota(
    policy: DailyQuotaPolicy | Mapping[str, object],
    *,
    local_day: date,
    used_seconds: int,
    reward_seconds: int = 0,
) -> dict[str, Any]:
    """Report quota/grace/lock boundaries; does not perform an OS lock."""
    if isinstance(used_seconds, bool) or not isinstance(used_seconds, int) or used_seconds < 0:
        raise ValueError("used_seconds must be a nonnegative integer")
    if isinstance(reward_seconds, bool) or not isinstance(reward_seconds, int) or reward_seconds < 0:
        raise ValueError("reward_seconds must be a nonnegative integer")
    limit_seconds = quota_limit_seconds(policy, local_day) + reward_seconds
    lock_at_seconds = limit_seconds + GRACE_SECONDS
    locked = used_seconds >= lock_at_seconds
    in_grace = limit_seconds <= used_seconds < lock_at_seconds
    return {
        "local_day": local_day.isoformat(),
        "day_type": "weekend" if local_day.weekday() >= 5 else "weekday",
        "limit_seconds": limit_seconds,
        "reward_seconds": reward_seconds,
        "used_seconds": used_seconds,
        "grace_seconds": max(0, lock_at_seconds - used_seconds) if in_grace else 0,
        "locked": locked,
    }


def record_daily_usage(
    store: LocalStateStore,
    policy: DailyQuotaPolicy | Mapping[str, object],
    *,
    local_day: date,
    additional_seconds: int,
    child_id: str | None = None,
) -> dict[str, Any]:
    """Atomically persist usage for the day, capped at quota plus grace."""
    if isinstance(additional_seconds, bool) or not isinstance(additional_seconds, int) or additional_seconds < 0:
        raise ValueError("additional_seconds must be a nonnegative integer")
    reward_seconds = store.reward_seconds(child_id=child_id, local_day=local_day.isoformat()) if child_id else 0
    limit_seconds = quota_limit_seconds(policy, local_day) + reward_seconds
    persisted = store.add_daily_quota_usage(
        local_day.isoformat(),
        additional_seconds,
        lock_at_seconds=limit_seconds + GRACE_SECONDS,
    )
    return evaluate_daily_quota(policy, local_day=local_day, used_seconds=persisted["used_seconds"], reward_seconds=reward_seconds)


def record_daily_usage_with_clock_guard(
    store: LocalStateStore,
    policy: DailyQuotaPolicy | Mapping[str, object],
    clock_guard: Any,
    *,
    wall_now: datetime,
    monotonic_now: float,
    additional_seconds: int,
    child_id: str | None = None,
) -> dict[str, Any]:
    """Observe guarded time and record quota only under its nondecreasing local date."""
    observation = clock_guard.observe(wall_now=wall_now, monotonic_now=monotonic_now)
    local_day = date.fromisoformat(observation["effective_local_day"])
    result = record_daily_usage(
        store,
        policy,
        local_day=local_day,
        additional_seconds=additional_seconds,
        child_id=child_id,
    )
    result["clock_rollback_detected"] = observation["rollback_detected"]
    result["clock_rollback_seconds"] = observation["rollback_seconds"]
    return result


def stored_daily_usage(store: LocalStateStore, local_day: date) -> dict[str, Any] | None:
    """Read the persisted per-day usage and lock marker, if that day was recorded."""
    return store.daily_quota_usage(local_day.isoformat())
