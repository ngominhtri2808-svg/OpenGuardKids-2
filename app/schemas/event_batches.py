"""Wire contracts for idempotent device event batches."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.events import UsageEventPayload


MAX_EVENT_BATCH_SIZE = 100


class EventBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[UsageEventPayload] = Field(min_length=1, max_length=MAX_EVENT_BATCH_SIZE)


class RejectedEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0)
    code: str = Field(min_length=1, max_length=64)


class EventBatchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accepted: int = Field(ge=0)
    duplicates: int = Field(ge=0)
    rejected: list[RejectedEvent] = Field(default_factory=list)
