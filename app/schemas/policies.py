"""Signed policy download response contract."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PolicyIntegrityEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key_id: str = Field(min_length=1, max_length=64)
    algorithm: Literal["Ed25519"]
    signature: str = Field(min_length=1, max_length=256)


class PolicyDownloadResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str = Field(min_length=1, max_length=36)
    child_id: str = Field(min_length=1, max_length=36)
    device_id: str = Field(min_length=1, max_length=36)
    policy_version: int = Field(strict=True, ge=1)
    issued_at: datetime
    expires_at: datetime | None
    payload: dict[str, object]
    integrity: PolicyIntegrityEnvelope
