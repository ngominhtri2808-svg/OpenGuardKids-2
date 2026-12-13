"""Consume a valid pairing code and create one device enrollment atomically."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuditRecord, Device, PairingCode, PairingConsent, new_id
from app.repositories import get_child_for_parent
from app.security.data_cipher import DataCipher
from app.security.device_secrets import issue_device_secret
from app.security.device_tokens import DeviceTokens, issue_device_tokens
from app.services.commands import queue_current_lock
from app.services.pairing_codes import (
    CONSENT_STATEMENT,
    CONSENT_STATEMENT_VERSION,
    normalize_pairing_code,
    pairing_code_digest,
)


class EnrollmentError(ValueError):
    """Base class for safe enrollment rejection reasons."""


class InvalidPairingCodeFormat(EnrollmentError):
    pass


class PairingCodeNotFound(EnrollmentError):
    pass


class PairingCodeExpired(EnrollmentError):
    pass


class PairingCodeConsumed(EnrollmentError):
    pass


class PairingConsentEvidenceMissing(EnrollmentError):
    pass


@dataclass(frozen=True)
class EnrolledDevice:
    device: Device
    device_secret: str
    tokens: DeviceTokens


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def enroll_device(
    session: Session,
    *,
    pairing_code: str,
    fingerprint: dict[str, str],
    signing_key: bytes,
    data_cipher: DataCipher,
    client_ip: str,
    now: datetime | None = None,
) -> EnrolledDevice:
    """Consume a valid code and create device, credentials, and encrypted audit row.

    The caller owns the transaction and must commit or roll back all changes.
    Plaintext credentials are returned once and are never written to the audit row.
    """
    normalized = normalize_pairing_code(pairing_code)
    if normalized is None:
        raise InvalidPairingCodeFormat("invalid_pairing_code_format")

    current = _utc(now or datetime.now(timezone.utc))
    code_row = session.scalar(
        select(PairingCode).where(PairingCode.code_hash == pairing_code_digest(normalized))
    )
    if code_row is None:
        raise PairingCodeNotFound("pairing_code_not_found")
    if code_row.consumed_at is not None:
        raise PairingCodeConsumed("pairing_code_consumed")
    if _utc(code_row.expires_at) <= current:
        raise PairingCodeExpired("pairing_code_expired")

    child = get_child_for_parent(session, code_row.created_by_parent_id, code_row.child_id)
    if child is None:
        raise PairingConsentEvidenceMissing("pairing_code_owner_mismatch")
    consent = session.scalar(
        select(PairingConsent).where(PairingConsent.pairing_code_id == code_row.id)
    )
    expected_consent_hash = hashlib.sha256(CONSENT_STATEMENT.encode("utf-8")).digest()
    if (
        consent is None
        or consent.parent_id != code_row.created_by_parent_id
        or consent.child_id != code_row.child_id
        or consent.statement_version != CONSENT_STATEMENT_VERSION
        or consent.statement_sha256 != expected_consent_hash
    ):
        raise PairingConsentEvidenceMissing("pairing_consent_evidence_missing")

    consumed = session.execute(
        update(PairingCode)
        .where(
            PairingCode.id == code_row.id,
            PairingCode.consumed_at.is_(None),
            PairingCode.expires_at > current,
        )
        .values(consumed_at=current),
        execution_options={"synchronize_session": False},
    )
    if consumed.rowcount != 1:
        session.refresh(code_row)
        if code_row.consumed_at is not None:
            raise PairingCodeConsumed("pairing_code_consumed")
        raise PairingCodeExpired("pairing_code_expired")

    device = Device(
        id=new_id(),
        child_id=child.id,
        fingerprint_minimal=dict(fingerprint),
        device_secret_hash=b"\x00" * 32,
        enrolled_at=current,
    )
    device_secret = issue_device_secret(device)
    session.add(device)
    session.flush()
    tokens = issue_device_tokens(session, device.id, signing_key, now=current)
    queue_current_lock(session, device, now=current)

    encrypted_ip = data_cipher.encrypt_text(client_ip, purpose="audit_records.ip")
    encrypted_after = data_cipher.encrypt_text(
        json.dumps(
            {"fingerprint": dict(fingerprint)},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ),
        purpose="audit_records.after",
    )
    session.add(
        AuditRecord(
            actor_type="device",
            actor_id=device.id,
            action="device.enroll",
            object_type="device",
            object_id=device.id,
            parent_id=code_row.created_by_parent_id,
            ip_ciphertext=encrypted_ip.ciphertext,
            ip_nonce=encrypted_ip.nonce,
            before_ciphertext=None,
            before_nonce=None,
            after_ciphertext=encrypted_after.ciphertext,
            after_nonce=encrypted_after.nonce,
            value_key_id=encrypted_ip.key_id,
            created_at=current,
        )
    )
    session.flush()
    return EnrolledDevice(device=device, device_secret=device_secret, tokens=tokens)
