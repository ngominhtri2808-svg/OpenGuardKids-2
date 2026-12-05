"""Drain the durable local event outbox after an acknowledged server batch."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from app.local_store import LocalStateStore
from app.schemas.event_batches import EventBatchResponse, MAX_EVENT_BATCH_SIZE


class EventSyncError(ValueError):
    """The server acknowledgement did not cover the submitted batch."""


@dataclass(frozen=True)
class EventSyncResult:
    submitted: int
    accepted: int
    duplicates: int
    removed_from_outbox: int
    idempotency_key: str | None


def idempotency_key_for_event_ids(event_ids: list[str]) -> str:
    """Build a stable opaque key for the exact outbox batch across retries."""
    if not event_ids or any(not isinstance(event_id, str) or not event_id for event_id in event_ids):
        raise ValueError("event_ids must be a non-empty list of non-empty strings")
    material = "\n".join(event_ids).encode("utf-8")
    return f"ogk1-{hashlib.sha256(material).hexdigest()}"


def synchronize_pending_events(
    store: LocalStateStore,
    send_batch: Callable[[list[dict[str, object]], str], EventBatchResponse | Mapping[str, object]],
    *,
    limit: int = MAX_EVENT_BATCH_SIZE,
) -> EventSyncResult:
    """Send a stable outbox slice; remove it only after a complete server ack.

    Any transport error or malformed/partial acknowledgement leaves queued
    events untouched so a later retry sends the same batch and idempotency key.
    """
    if not 1 <= limit <= MAX_EVENT_BATCH_SIZE:
        raise ValueError(f"limit must be between 1 and {MAX_EVENT_BATCH_SIZE}")
    batch = store.pending_events(limit)
    if not batch:
        return EventSyncResult(0, 0, 0, 0, None)

    event_ids = [str(item["event_id"]) for item in batch]
    events = [item["payload"] for item in batch]
    key = idempotency_key_for_event_ids(event_ids)
    raw_response = send_batch(events, key)
    try:
        response = (
            raw_response
            if isinstance(raw_response, EventBatchResponse)
            else EventBatchResponse.model_validate(raw_response)
        )
    except Exception as exc:
        raise EventSyncError("invalid_event_batch_acknowledgement") from exc

    if response.rejected or response.accepted + response.duplicates != len(batch):
        raise EventSyncError("incomplete_event_batch_acknowledgement")
    removed = store.remove_events(event_ids)
    return EventSyncResult(
        submitted=len(batch),
        accepted=response.accepted,
        duplicates=response.duplicates,
        removed_from_outbox=removed,
        idempotency_key=key,
    )
