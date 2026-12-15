"""Encrypted, transaction-bound audit records for parent configuration changes."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import Request
from sqlalchemy import ColumnElement, desc, or_, select
from sqlalchemy.orm import Session

from app.models import AuditRecord, Device, FalseBlockReport, Policy, UsageEvent
from app.security.data_cipher import DataCipher, EncryptedValue
from app.services.policies import decode_policy_payload


POLICY_SECTIONS = {
    "quota": "daily_quota",
    "schedule": "weekly_schedule",
    "applications": "application_policy",
    "catalog_application_hashes": "catalog_application_hashes",
    "domains": "domain_filter_policy",
    "categories": "category_filter",
    "safety": "safety_exception_policy",
    "review_unknown_domains": "review_unknown_domains",
}


def _json_snapshot(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def latest_policy_snapshot(
    session: Session,
    child_id: str,
    section: str,
    cipher: DataCipher,
) -> tuple[object | None, int | None]:
    """Return one decoded section and version from the latest signed policy."""
    policy = session.scalar(
        select(Policy)
        .where(Policy.child_id == child_id)
        .order_by(desc(Policy.version))
        .limit(1)
    )
    if policy is None:
        return None, None
    payload = decode_policy_payload(policy, data_cipher=cipher)
    return payload.get(POLICY_SECTIONS[section]), policy.version


def record_change(
    session: Session,
    *,
    cipher: DataCipher,
    request: Request,
    parent_id: str,
    action: str,
    object_type: str,
    object_id: str,
    before: object | None,
    after: object | None,
    created_at: datetime | None = None,
) -> AuditRecord:
    """Add an encrypted before/after and source-IP record to caller transaction."""
    peer = request.client.host if request.client else "unknown"
    encrypted_ip = cipher.encrypt_text(peer[:128], purpose="audit_records.ip")
    encrypted_before = cipher.encrypt_text(_json_snapshot(before), purpose="audit_records.before")
    encrypted_after = cipher.encrypt_text(_json_snapshot(after), purpose="audit_records.after")
    record = AuditRecord(
        actor_type="parent",
        actor_id=parent_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        parent_id=parent_id,
        ip_ciphertext=encrypted_ip.ciphertext,
        ip_nonce=encrypted_ip.nonce,
        before_ciphertext=encrypted_before.ciphertext,
        before_nonce=encrypted_before.nonce,
        after_ciphertext=encrypted_after.ciphertext,
        after_nonce=encrypted_after.nonce,
        value_key_id=cipher.key_id,
        created_at=created_at or datetime.now(timezone.utc),
    )
    session.add(record)
    session.flush()
    return record


def child_audit_scope(parent_id: str, child_id: str) -> ColumnElement[bool]:
    """Select every change about one child: the profile, its devices and its answered requests."""
    return (AuditRecord.parent_id == parent_id) & or_(
        AuditRecord.object_id == child_id,
        AuditRecord.object_id.in_(select(Device.id).where(Device.child_id == child_id)),
        AuditRecord.object_id.in_(
            select(UsageEvent.id).where(UsageEvent.child_id == child_id, UsageEvent.event_type == "unlock_request")
        ),
        AuditRecord.object_id.in_(select(FalseBlockReport.id).where(FalseBlockReport.child_id == child_id)),
    )


def decrypt_audit_value(cipher: DataCipher, ciphertext: bytes, nonce: bytes, key_id: str, *, field: str) -> str:
    return cipher.decrypt_text(
        EncryptedValue(ciphertext, nonce, key_id),
        purpose=f"audit_records.{field}",
    )
