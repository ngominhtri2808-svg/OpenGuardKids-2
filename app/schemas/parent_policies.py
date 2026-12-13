"""Parent policy management contracts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.category_filter import CategoryFilterPolicy
from app.schemas.domains import DomainFilterPolicy
from app.schemas.safety import SafetyExceptionPolicy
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


class ProtectionWriteRequest(BaseModel):
    """Category rules (None turns them off) and sites that no rule may block."""

    model_config = ConfigDict(extra="forbid")

    category_filter: CategoryFilterPolicy | None
    school_portal_domains: list[str] = Field(max_length=100)
    rescue_service_domains: list[str] = Field(max_length=100)

    @model_validator(mode="after")
    def check_domains(self) -> ProtectionWriteRequest:
        SafetyExceptionPolicy(
            school_portal_domains=self.school_portal_domains, rescue_service_domains=self.rescue_service_domains,
        )
        return self


class DomainPreviewResponse(BaseModel):
    hostname: str
    action: str
    reason: str
    matched_domain: str


class ParentChildSummary(BaseModel):
    child_id: str
    display_name: str
    device_count: int


class ParentChildCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)


class ParentChildCreateResponse(BaseModel):
    child_id: str
    display_name: str
