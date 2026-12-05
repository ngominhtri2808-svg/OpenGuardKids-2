"""Verify ownership scoping across repositories with two synthetic families."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import (  # noqa: E402
    AuditRecord,
    Child,
    Command,
    Device,
    EventBatchKey,
    PairingCode,
    Parent,
    Policy,
    UsageEvent,
)
from app.repositories import (  # noqa: E402
    get_child_for_parent,
    get_command_for_parent,
    get_device_for_parent,
    get_pairing_code_for_parent,
    get_policy_for_parent,
    get_usage_event_for_parent,
    list_audit_for_parent,
    list_commands_for_parent,
    list_devices_for_parent,
    list_event_batch_keys_for_parent,
    list_pairing_codes_for_parent,
    list_policies_for_parent,
    list_usage_events_for_parent,
)


def make_parent(number: int) -> Parent:
    return Parent(
        email_lookup_hash=bytes([number]) * 32,
        email_ciphertext=f"cipher-email-{number}".encode(),
        email_nonce=bytes([number]) * 12,
        email_key_id="test-key",
        password_hash="synthetic-password-hash",
    )


def main() -> None:
    now = datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory(prefix="openguard-task024-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task024-check.db")
        try:
            with sessions.begin() as db:
                parents = [make_parent(1), make_parent(2)]
                db.add_all(parents)
                db.flush()
                children: list[Child] = []
                devices: list[Device] = []
                policies: list[Policy] = []
                events: list[UsageEvent] = []
                commands: list[Command] = []
                codes: list[PairingCode] = []
                audits: list[AuditRecord] = []
                batch_keys: list[EventBatchKey] = []

                for index, parent in enumerate(parents, start=1):
                    child = Child(
                        parent_id=parent.id,
                        display_name_ciphertext=f"cipher-child-{index}".encode(),
                        display_name_nonce=bytes([index]) * 12,
                        display_name_key_id="test-key",
                    )
                    db.add(child)
                    db.flush()
                    device = Device(
                        child_id=child.id,
                        fingerprint_minimal={"os": "synthetic"},
                        device_secret_hash=bytes([index + 10]) * 32,
                    )
                    db.add(device)
                    db.flush()
                    policy = Policy(
                        child_id=child.id,
                        version=1,
                        payload_ciphertext=b"encrypted-policy",
                        payload_nonce=bytes([index + 20]) * 12,
                        payload_key_id="test-key",
                        signature_algorithm="HMAC-SHA256",
                        signature_key_id="test-signing-key",
                        signature=b"s" * 32,
                    )
                    db.add(policy)
                    db.flush()
                    event = UsageEvent(
                        ts=now,
                        device_id=device.id,
                        child_id=child.id,
                        event_type="app_start",
                        subject_ciphertext=b"encrypted-subject",
                        subject_nonce=bytes([index + 30]) * 12,
                        subject_key_id="test-key",
                        duration_sec=1,
                        policy_id=policy.id,
                    )
                    command = Command(
                        child_id=child.id,
                        device_id=device.id,
                        command_type="lock",
                        payload={},
                        status="pending",
                        expires_at=now + timedelta(minutes=5),
                    )
                    code = PairingCode(
                        child_id=child.id,
                        created_by_parent_id=parent.id,
                        code_hash=bytes([index + 40]) * 32,
                        expires_at=now + timedelta(minutes=10),
                    )
                    audit = AuditRecord(
                        actor_type="parent",
                        actor_id=parent.id,
                        action="policy.update",
                        object_type="policy",
                        object_id=policy.id,
                        parent_id=parent.id,
                        ip_ciphertext=b"encrypted-ip",
                        ip_nonce=bytes([index + 50]) * 12,
                        before_ciphertext=None,
                        before_nonce=None,
                        after_ciphertext=b"encrypted-after",
                        after_nonce=bytes([index + 60]) * 12,
                        value_key_id="test-key",
                    )
                    batch_key = EventBatchKey(
                        device_id=device.id,
                        key_hash=bytes([index + 70]) * 32,
                        batch_digest=bytes([index + 80]) * 32,
                    )
                    db.add_all([event, command, code, audit, batch_key])
                    db.flush()
                    children.append(child)
                    devices.append(device)
                    policies.append(policy)
                    events.append(event)
                    commands.append(command)
                    codes.append(code)
                    audits.append(audit)
                    batch_keys.append(batch_key)

                # Legacy/unscoped audit rows must remain invisible to family queries.
                unscoped_audit = AuditRecord(
                    actor_type="system",
                    actor_id="system",
                    action="maintenance",
                    object_type="system",
                    object_id="system",
                    parent_id=None,
                    ip_ciphertext=b"encrypted-ip",
                    ip_nonce=b"z" * 12,
                    before_ciphertext=None,
                    before_nonce=None,
                    after_ciphertext=None,
                    after_nonce=None,
                    value_key_id="test-key",
                )
                db.add(unscoped_audit)

                # Valid foreign keys can still point to mismatched child/device pairs;
                # ownership queries must fail closed on these inconsistent rows.
                cross_event = UsageEvent(
                    ts=now,
                    device_id=devices[1].id,
                    child_id=children[0].id,
                    event_type="app_start",
                    subject_ciphertext=b"encrypted-mismatch",
                    subject_nonce=b"m" * 12,
                    subject_key_id="test-key",
                    duration_sec=1,
                    policy_id=policies[0].id,
                )
                cross_command = Command(
                    child_id=children[0].id,
                    device_id=devices[1].id,
                    command_type="lock",
                    payload={},
                    status="pending",
                    expires_at=now + timedelta(minutes=5),
                )
                cross_code = PairingCode(
                    child_id=children[1].id,
                    created_by_parent_id=parents[0].id,
                    code_hash=b"q" * 32,
                    expires_at=now + timedelta(minutes=10),
                )
                db.add_all([cross_event, cross_command, cross_code])
                db.flush()

            parent_a, parent_b = parents
            child_a, child_b = children
            device_a, device_b = devices
            policy_a, policy_b = policies
            event_a, event_b = events
            command_a, command_b = commands
            code_a, code_b = codes

            with sessions() as db:
                check = lambda condition, message: (_ for _ in ()).throw(RuntimeError(message)) if not condition else None
                check(get_child_for_parent(db, parent_a.id, child_a.id) is not None, "Owner child lookup failed")
                check(get_child_for_parent(db, parent_a.id, child_b.id) is None, "Foreign child leaked")
                check(get_device_for_parent(db, parent_a.id, device_b.id) is None, "Foreign device leaked")
                check(len(list_devices_for_parent(db, parent_a.id)) == 1, "Device list scope incorrect")
                check(get_policy_for_parent(db, parent_a.id, policy_b.id) is None, "Foreign policy leaked")
                check(list_policies_for_parent(db, parent_a.id, child_id=child_b.id) == [], "Foreign child policy filter leaked")
                check(get_usage_event_for_parent(db, parent_a.id, event_b.id) is None, "Foreign event leaked")
                check(get_usage_event_for_parent(db, parent_a.id, cross_event.id) is None, "Mismatched child/device event leaked")
                check(list_usage_events_for_parent(db, parent_a.id, device_id=device_b.id) == [], "Foreign device events leaked")
                check(get_command_for_parent(db, parent_a.id, command_b.id) is None, "Foreign command leaked")
                check(get_command_for_parent(db, parent_a.id, cross_command.id) is None, "Mismatched child/device command leaked")
                check(list_commands_for_parent(db, parent_a.id, child_id=child_b.id) == [], "Foreign child commands leaked")
                check(get_pairing_code_for_parent(db, parent_a.id, code_b.id) is None, "Foreign pairing code leaked")
                check(get_pairing_code_for_parent(db, parent_a.id, cross_code.id) is None, "Mismatched pairing-code child leaked")
                check(len(list_pairing_codes_for_parent(db, parent_a.id)) == 1, "Pairing code list scope incorrect")
                check(len(list_event_batch_keys_for_parent(db, parent_a.id)) == 1, "Batch key ownership scope incorrect")
                owner_a_audit = list_audit_for_parent(db, parent_a.id)
                owner_b_audit = list_audit_for_parent(db, parent_b.id)
                check([row.id for row in owner_a_audit] == [audits[0].id], "Parent A audit scope incorrect")
                check([row.id for row in owner_b_audit] == [audits[1].id], "Parent B audit scope incorrect")

                check(len(list_policies_for_parent(db, parent_a.id)) == 1, "Own policies missing")
                check(len(list_usage_events_for_parent(db, parent_a.id, child_id=child_a.id)) == 1, "Own events missing")
                check(len(list_commands_for_parent(db, parent_a.id, device_id=device_a.id)) == 1, "Own commands missing")
                check(get_policy_for_parent(db, parent_a.id, policy_a.id) is not None, "Own policy lookup failed")
                check(get_usage_event_for_parent(db, parent_a.id, event_a.id) is not None, "Own event lookup failed")
                check(get_command_for_parent(db, parent_a.id, command_a.id) is not None, "Own command lookup failed")
                check(get_pairing_code_for_parent(db, parent_a.id, code_a.id) is not None, "Own pairing code lookup failed")

            print("Parent/child/device ownership queries: PASS")
            print("Policy/event/command cross-family lookups: PASS (no result)")
            print("Pairing code/idempotency/audit scope: PASS (unscoped audit fails closed)")
        finally:
            engine.dispose()

    print("Temporary database: removed automatically")
    print("TASK-024 ownership-query verification: PASS")


if __name__ == "__main__":
    main()
