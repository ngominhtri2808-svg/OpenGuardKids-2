"""Heartbeat request and response contract for enrolled agents."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_status: Literal["running", "degraded"]
    quota_used_seconds: int = Field(strict=True, ge=0)
    policy_version: int = Field(strict=True, ge=0)
    # Absent from older agents and while the filter is not expected to run. Never names an account.
    web_filter: Literal["on", "other_account", "unavailable"] | None = None


class PendingCommand(BaseModel):
    command_id: str
    type: Literal["lock", "unlock", "add_time_15m"]
    issued_at: datetime
    expires_at: datetime
    payload: dict[str, object]


class HeartbeatResponse(BaseModel):
    device_id: str
    child_id: str
    accepted_at: datetime
    reported_policy_version: int
    current_policy_version: int
    policy_update_available: bool
    pending_commands: list[PendingCommand]
