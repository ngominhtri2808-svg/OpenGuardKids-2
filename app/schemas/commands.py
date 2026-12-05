"""WebSocket command and acknowledgement contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


CommandType = Literal["lock", "unlock", "add_time_15m"]
CommandAckStatus = Literal["received", "applied", "failed"]


class CommandAckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: CommandAckStatus


class CommandAckFrame(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command_id: str = Field(min_length=1, max_length=36)
    status: CommandAckStatus


class CommandMessage(BaseModel):
    type: Literal["command"] = "command"
    command_id: str
    command_type: CommandType
    issued_at: datetime
    expires_at: datetime
    payload: dict[str, object]


class CommandAckMessage(BaseModel):
    type: Literal["acknowledged"] = "acknowledged"
    command_id: str
    status: CommandAckStatus
