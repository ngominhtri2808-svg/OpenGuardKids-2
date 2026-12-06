"""Parent policy management contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.domains import DomainFilterPolicy
from app.schemas.schedule import WeeklySchedule


class DailyQuotaWriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekday_minutes: int = Field(strict=True, ge=0, le=1440)
    weekend_minutes: int = Field(strict=True, ge=0, le=1440)


class DailyQuotaWriteResponse(BaseModel):
    policy_id: str
    policy_version: int
    issued_at: datetime


class WeeklyScheduleWriteResponse(BaseModel):
    policy_id: str
    policy_version: int
    issued_at: datetime


class ApplicationPolicyWriteResponse(BaseModel):
    policy_id: str
    policy_version: int
    issued_at: datetime


class DomainFilterPolicyWriteResponse(BaseModel):
    policy_id: str
    policy_version: int
    issued_at: datetime


class DomainPreviewResponse(BaseModel):
    hostname: str
    action: str
    reason: str
    matched_domain: str


class ParentChildSummary(BaseModel):
    child_id: str
    display_name: str
    device_count: int
