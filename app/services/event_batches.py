"""Atomic event-batch ingestion with device-scoped idempotency."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models import EventBatchKey, UsageEvent
from app.schemas.event_batches import EventBatchResponse
from app.schemas.events import UsageEventPayload
from app.services.event_ingestion import SubjectEncoder, persist_usage_event


_IDEMPOTENCY_KEY = re.compile(r"\A[A-Za-z0-9._:-]{16,128}\Z")


class IdempotencyKeyError(ValueError):
    """The key is invalid or was reused for a different batch body."""


class EventBatchScopeError(ValueError):
    """At least one event is not owned by the authenticated device."""


@dataclass(frozen=True)
class EventBatchResult:
    accepted: int
    duplicates: int

    def response(self) -> EventBatchResponse:
        return EventBatchResponse(accepted=self.accepted, duplicates=self.duplicates, rejected=[])


def batch_fingerprint(events: Sequence[UsageEventPayload]) -> bytes:
    canonical = json.dumps(
        [event.model_dump(mode="json") for event in events],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).digest()


def ingest_event_batch(
    session: Session,
    events: Sequence[UsageEventPayload],
    *,
    device_id: str,
    child_id: str,
    idempotency_key: str,
    encode_subject: SubjectEncoder,
) -> EventBatchResult:
    """Persist a batch once; exact retries return a duplicate acknowledgement.

    The key hash and body digest are stored outside event payloads. A key is
    scoped to the authenticated device and cannot be reused for different data.
    The idempotency row and every event share the caller's database transaction.
    """
    if not isinstance(idempotency_key, str) or not _IDEMPOTENCY_KEY.fullmatch(idempotency_key):
        raise IdempotencyKeyError("invalid_idempotency_key")
    if not 1 <= len(events) <= 100:
        raise ValueError("event_batch_size_out_of_range")

    validated = [
        event if isinstance(event, UsageEventPayload) else UsageEventPayload.model_validate(event)
        for event in events
    ]
    if any(event.device_id != device_id or event.child_id != child_id for event in validated):
        raise EventBatchScopeError("event_device_or_child_mismatch")

    key_hash = hashlib.sha256(idempotency_key.encode("ascii")).digest()
    digest = batch_fingerprint(validated)
    insert_result = session.execute(
        sqlite_insert(EventBatchKey)
        .values(device_id=device_id, key_hash=key_hash, batch_digest=digest)
        .on_conflict_do_nothing(index_elements=["device_id", "key_hash"])
    )
    if insert_result.rowcount == 0:
        existing = session.scalar(
            select(EventBatchKey).where(
                EventBatchKey.device_id == device_id,
                EventBatchKey.key_hash == key_hash,
            )
        )
        if existing is None:
            raise RuntimeError("idempotency row disappeared during duplicate lookup")
        if existing.batch_digest != digest:
            raise IdempotencyKeyError("idempotency_key_reused_with_different_batch")
        return EventBatchResult(accepted=0, duplicates=len(validated))

    for event in validated:
        row = persist_usage_event(
            session,
            event.model_dump(mode="python"),
            encode_subject=encode_subject,
        )
        if not isinstance(row, UsageEvent):
            raise RuntimeError("event persistence returned an invalid row")
    session.flush()
    return EventBatchResult(accepted=len(validated), duplicates=0)
