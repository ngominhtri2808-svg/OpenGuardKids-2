"""Explicit save-grace and post-quota access decision for the learning agent."""

from __future__ import annotations

from datetime import date
from typing import Any, Mapping

from app.daily_quota import GRACE_SECONDS, evaluate_daily_quota
from app.safety_exceptions import is_safety_exception
from app.schemas.quota import DailyQuotaPolicy
from app.schemas.safety import SafetyExceptionPolicy, SafetyTargetKind


def evaluate_quota_gate(
    policy: DailyQuotaPolicy | Mapping[str, object],
    *,
    local_day: date,
    used_seconds: int,
    target_kind: SafetyTargetKind,
    target_value: str | None = None,
    safety_policy: SafetyExceptionPolicy | Mapping[str, object] | None = None,
) -> dict[str, Any]:
    """Return allow/grace/locked state; safety exceptions always bypass quota lock.

    The grace countdown follows counted usage seconds from TASK-043. In a later
    enforcement integration, UsageCounter supplies those seconds to this gate.
    """
    quota = evaluate_daily_quota(policy, local_day=local_day, used_seconds=used_seconds)
    safe = is_safety_exception(target_kind, target_value, policy=safety_policy)
    if safe:
        state = "safety_exception"
        allowed = True
        notice = "Ngoại lệ an toàn luôn được phép, kể cả sau khi hết hạn mức."
    elif used_seconds < quota["limit_seconds"]:
        state = "allowed"
        allowed = True
        notice = None
    elif not quota["locked"]:
        state = "save_grace"
        allowed = True
        notice = (
            f"Đã hết hạn mức. Bạn còn {quota['grace_seconds']} giây hoạt động "
            "để lưu bài trước khi quyền truy cập thông thường bị khóa."
        )
    else:
        state = "locked"
        allowed = False
        notice = "Đã hết thời gian lưu bài; quyền truy cập thông thường bị khóa."

    return {
        **quota,
        "state": state,
        "target_allowed": allowed,
        "grace_duration_seconds": GRACE_SECONDS,
        "notice": notice,
    }
