"""Evaluate weekly half-hour schedule cells and next-check timing."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from pydantic import ValidationError

from app.schemas.schedule import WeeklySchedule


SLOT_MINUTES = 30
SLOTS_PER_DAY = 48
MAX_SCHEDULE_TRANSITION_DELAY_SECONDS = 5


class InvalidWeeklySchedule(ValueError):
    """The policy does not contain a valid 7-by-48 schedule."""


def _validated_schedule(value: WeeklySchedule | Mapping[str, object]) -> WeeklySchedule:
    try:
        return value if isinstance(value, WeeklySchedule) else WeeklySchedule.model_validate(value)
    except ValidationError as exc:
        raise InvalidWeeklySchedule("invalid_weekly_schedule") from exc


def evaluate_weekly_schedule(
    schedule: WeeklySchedule | Mapping[str, object],
    *,
    local_time: datetime,
) -> dict[str, Any]:
    """Return the active half-hour cell and a bounded polling delay.

    The caller supplies an aware datetime in the child's configured local zone.
    Monday is row zero; ``True`` means allowed and ``False`` means schedule lock.
    """
    if local_time.tzinfo is None or local_time.utcoffset() is None:
        raise ValueError("local_time must include a timezone")
    parsed = _validated_schedule(schedule)
    slot_index = local_time.hour * 2 + local_time.minute // SLOT_MINUTES
    allowed = parsed.days[local_time.weekday()][slot_index]
    slot_start = local_time.replace(
        minute=(local_time.minute // SLOT_MINUTES) * SLOT_MINUTES,
        second=0,
        microsecond=0,
    )
    next_boundary = slot_start + timedelta(minutes=SLOT_MINUTES)
    seconds_to_boundary = max(0.0, (next_boundary - local_time).total_seconds())
    next_check_seconds = min(
        float(MAX_SCHEDULE_TRANSITION_DELAY_SECONDS),
        seconds_to_boundary,
    )
    return {
        "weekday_index": local_time.weekday(),
        "slot_index": slot_index,
        "slot_start": slot_start.isoformat(),
        "next_boundary": next_boundary.isoformat(),
        "allowed": allowed,
        "locked": not allowed,
        "next_check_seconds": next_check_seconds,
    }
