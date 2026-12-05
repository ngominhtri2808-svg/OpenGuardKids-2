"""Verify AES-GCM encryption of sensitive fields and tamper detection."""

from __future__ import annotations

import base64
import hashlib
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from app.database import create_store  # noqa: E402
from app.models import AuditRecord, Child, Device, Parent, Policy, UsageEvent  # noqa: E402
from app.security.data_cipher import (  # noqa: E402
    CiphertextIntegrityError,
    DataCipher,
    EncryptedValue,
    KEY_ENV,
    KEY_ID_ENV,
)
from app.services.event_ingestion import persist_usage_event  # noqa: E402


def expect_integrity_error(call, expected: str) -> None:
    try:
        call()
    except CiphertextIntegrityError as exc:
        if str(exc) != expected:
            raise RuntimeError(f"Expected {expected}, got {exc}") from exc
    else:
        raise RuntimeError(f"Expected CiphertextIntegrityError({expected})")


def main() -> None:
    key = bytes(range(32))
    cipher = DataCipher.from_environment(
        {KEY_ENV: base64.b64encode(key).decode("ascii"), KEY_ID_ENV: "test-key-v1"}
    )
    values = {
        "email": cipher.encrypt_text("parent-private@example.invalid", purpose="parents.email"),
        "child": cipher.encrypt_text("Synthetic Child", purpose="children.display_name"),
        "policy": cipher.encrypt_text('{"daily_minutes":60}', purpose="policies.payload"),
        "ip": cipher.encrypt_text("192.0.2.25", purpose="audit_records.ip"),
        "before": cipher.encrypt_text('{"limit":30}', purpose="audit_records.before"),
        "after": cipher.encrypt_text('{"limit":60}', purpose="audit_records.after"),
    }
    with tempfile.TemporaryDirectory(prefix="openguard-task021-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task021-check.db")
        try:
            with sessions.begin() as db:
                parent = Parent(
                    email_lookup_hash=hashlib.sha256(b"parent-private@example.invalid").digest(),
                    email_ciphertext=values["email"].ciphertext,
                    email_nonce=values["email"].nonce,
                    email_key_id=values["email"].key_id,
                    password_hash="synthetic-password-hash",
                )
                db.add(parent)
                db.flush()
                child = Child(
                    parent_id=parent.id,
                    display_name_ciphertext=values["child"].ciphertext,
                    display_name_nonce=values["child"].nonce,
                    display_name_key_id=values["child"].key_id,
                )
                db.add(child)
                db.flush()
                device = Device(
                    child_id=child.id,
                    fingerprint_minimal={"os": "test"},
                    device_secret_hash=b"d" * 32,
                )
                db.add(device)
                db.flush()
                policy_payload = values["policy"]
                policy = Policy(
                    child_id=child.id,
                    version=1,
                    payload_ciphertext=policy_payload.ciphertext,
                    payload_nonce=policy_payload.nonce,
                    payload_key_id=policy_payload.key_id,
                    signature_algorithm="HMAC-SHA256",
                    signature_key_id="test-sign-key",
                    signature=b"s" * 32,
                )
                db.add(policy)
                db.flush()
                audit = AuditRecord(
                    actor_type="parent",
                    actor_id=parent.id,
                    action="policy.update",
                    object_type="policy",
                    object_id=policy.id,
                    ip_ciphertext=values["ip"].ciphertext,
                    ip_nonce=values["ip"].nonce,
                    before_ciphertext=values["before"].ciphertext,
                    before_nonce=values["before"].nonce,
                    after_ciphertext=values["after"].ciphertext,
                    after_nonce=values["after"].nonce,
                    value_key_id=cipher.key_id,
                )
                db.add(audit)
                event = persist_usage_event(
                    db,
                    {
                        "ts": datetime.now(timezone.utc).isoformat(),
                        "device_id": device.id,
                        "child_id": child.id,
                        "type": "domain_query",
                        "subject": "example.invalid",
                        "duration_sec": None,
                        "policy_id": policy.id,
                    },
                    encode_subject=cipher.encode_usage_subject,
                )
                ids = (parent.id, child.id, policy.id, audit.id, event.id)

            plaintexts = [
                b"parent-private@example.invalid",
                b"Synthetic Child",
                b'{"daily_minutes":60}',
                b"example.invalid",
                b"192.0.2.25",
                b'{"limit":30}',
                b'{"limit":60}',
            ]
            with engine.connect() as connection:
                for table in ("parents", "children", "policies", "usage_events", "audit_records"):
                    rows = connection.exec_driver_sql(f"SELECT * FROM {table}").all()
                    stored = repr(rows).encode("utf-8")
                    if any(value in stored for value in plaintexts):
                        raise RuntimeError(f"Plaintext found in sensitive database columns in {table}")
            print("Sensitive fields stored without plaintext: PASS")

            with sessions() as db:
                parent = db.get(Parent, ids[0])
                child = db.get(Child, ids[1])
                policy = db.get(Policy, ids[2])
                audit = db.get(AuditRecord, ids[3])
                event = db.scalar(select(UsageEvent).where(UsageEvent.id == ids[4]))
                decrypt = lambda ct, nonce, key_id, purpose: cipher.decrypt_text(
                    EncryptedValue(ct, nonce, key_id), purpose=purpose
                )
                if decrypt(parent.email_ciphertext, parent.email_nonce, parent.email_key_id, "parents.email") != "parent-private@example.invalid":
                    raise RuntimeError("Parent email decrypt mismatch")
                if decrypt(child.display_name_ciphertext, child.display_name_nonce, child.display_name_key_id, "children.display_name") != "Synthetic Child":
                    raise RuntimeError("Child name decrypt mismatch")
                if decrypt(policy.payload_ciphertext, policy.payload_nonce, policy.payload_key_id, "policies.payload") != '{"daily_minutes":60}':
                    raise RuntimeError("Policy decrypt mismatch")
                if decrypt(event.subject_ciphertext, event.subject_nonce, event.subject_key_id, "usage_events.subject") != "example.invalid":
                    raise RuntimeError("Event subject decrypt mismatch")
                if decrypt(audit.ip_ciphertext, audit.ip_nonce, audit.value_key_id, "audit_records.ip") != "192.0.2.25":
                    raise RuntimeError("Audit IP decrypt mismatch")
                if decrypt(audit.before_ciphertext, audit.before_nonce, audit.value_key_id, "audit_records.before") != '{"limit":30}':
                    raise RuntimeError("Audit before decrypt mismatch")
                if decrypt(audit.after_ciphertext, audit.after_nonce, audit.value_key_id, "audit_records.after") != '{"limit":60}':
                    raise RuntimeError("Audit after decrypt mismatch")
            print("AES-GCM round-trip for all selected sensitive fields: PASS")

            tampered = bytearray(values["email"].ciphertext)
            tampered[0] ^= 1
            expect_integrity_error(
                lambda: cipher.decrypt_text(
                    EncryptedValue(bytes(tampered), values["email"].nonce, values["email"].key_id),
                    purpose="parents.email",
                ),
                "ciphertext_integrity_failed",
            )
            expect_integrity_error(
                lambda: cipher.decrypt_text(values["email"], purpose="children.display_name"),
                "ciphertext_integrity_failed",
            )
            print("Tamper and purpose/AAD substitution detection: PASS")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-021 encryption verification: PASS")


if __name__ == "__main__":
    main()
