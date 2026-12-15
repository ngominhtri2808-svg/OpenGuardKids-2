"""Parent decision and device response contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class RequestDecisionResponse(BaseModel):
    decision_id: str
    decision: Literal["approved", "rejected"]
    message: str


class DeviceRequestResponse(BaseModel):
    decision_id: str
    request_type: Literal["extra_time", "false_block", "opinion"]
    decision: Literal["approved", "rejected", "replied"]
    message: str
    created_at: datetime


class DeviceRequestResponses(BaseModel):
    responses: list[DeviceRequestResponse]
    recipient: str = "Bố mẹ"
