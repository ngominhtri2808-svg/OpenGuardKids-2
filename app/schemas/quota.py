"""Strict daily screen-time quota policy."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DailyQuotaPolicy(BaseModel):
    """Separate minute limits for weekdays and weekends."""

    model_config = ConfigDict(extra="forbid")

    weekday_minutes: int = Field(strict=True, ge=0, le=24 * 60)
    weekend_minutes: int = Field(strict=True, ge=0, le=24 * 60)
