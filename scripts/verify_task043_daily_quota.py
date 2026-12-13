"""Verify daily weekday/weekend quota and the agreed 60-second grace window."""

from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.daily_quota import evaluate_daily_quota, record_daily_usage, stored_daily_usage  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.schemas.quota import DailyQuotaPolicy  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    policy = DailyQuotaPolicy(weekday_minutes=3, weekend_minutes=5)
    monday = date(2026, 12, 7)
    saturday = date(2026, 12, 12)
    require(monday.weekday() == 0 and saturday.weekday() == 5, "Synthetic day fixtures are invalid")

    require(evaluate_daily_quota(policy, local_day=monday, used_seconds=179)["limit_seconds"] == 180,
            "Weekday limit was not selected")
    require(not evaluate_daily_quota(policy, local_day=monday, used_seconds=179)["locked"],
            "Quota locked before the configured limit")
    grace_start = evaluate_daily_quota(policy, local_day=monday, used_seconds=180)
    require(grace_start["grace_seconds"] == 60 and not grace_start["locked"],
            "The 60-second save grace did not begin at the quota boundary")
    grace_last_second = evaluate_daily_quota(policy, local_day=monday, used_seconds=239)
    require(grace_last_second["grace_seconds"] == 1 and not grace_last_second["locked"],
            "The lock activated before the full grace period elapsed")
    require(evaluate_daily_quota(policy, local_day=monday, used_seconds=240)["locked"],
            "The quota did not lock at limit plus 60 seconds")
    print("Three-minute quota boundary and 60-second grace lock boundary: PASS")

    require(evaluate_daily_quota(policy, local_day=saturday, used_seconds=180)["limit_seconds"] == 300,
            "Weekend did not select its separate five-minute limit")
    require(not evaluate_daily_quota(policy, local_day=saturday, used_seconds=359)["locked"],
            "Weekend quota locked before its limit and grace")
    require(evaluate_daily_quota(policy, local_day=saturday, used_seconds=360)["locked"],
            "Weekend quota did not lock at its limit plus grace")
    print("Weekday/weekend policy selection across the date boundary: PASS")

    invalid_policies = (
        {"weekday_minutes": -1, "weekend_minutes": 5},
        {"weekday_minutes": 3, "weekend_minutes": 1441},
        {"weekday_minutes": True, "weekend_minutes": 5},
        {"weekday_minutes": 3.5, "weekend_minutes": 5},
        {"weekday_minutes": 3, "weekend_minutes": 5, "holiday_minutes": 10},
    )
    for candidate in invalid_policies:
        try:
            DailyQuotaPolicy.model_validate(candidate)
        except ValidationError:
            continue
        raise RuntimeError(f"Invalid quota policy was accepted: {candidate!r}")
    print("Negative, oversized, non-integer, and unknown quota fields are rejected: PASS")

    with tempfile.TemporaryDirectory(prefix="ogk-task043-") as temp:
        database = Path(temp) / "agent-state.sqlite3"
        store = LocalStateStore(database)
        recorded = record_daily_usage(store, policy, local_day=monday, additional_seconds=180)
        require(recorded["grace_seconds"] == 60 and not recorded["locked"],
                "Persisted counter did not enter grace at the configured quota")
        recorded = record_daily_usage(store, policy, local_day=monday, additional_seconds=59)
        require(recorded["grace_seconds"] == 1 and not recorded["locked"],
                "Persisted counter did not retain grace countdown")
        reopened = LocalStateStore(database)
        saved = stored_daily_usage(reopened, monday)
        require(saved is not None and saved["used_seconds"] == 239 and saved["locked"] is False,
                "Usage/grace state did not persist after store reopen")
        locked = record_daily_usage(reopened, policy, local_day=monday, additional_seconds=1)
        require(locked["locked"] and locked["used_seconds"] == 240,
                "Persisted quota did not lock at the end of grace")
        locked_state = stored_daily_usage(reopened, monday)
        require(locked_state is not None and locked_state["locked"] is True,
                "Daily lock state was not persisted")
        raised = record_daily_usage(
            reopened, policy.model_copy(update={"weekday_minutes": 6}), local_day=monday, additional_seconds=10,
        )
        require(raised["used_seconds"] == 250 and not raised["locked"],
                "Raising the policy limit did not resume usage accounting")
        lowered = record_daily_usage(
            reopened, policy, local_day=monday, additional_seconds=10,
        )
        require(lowered["used_seconds"] == 250 and lowered["locked"],
                "Lowering the policy limit erased prior usage or missed the limit")
        next_day = record_daily_usage(reopened, policy, local_day=saturday, additional_seconds=0)
        require(next_day["used_seconds"] == 0 and not next_day["locked"],
                "A new day inherited the previous day's usage or lock")
    print("Usage and lock state persist in SQLite and reset on a new date: PASS")

    print("TASK-043 daily-quota verification: PASS (temporary database removed; no Windows lock performed)")


if __name__ == "__main__":
    main()
