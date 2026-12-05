"""Produce one-time warnings at 10, 5, and 1 minutes before quota expiry."""

from __future__ import annotations

from dataclasses import dataclass, field


WARNING_THRESHOLDS_SECONDS = (10 * 60, 5 * 60, 60)
WARNING_MINUTES = {600: 10, 300: 5, 60: 1}


@dataclass
class QuotaWarningTracker:
    """Detect threshold crossings and avoid duplicate warnings in one run."""

    _policy_revision: int | None = None
    _last_remaining: int | None = None
    _fired: set[int] = field(default_factory=set)

    def update(self, remaining_seconds: int | None, *, policy_revision: int | None) -> list[int]:
        if remaining_seconds is None:
            self._last_remaining = None
            return []
        if isinstance(remaining_seconds, bool) or not isinstance(remaining_seconds, int) or remaining_seconds < 0:
            raise ValueError("remaining_seconds must be a nonnegative integer or None")
        if policy_revision is not None and (
            isinstance(policy_revision, bool)
            or not isinstance(policy_revision, int)
            or policy_revision < 0
        ):
            raise ValueError("policy_revision must be a nonnegative integer or None")

        if self._policy_revision != policy_revision:
            self._policy_revision = policy_revision
            self._fired.clear()
            self._last_remaining = None

        previous = self._last_remaining
        if previous is not None and remaining_seconds > previous:
            # A time extension or reset starts a new warning countdown.
            self._fired.clear()
            self._last_remaining = remaining_seconds
            return []

        due: list[int] = []
        for threshold in WARNING_THRESHOLDS_SECONDS:
            crossed = (
                remaining_seconds <= threshold
                if previous is None
                else previous > threshold >= remaining_seconds
            )
            if crossed and threshold not in self._fired:
                self._fired.add(threshold)
                due.append(WARNING_MINUTES[threshold])
        self._last_remaining = remaining_seconds
        return due


def warning_text(minutes_remaining: int) -> str:
    if minutes_remaining not in {1, 5, 10}:
        raise ValueError("minutes_remaining must be 1, 5, or 10")
    return f"Còn {minutes_remaining} phút trước khi hết thời gian sử dụng hôm nay."
