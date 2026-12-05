"""Minimal device enrollment request/response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DeviceFingerprint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Literal["windows"]
    agent_version: str = Field(
        min_length=1,
        max_length=32,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,31}$",
    )


class AgentEnrollmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=32)
    device_fingerprint: DeviceFingerprint


class AgentEnrollmentResponse(BaseModel):
    device_id: str
    child_id: str
    device_secret: str
    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime
