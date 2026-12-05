"""Parent policy management contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DailyQuotaWriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekday_minutes: int = Field(strict=True, ge=0, le=1440)
    weekend_minutes: int = Field(strict=True, ge=0, le=1440)


class DailyQuotaWriteResponse(BaseModel):
    policy_id: str
    policy_version: int
    issued_at: datetime


class ParentChildSummary(BaseModel):
    child_id: str
    display_name: str
    device_count: int
