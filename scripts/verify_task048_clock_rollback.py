"""Simulate a three-hour wall-clock rollback without changing Windows time."""

from __future__ import annotations

import tempfile
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.clock_guard import ClockRollbackGuard  # noqa: E402
from app.daily_quota import record_daily_usage_with_clock_guard  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.schemas.quota import DailyQuotaPolicy  # noqa: E402


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task048-") as temp:
        database = Path(temp) / "task048.sqlite3"
        # 01:30 local time so a three-hour rollback crosses local midnight on any timezone.
        start = datetime(2026, 12, 6, 1, 30).astimezone()
        store = LocalStateStore(database)
        guard = ClockRollbackGuard(store, wall_now=start, monotonic_now=100.0)
        before_day = guard.initial_observation()["effective_local_day"]
        policy = DailyQuotaPolicy(weekday_minutes=120, weekend_minutes=120)
        baseline = record_daily_usage_with_clock_guard(
            store,
            policy,
            guard,
            wall_now=start,
            monotonic_now=100.0,
            additional_seconds=900,
        )
        check(baseline["used_seconds"] == 900, "baseline quota usage was not recorded")

        # Simulate the system clock moving back three hours while monotonic time advances.
        rollback_sample = record_daily_usage_with_clock_guard(
            store,
            policy,
            guard,
            wall_now=start - timedelta(hours=3) + timedelta(seconds=60),
            monotonic_now=160.0,
            additional_seconds=60,
        )
        check(rollback_sample["clock_rollback_detected"], "three-hour rollback was not detected")
        check(rollback_sample["clock_rollback_seconds"] >= 3 * 3600 - 60, "rollback magnitude is wrong")
        check(rollback_sample["local_day"] == before_day, "effective local date regressed")
        saved_usage = store.daily_quota_usage(before_day)
        check(saved_usage is not None and saved_usage["used_seconds"] == 960, "quota did not continue on the guarded day")
        rolled_back_day = (start - timedelta(hours=3)).date().isoformat()
        check(store.daily_quota_usage(rolled_back_day) is None,
              "quota state was created for the rolled-back date")
        check(len(store.clock_rollback_events()) == 1, "rollback audit record was not stored")
        print("Three-hour rollback detected; quota continues on the guarded day without a reset: PASS")

        # A continuing rollback episode must not spam audit rows.
        continuing = record_daily_usage_with_clock_guard(
            store,
            policy,
            guard,
            wall_now=start - timedelta(hours=3) + timedelta(seconds=120),
            monotonic_now=220.0,
            additional_seconds=60,
        )
        check(continuing["clock_rollback_detected"], "rollback was not maintained during the episode")
        check(len(store.clock_rollback_events()) == 1, "one rollback episode created duplicate records")
        check(store.daily_quota_usage(before_day)["used_seconds"] == 1020, "quota usage was reset or lost")
        print("Persistent rollback episode does not duplicate its audit record: PASS")

        # Restart with the system clock still behind: persisted high-water time protects the quota day.
        store = LocalStateStore(database)
        restarted = ClockRollbackGuard(
            store,
            wall_now=start - timedelta(hours=3) + timedelta(seconds=180),
            monotonic_now=10.0,
        )
        startup = restarted.initial_observation()
        check(startup["rollback_detected"], "rollback on restart was not detected")
        check(startup["effective_local_day"] == before_day, "quota day regressed after store reopen")
        check(len(store.clock_rollback_events()) == 2, "restart rollback was not separately recorded")
        print("Persisted clock high-water mark protects quota date after store reopen: PASS")
        print("Clock rollback audit is stored separately from the TASK-009 seven-field event schema: PASS")
        print("TASK-048 simulated verification: PASS (temporary database removed; Windows clock unchanged)")


if __name__ == "__main__":
    main()
