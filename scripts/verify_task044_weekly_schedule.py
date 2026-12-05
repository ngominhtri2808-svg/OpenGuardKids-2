"""Verify weekly schedule cells, boundary transitions, and five-second polling."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.schemas.schedule import WeeklySchedule  # noqa: E402
from app.weekly_schedule import (  # noqa: E402
    MAX_SCHEDULE_TRANSITION_DELAY_SECONDS,
    evaluate_weekly_schedule,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    cells = [[False] * 48 for _ in range(7)]
    cells[0][16] = True  # Monday, 08:00–08:30.
    cells[1][0] = True   # Tuesday, 00:00–00:30; checks weekday rollover.
    cells[6][47] = True  # Sunday, 23:30–24:00; checks week boundary.
    schedule = WeeklySchedule(days=cells)

    tz = timezone(timedelta(hours=7))
    before_edge = datetime(2026, 12, 7, 8, 29, 55, tzinfo=tz)
    before = evaluate_weekly_schedule(schedule, local_time=before_edge)
    require(before["allowed"] and before["slot_index"] == 16,
            "The currently allowed half-hour slot was evaluated incorrectly")
    require(before["next_check_seconds"] == MAX_SCHEDULE_TRANSITION_DELAY_SECONDS,
            "The watcher check cadence is not bounded to five seconds")

    edge_time = before_edge + timedelta(seconds=5)
    at_edge = evaluate_weekly_schedule(schedule, local_time=edge_time)
    require(at_edge["locked"] and not at_edge["allowed"] and at_edge["slot_index"] == 17,
            "The schedule did not lock when the next cell began")
    require((edge_time - before_edge).total_seconds() <= 5,
            "The simulated lock transition exceeded five seconds")
    print("Allowed-to-locked slot boundary is detected within five seconds: PASS")

    tuesday = evaluate_weekly_schedule(
        schedule,
        local_time=datetime(2026, 12, 8, 0, 0, tzinfo=tz),
    )
    sunday_late = evaluate_weekly_schedule(
        schedule,
        local_time=datetime(2026, 12, 13, 23, 59, 59, tzinfo=tz),
    )
    monday_start = evaluate_weekly_schedule(
        schedule,
        local_time=datetime(2026, 12, 14, 0, 0, tzinfo=tz),
    )
    require(tuesday["allowed"] and tuesday["weekday_index"] == 1,
            "The next weekday row was not selected")
    require(sunday_late["allowed"] and sunday_late["slot_index"] == 47,
            "The final Sunday cell was not selected")
    require(monday_start["locked"] and monday_start["weekday_index"] == 0,
            "The schedule did not roll over from Sunday to Monday")
    print("7-day ordering and midnight/week rollover: PASS")

    invalid_schedules = (
        {"days": [[False] * 48 for _ in range(6)]},
        {"days": [[False] * 48 for _ in range(7)] + [[False] * 48]},
        {"days": [[False] * 47] + [[False] * 48 for _ in range(6)]},
        {"days": [[False] * 47 + [1]] + [[False] * 48 for _ in range(6)]},
        {"days": [[False] * 48 for _ in range(7)], "timezone": "UTC"},
    )
    for candidate in invalid_schedules:
        try:
            WeeklySchedule.model_validate(candidate)
        except ValidationError:
            continue
        raise RuntimeError("Invalid weekly schedule was accepted")
    try:
        evaluate_weekly_schedule(schedule, local_time=datetime(2026, 12, 7, 8, 0))
    except ValueError:
        pass
    else:
        raise RuntimeError("Naive local time without timezone was accepted")
    print("Malformed matrix, non-boolean cells, extra fields, and timezone-less time are rejected: PASS")

    print("TASK-044 weekly-schedule verification: PASS (logic only; no Windows lock performed)")


if __name__ == "__main__":
    main()
