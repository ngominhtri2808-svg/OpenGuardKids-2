"""RFC 6238 compatible six-digit TOTP with encrypted enrollment state."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, delete, or_, update
from sqlalchemy.orm import Session

from app.models import AuthSession, ParentRecoveryCode, ParentTotp
from app.security.data_cipher import DataCipher, EncryptedValue


STEP_SECONDS = 30
CODE_DIGITS = 6
WINDOW_STEPS = 1
SETUP_TTL = timedelta(minutes=10)
LOCKOUT = timedelta(minutes=15)
MAX_FAILURES = 5
_CODE_PATTERN = re.compile(r"^[0-9]{6}$")


class TotpError(ValueError):
    def __init__(self, code: str, *, retry_after_seconds: int = 0) -> None:
        super().__init__(code)
        self.retry_after_seconds = retry_after_seconds


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def generate_secret() -> str:
    """Produce a 160-bit Base32 secret without storing or logging the plaintext."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _secret_bytes(secret: str) -> bytes:
    if not isinstance(secret, str) or len(secret) != 32 or not re.fullmatch(r"[A-Z2-7]{32}", secret):
        raise ValueError("invalid_totp_secret")
    return base64.b32decode(secret)


def code_for_step(secret: str, step: int) -> str:
    if isinstance(step, bool) or not isinstance(step, int) or step < 0:
        raise ValueError("invalid_totp_step")
    mac = hmac.new(_secret_bytes(secret), step.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    number = int.from_bytes(mac[offset:offset + 4], "big") & 0x7FFFFFFF
    return f"{number % (10 ** CODE_DIGITS):0{CODE_DIGITS}d}"


def matching_step(secret: str, code: str | None, *, now: datetime) -> int | None:
    if not isinstance(code, str) or not _CODE_PATTERN.fullmatch(code):
        return None
    current = int(_utc(now).timestamp()) // STEP_SECONDS
    matches = [
        step for step in range(max(0, current - WINDOW_STEPS), current + WINDOW_STEPS + 1)
        if hmac.compare_digest(code_for_step(secret, step), code)
    ]
    return max(matches) if matches else None


def begin_enrollment(db: Session, *, parent_id: str, cipher: DataCipher, now: datetime) -> str:
    current = _utc(now)
    existing = db.get(ParentTotp, parent_id)
    if existing is not None and existing.enabled_at is not None:
        raise TotpError("totp_already_enabled")
    secret = generate_secret()
    encrypted = cipher.encrypt_text(secret, purpose="parent_totp.secret")
    if existing is None:
        existing = ParentTotp(parent_id=parent_id)
        db.add(existing)
    existing.secret_ciphertext = encrypted.ciphertext
    existing.secret_nonce = encrypted.nonce
    existing.secret_key_id = encrypted.key_id
    existing.pending_expires_at = current + SETUP_TTL
    existing.enabled_at = None
    existing.last_used_step = None
    existing.failed_attempts = 0
    existing.locked_until = None
    db.flush()
    return secret


def _read_secret(row: ParentTotp, cipher: DataCipher) -> str:
    return cipher.decrypt_text(
        EncryptedValue(row.secret_ciphertext, row.secret_nonce, row.secret_key_id),
        purpose="parent_totp.secret",
    )


def verify_and_consume(
    db: Session, *, row: ParentTotp, code: str | None, cipher: DataCipher,
    now: datetime, require_enabled: bool, recovery_code: str | None = None,
) -> int | None:
    current = _utc(now)
    if require_enabled:
        if row.enabled_at is None:
            raise TotpError("totp_not_enabled")
    elif row.enabled_at is not None or row.pending_expires_at is None or _utc(row.pending_expires_at) <= current:
        raise TotpError("totp_setup_expired")
    if row.locked_until is not None and _utc(row.locked_until) > current:
        remaining = int((_utc(row.locked_until) - current).total_seconds()) + 1
        raise TotpError("totp_temporarily_locked", retry_after_seconds=remaining)

    if require_enabled and recovery_code is not None:
        normalized = re.sub(r"[-\s]", "", recovery_code).upper()
        if re.fullmatch(r"[0-9A-F]{20}", normalized):
            digest = _recovery_digest(cipher, row.parent_id, normalized)
            claimed = db.execute(delete(ParentRecoveryCode).where(
                ParentRecoveryCode.parent_id == row.parent_id,
                ParentRecoveryCode.digest == digest,
            ))
            if claimed.rowcount == 1:
                row.failed_attempts = 0
                row.locked_until = None
                db.flush()
                return
        step = None
    else:
        step = matching_step(_read_secret(row, cipher), code, now=current)
    if step is None or (row.last_used_step is not None and step <= row.last_used_step):
        # Atomic SQL update keeps failures durable even when the route returns 401.
        expired = ParentTotp.locked_until <= current
        failures = case((expired, 0), else_=ParentTotp.failed_attempts) + 1
        db.execute(
            update(ParentTotp)
            .where(ParentTotp.parent_id == row.parent_id)
            .values(failed_attempts=failures,
                    locked_until=case((failures >= MAX_FAILURES, current + LOCKOUT), else_=None))
            .execution_options(synchronize_session=False)
        )
        db.expire(row)
        db.flush()
        raise TotpError("invalid_or_expired_totp", retry_after_seconds=int(LOCKOUT.total_seconds()) if row.locked_until else 0)

    claimed = db.execute(
        update(ParentTotp)
        .where(
            ParentTotp.parent_id == row.parent_id,
            or_(ParentTotp.last_used_step.is_(None), ParentTotp.last_used_step < step),
        )
        .values(last_used_step=step, failed_attempts=0, locked_until=None)
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        raise TotpError("invalid_or_expired_totp")
    db.expire(row)
    db.flush()
    return step


def _recovery_digest(cipher: DataCipher, parent_id: str, normalized: str) -> bytes:
    return cipher.lookup_digest(f"{parent_id}:{normalized}", purpose="parent_totp.recovery")


def replace_recovery_codes(db: Session, parent_id: str, cipher: DataCipher) -> list[str]:
    db.execute(delete(ParentRecoveryCode).where(ParentRecoveryCode.parent_id == parent_id))
    codes = [secrets.token_hex(10).upper() for _ in range(10)]
    db.add_all(ParentRecoveryCode(parent_id=parent_id, digest=_recovery_digest(cipher, parent_id, code))
               for code in codes)
    return ["-".join(code[start:start + 4] for start in range(0, len(code), 4)) for code in codes]


def remove_totp(db: Session, parent_id: str, now: datetime) -> None:
    db.execute(delete(ParentRecoveryCode).where(ParentRecoveryCode.parent_id == parent_id))
    db.execute(delete(ParentTotp).where(ParentTotp.parent_id == parent_id))
    db.execute(update(AuthSession).where(AuthSession.parent_id == parent_id, AuthSession.revoked_at.is_(None))
               .values(revoked_at=_utc(now)).execution_options(synchronize_session=False))


def confirm_enrollment(db: Session, *, parent_id: str, code: str, cipher: DataCipher, now: datetime) -> None:
    row = db.get(ParentTotp, parent_id)
    if row is None:
        raise TotpError("totp_setup_missing")
    verify_and_consume(db, row=row, code=code, cipher=cipher, now=now, require_enabled=False)
    row.enabled_at = _utc(now)
    row.pending_expires_at = None
    db.flush()
    db.execute(
        update(AuthSession)
        .where(AuthSession.parent_id == parent_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=_utc(now))
        .execution_options(synchronize_session=False)
    )
    db.expire_all()
    db.flush()
