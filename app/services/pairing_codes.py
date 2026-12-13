"""Issue short-lived, one-time pairing codes with consent evidence."""

from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PairingCode, PairingConsent
from app.models import new_id
from app.repositories import get_child_for_parent

PAIRING_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PAIRING_CODE_LENGTH = 8
PAIRING_CODE_TTL = timedelta(minutes=10)
CONSENT_STATEMENT_VERSION = "device-pairing-v3"
CONSENT_STATEMENT = (
    "Tôi xác nhận mình là cha, mẹ hoặc người giám hộ có quyền quản lý hồ sơ trẻ đang chọn, "
    "và đồng ý ghép nối một thiết bị với hồ sơ đó. Tôi hiểu mã ghép đôi chỉ dùng một lần "
    "và hết hạn sau 10 phút. Sau khi ghép, OpenGuard Kids tính thời gian dùng máy, ghi tên "
    "ứng dụng con đang dùng và tên miền đã mở để làm báo cáo, và chặn theo luật tôi đặt. Phần mềm "
    "không ghi địa chỉ trang đầy đủ, nội dung, tin nhắn, phím gõ hay ảnh màn hình. Con thấy biểu "
    "tượng trên khay và xem được báo cáo của mình; tôi sẽ nói cho con biết."
)
_PAIRING_CODE_PATTERN = re.compile(rf"\A[{PAIRING_CODE_ALPHABET}]{{{PAIRING_CODE_LENGTH}}}\Z")


class PairingConsentRequired(ValueError):
    """Raised unless the caller confirms the current pairing consent statement."""


class ChildNotOwnedByParent(LookupError):
    """Raised when the selected child is absent or belongs to another parent."""


@dataclass(frozen=True)
class IssuedPairingCode:
    code: str
    record: PairingCode
    consent: PairingConsent


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _code_digest(code: str) -> bytes:
    return hashlib.sha256(code.encode("ascii")).digest()


def normalize_pairing_code(code: str) -> str | None:
    """Return the canonical code only if it uses the approved ASCII alphabet."""
    if not isinstance(code, str) or not code.isascii():
        return None
    normalized = code.strip().upper()
    return normalized if _PAIRING_CODE_PATTERN.fullmatch(normalized) else None


def pairing_code_digest(code: str) -> bytes:
    """Return the at-rest digest for a canonical pairing code."""
    normalized = normalize_pairing_code(code)
    if normalized is None:
        raise ValueError("invalid_pairing_code_format")
    return _code_digest(normalized)


def issue_pairing_code(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    consent_confirmed: bool,
    consent_statement_version: str,
    now: datetime | None = None,
) -> IssuedPairingCode:
    """Issue a code only for an owned child and explicit current consent.

    The caller owns the database transaction and must commit the returned rows.
    The plaintext code is returned once; only its SHA-256 digest is persisted.
    """
    if consent_confirmed is not True:
        raise PairingConsentRequired("parental consent confirmation is required")
    if consent_statement_version != CONSENT_STATEMENT_VERSION:
        raise PairingConsentRequired("the consent statement version is outdated")
    if get_child_for_parent(session, parent_id, child_id) is None:
        raise ChildNotOwnedByParent("child profile was not found for this parent")

    created_at = now or _utc_now()
    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("now must include a timezone")
    created_at = created_at.astimezone(timezone.utc)
    code = "".join(secrets.choice(PAIRING_CODE_ALPHABET) for _ in range(PAIRING_CODE_LENGTH))
    record = PairingCode(
        id=new_id(),
        child_id=child_id,
        created_by_parent_id=parent_id,
        code_hash=_code_digest(code),
        created_at=created_at,
        expires_at=created_at + PAIRING_CODE_TTL,
    )
    consent = PairingConsent(
        pairing_code_id=record.id,
        parent_id=parent_id,
        child_id=child_id,
        statement_version=CONSENT_STATEMENT_VERSION,
        statement_sha256=hashlib.sha256(CONSENT_STATEMENT.encode("utf-8")).digest(),
        consented_at=created_at,
    )
    session.add_all([record, consent])
    session.flush()
    return IssuedPairingCode(code=code, record=record, consent=consent)


def find_active_pairing_code(
    session: Session,
    code: str,
    *,
    now: datetime | None = None,
) -> PairingCode | None:
    """Find a matching code only while it is unexpired and unconsumed."""
    normalized = normalize_pairing_code(code)
    if normalized is None:
        return None
    current_time = now or _utc_now()
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("now must include a timezone")
    current_time = current_time.astimezone(timezone.utc)
    row = session.scalar(
        select(PairingCode).where(PairingCode.code_hash == pairing_code_digest(normalized))
    )
    if row is None or row.consumed_at is not None:
        return None
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= current_time:
        return None
    return row
