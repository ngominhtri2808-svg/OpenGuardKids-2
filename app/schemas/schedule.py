"""Strict 7-by-48 weekly allow/lock schedule."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator


class WeeklySchedule(BaseModel):
    """Seven rows from Monday through Sunday; each row has 48 half-hour cells."""

    model_config = ConfigDict(extra="forbid")

    days: list[list[StrictBool]] = Field(min_length=7, max_length=7)

    @field_validator("days")
    @classmethod
    def validate_cells(cls, days: list[list[StrictBool]]) -> list[list[StrictBool]]:
        if any(len(row) != 48 for row in days):
            raise ValueError("each weekday must define exactly 48 half-hour slots")
        return days
