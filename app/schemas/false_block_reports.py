"""Request schema for a child asking a parent to review a blocked domain."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.events import is_second_level_domain


class FalseBlockReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=253)
    note: str = Field(default="", max_length=200)  # Optional words the child adds; cleaned when stored.

    @field_validator("domain")
    @classmethod
    def require_minimal_domain(cls, value: str) -> str:
        if not is_second_level_domain(value):
            raise ValueError("domain must be a lowercase canonical registrable domain")
        return value


class FalseBlockReportResponse(BaseModel):
    report_id: str
    status: str
    created_at: datetime
