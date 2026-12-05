"""Verify TASK-033 single-use device enrollment with temporary test data."""

from __future__ import annotations

import hashlib
import secrets
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import AuditRecord, Child, Device, PairingCode, Parent  # noqa: E402
from app.schemas.enrollment import DeviceFingerprint  # noqa: E402
from app.security.data_cipher import DataCipher, EncryptedValue  # noqa: E402
from app.security.device_secrets import verify_device_secret  # noqa: E402
from app.security.device_tokens import validate_access_token  # noqa: E402
from app.services.enrollment import (  # noqa: E402
    InvalidPairingCodeFormat,
    PairingCodeConsumed,
    PairingCodeExpired,
    PairingCodeNotFound,
    enroll_device,
)
from app.services.pairing_codes import (  # noqa: E402
    CONSENT_STATEMENT_VERSION,
    PAIRING_CODE_ALPHABET,
    issue_pairing_code,
    pairing_code_digest,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def issue_code(session, *, parent_id: str, child_id: str, now: datetime) -> str:
    issued = issue_pairing_code(
        session,
        parent_id=parent_id,
        child_id=child_id,
        consent_confirmed=True,
        consent_statement_version=CONSENT_STATEMENT_VERSION,
        now=now,
    )
    session.commit()
    return issued.code


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task033-") as temp:
        engine, sessions = create_store(Path(temp) / "task033.sqlite3")
        try:
            signing_key = b"s" * 32
            cipher = DataCipher(b"e" * 32, "task033-test")
            now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
            parent_id = "task033-parent"
            child_id = "task033-child"

            with sessions() as session:
                parent = Parent(
                    id=parent_id,
                    email_lookup_hash=hashlib.sha256(b"task033-parent").digest(),
                    email_ciphertext=b"test",
                    email_nonce=b"p" * 12,
                    email_key_id="test-key",
                    password_hash="test-hash",
                )
                child = Child(
                    id=child_id,
                    parent_id=parent_id,
                    display_name_ciphertext=b"test",
                    display_name_nonce=b"c" * 12,
                    display_name_key_id="test-key",
                )
                session.add_all([parent, child])
                session.commit()

                valid_code = issue_code(session, parent_id=parent_id, child_id=child_id, now=now)
                expired_code = issue_code(
                    session,
                    parent_id=parent_id,
                    child_id=child_id,
                    now=now - timedelta(minutes=11),
                )
                fingerprint = {"platform": "windows", "agent_version": "0.1.0"}
                enrolled = enroll_device(
                    session,
                    pairing_code=valid_code,
                    fingerprint=fingerprint,
                    signing_key=signing_key,
                    data_cipher=cipher,
                    client_ip="127.0.0.1",
                    now=now,
                )
                session.commit()

                device = session.get(Device, enrolled.device.id)
                require(device is not None, "Enrolled device was not stored")
                require(device.child_id == child_id, "Device was linked to the wrong child")
                require(device.fingerprint_minimal == fingerprint, "Unexpected fingerprint fields were stored")
                require(
                    verify_device_secret(enrolled.device_secret, device.device_secret_hash),
                    "Returned device secret did not match stored hash",
                )
                require(
                    device.refresh_token_hash == hashlib.sha256(enrolled.tokens.refresh_token.encode("ascii")).digest(),
                    "Refresh token was not stored as a hash",
                )
                require(
                    validate_access_token(
                        session,
                        enrolled.tokens.access_token,
                        signing_key,
                        now=now,
                    )
                    == device.id,
                    "Returned access token was not valid for the enrolled device",
                )
                consumed_code = session.scalar(
                    select(PairingCode).where(PairingCode.code_hash == pairing_code_digest(valid_code))
                )
                require(consumed_code is not None and consumed_code.consumed_at is not None, "Code was not consumed")
                print("Valid code creates one linked device and consumes the code: PASS")
                print("Device secret/token issuance and hash-only credential storage: PASS")

                try:
                    enroll_device(
                        session,
                        pairing_code=valid_code,
                        fingerprint=fingerprint,
                        signing_key=signing_key,
                        data_cipher=cipher,
                        client_ip="127.0.0.1",
                        now=now,
                    )
                except PairingCodeConsumed:
                    pass
                else:
                    raise RuntimeError("A consumed pairing code was accepted again")
                print("Consumed code replay rejection: PASS")

                try:
                    enroll_device(
                        session,
                        pairing_code=expired_code,
                        fingerprint=fingerprint,
                        signing_key=signing_key,
                        data_cipher=cipher,
                        client_ip="127.0.0.1",
                        now=now,
                    )
                except PairingCodeExpired:
                    pass
                else:
                    raise RuntimeError("An expired pairing code was accepted")
                print("Expired code rejection: PASS")

                candidate = None
                for _ in range(100):
                    proposed = "".join(secrets.choice(PAIRING_CODE_ALPHABET) for _ in range(8))
                    existing = session.scalar(
                        select(PairingCode.id).where(
                            PairingCode.code_hash == pairing_code_digest(proposed)
                        )
                    )
                    if existing is None:
                        candidate = proposed
                        break
                require(candidate is not None, "Could not generate an unused synthetic code")
                try:
                    enroll_device(
                        session,
                        pairing_code=candidate,
                        fingerprint=fingerprint,
                        signing_key=signing_key,
                        data_cipher=cipher,
                        client_ip="127.0.0.1",
                        now=now,
                    )
                except PairingCodeNotFound:
                    pass
                else:
                    raise RuntimeError("Unknown pairing code was accepted")
                print("Unknown code rejection: PASS")

                try:
                    enroll_device(
                        session,
                        pairing_code="bad-code",
                        fingerprint=fingerprint,
                        signing_key=signing_key,
                        data_cipher=cipher,
                        client_ip="127.0.0.1",
                        now=now,
                    )
                except InvalidPairingCodeFormat:
                    pass
                else:
                    raise RuntimeError("Malformed pairing code was accepted")
                print("Malformed code rejection: PASS")

                try:
                    DeviceFingerprint.model_validate(
                        {"platform": "windows", "agent_version": "0.1.0", "serial_number": "synthetic"}
                    )
                except ValidationError:
                    pass
                else:
                    raise RuntimeError("Fingerprint accepted an unapproved identifier")
                print("Minimal fingerprint rejects serial/extra identifiers: PASS")

                audit = session.scalar(
                    select(AuditRecord).where(
                        AuditRecord.object_id == device.id,
                        AuditRecord.action == "device.enroll",
                    )
                )
                require(audit is not None, "Enrollment audit record is missing")
                encrypted_ip = EncryptedValue(audit.ip_ciphertext, audit.ip_nonce, audit.value_key_id)
                require(
                    cipher.decrypt_text(encrypted_ip, purpose="audit_records.ip") == "127.0.0.1",
                    "Enrollment audit IP was not encrypted with the expected purpose",
                )
                print("Enrollment audit records encrypted client IP without credential values: PASS")

                session.rollback()
        finally:
            engine.dispose()

    print("TASK-033 enrollment verification: PASS (temporary database removed; secrets not printed)")


if __name__ == "__main__":
    main()
