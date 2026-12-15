"""Validated event ingestion before persistence."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from sqlalchemy.orm import Session

from app.models import Policy, UsageEvent
from app.schemas.events import UsageEventPayload


SubjectEncoder = Callable[[str], tuple[bytes, bytes, str]]


def persist_usage_event(
    session: Session,
    raw_payload: Mapping[str, object],
    *,
    encode_subject: SubjectEncoder,
) -> UsageEvent:
    """Validate the exact wire schema before adding any event row.

    The caller owns the transaction and must validate device/child ownership
    before calling this service. Pass ``DataCipher.encode_usage_subject`` to
    encrypt the subject with AES-GCM before persistence.
    """
    payload = UsageEventPayload.model_validate(raw_payload)
    ciphertext, nonce, key_id = encode_subject(payload.subject)
    # After a database restore a computer may still report rules the server no longer has.
    # Refusing the event would block that computer's whole queue.
    policy_id = payload.policy_id
    if policy_id is not None and session.get(Policy, policy_id) is None:
        policy_id = None
    row = UsageEvent(
        ts=payload.ts,
        device_id=payload.device_id,
        child_id=payload.child_id,
        event_type=payload.type,
        subject_ciphertext=ciphertext,
        subject_nonce=nonce,
        subject_key_id=key_id,
        duration_sec=payload.duration_sec,
        policy_id=policy_id,
    )
    session.add(row)
    session.flush()
    return row
