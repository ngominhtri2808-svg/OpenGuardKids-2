"""Prevent system-wall-clock rollback from resetting local quota days."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from app.local_store import LocalStateStore


class ClockRollbackError(ValueError):
    """Clock inputs are invalid or the monotonic source moved backwards."""


class ClockRollbackGuard:
    """Maintain a persisted UTC high-water clock advanced by monotonic time.

    System wall time may move forward, but a backward adjustment cannot move
    ``effective_wall_time`` or its derived local quota date backward. Rollback
    diagnostics are stored in a separate SQLite integrity table, preserving the
    seven-field event contract from TASK-009.
    """

    def __init__(
        self,
        store: LocalStateStore,
        *,
        wall_now: datetime,
        monotonic_now: float,
        tolerance_seconds: float = 1.0,
    ) -> None:
        self._validate_wall(wall_now)
        self._validate_monotonic(monotonic_now)
        if not math.isfinite(tolerance_seconds) or tolerance_seconds < 0:
            raise ClockRollbackError("tolerance_seconds must be finite and nonnegative")

        self.store = store
        self.tolerance_seconds = tolerance_seconds
        observed = wall_now.astimezone(timezone.utc)
        persisted = store.clock_guard_logical_time()
        self.effective_wall_time = max(persisted, observed) if persisted is not None else observed
        self._last_monotonic = monotonic_now
        self._rollback_active = False
        event = None
        rollback_seconds = 0.0
        if persisted is not None and observed < persisted:
            rollback_seconds = (persisted - observed).total_seconds()
            if rollback_seconds > tolerance_seconds:
                event = {
                    "previous_logical_utc": persisted,
                    "observed_wall_utc": observed,
                    "rollback_seconds": rollback_seconds,
                }
                self._rollback_active = True
        self.effective_wall_time = store.persist_clock_guard_observation(
            self.effective_wall_time,
            rollback_event=event,
        )
        self._initial_result = self._result(observed, event is not None, rollback_seconds)

    def observe(self, *, wall_now: datetime, monotonic_now: float) -> dict[str, Any]:
        self._validate_wall(wall_now)
        self._validate_monotonic(monotonic_now)
        elapsed = monotonic_now - self._last_monotonic
        if elapsed < 0:
            raise ClockRollbackError("monotonic clock moved backwards")

        observed = wall_now.astimezone(timezone.utc)
        expected = self.effective_wall_time.timestamp() + elapsed
        expected_wall = datetime.fromtimestamp(expected, tz=timezone.utc)
        behind_seconds = max(0.0, (expected_wall - observed).total_seconds())
        rollback_detected = behind_seconds > self.tolerance_seconds
        event = None

        if rollback_detected:
            next_effective = expected_wall
            if not self._rollback_active:
                event = {
                    "previous_logical_utc": self.effective_wall_time,
                    "observed_wall_utc": observed,
                    "rollback_seconds": behind_seconds,
                }
                self._rollback_active = True
        else:
            next_effective = max(expected_wall, observed)
            if observed >= expected_wall:
                self._rollback_active = False

        self.effective_wall_time = self.store.persist_clock_guard_observation(
            next_effective,
            rollback_event=event,
        )
        self._last_monotonic = monotonic_now
        return self._result(observed, rollback_detected, behind_seconds)

    def initial_observation(self) -> dict[str, Any]:
        """Return startup observation, including a rollback detected on reopen."""
        return dict(self._initial_result)

    def _result(self, observed: datetime, detected: bool, rollback_seconds: float) -> dict[str, Any]:
        local_time = self.effective_wall_time.astimezone()
        return {
            "observed_wall_utc": observed.isoformat(),
            "effective_wall_utc": self.effective_wall_time.isoformat(),
            "effective_local_day": local_time.date().isoformat(),
            "rollback_detected": detected,
            "rollback_seconds": rollback_seconds,
        }

    @staticmethod
    def _validate_wall(value: datetime) -> None:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ClockRollbackError("wall_now must include a timezone")

    @staticmethod
    def _validate_monotonic(value: float) -> None:
        if isinstance(value, bool) or not math.isfinite(value):
            raise ClockRollbackError("monotonic_now must be finite")
