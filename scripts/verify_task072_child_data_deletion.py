"""Synthetic server/local child deletion check; never touches live lab stores."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select  # noqa: E402

from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import (  # noqa: E402
    AuditRecord,
    Child,
    ChildDeletionDevice,
    ChildDeletionRequest,
    ChildViewSession,
    Command,
    Device,
    DeviceHeartbeat,
    EventBatchKey,
    FalseBlockReport,
    PairingCode,
    PairingConsent,
    Parent,
    Policy,
    RequestDecision,
    UsageEvent,
)
from app.security.device_tokens import DeviceTokenError, issue_device_tokens, validate_access_token  # noqa: E402
from app.services.child_data_deletion import (  # noqa: E402
    acknowledge_child_data_deletion,
    pending_deletion_for_device,
    request_child_data_deletion,
)


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    now = datetime.now(timezone.utc)
    signing_key = b"task072-test-signing-key-" + b"k" * 16
    with tempfile.TemporaryDirectory(prefix="ogk-task072-") as temp:
        engine, sessions = create_store(Path(temp) / "server.sqlite3")
        try:
            with sessions() as db:
                parent = Parent(
                    email_lookup_hash=b"p" * 32, email_ciphertext=b"mail", email_nonce=b"n" * 12,
                    email_key_id="test", password_hash="test-only", created_at=now,
                )
                db.add(parent)
                db.flush()
                target = Child(
                    parent_id=parent.id, display_name_ciphertext=b"target-name", display_name_nonce=b"n" * 12,
                    display_name_key_id="test", created_at=now,
                )
                survivor = Child(
                    parent_id=parent.id, display_name_ciphertext=b"survivor-name", display_name_nonce=b"n" * 12,
                    display_name_key_id="test", created_at=now,
                )
                db.add_all([target, survivor])
                db.flush()
                target_device = Device(
                    child_id=target.id, fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"d" * 32, enrolled_at=now,
                )
                survivor_device = Device(
                    child_id=survivor.id, fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"e" * 32, enrolled_at=now,
                )
                db.add_all([target_device, survivor_device])
                db.flush()
                target_tokens = issue_device_tokens(db, target_device.id, signing_key, now=now)
                target_policy = Policy(
                    child_id=target.id, version=1, payload_ciphertext=b"target-policy", payload_nonce=b"n" * 12,
                    payload_key_id="test", signature_algorithm="test", signature_key_id="test", signature=b"sig",
                    issued_at=now,
                )
                survivor_policy = Policy(
                    child_id=survivor.id, version=1, payload_ciphertext=b"survivor-policy", payload_nonce=b"n" * 12,
                    payload_key_id="test", signature_algorithm="test", signature_key_id="test", signature=b"sig",
                    issued_at=now,
                )
                db.add_all([target_policy, survivor_policy])
                db.flush()
                target_event = UsageEvent(
                    ts=now, device_id=target_device.id, child_id=target.id, event_type="unlock_request",
                    subject_ciphertext=b"target-event", subject_nonce=b"n" * 12,
                    subject_key_id="test", duration_sec=900, policy_id=target_policy.id,
                )
                survivor_event = UsageEvent(
                    ts=now, device_id=survivor_device.id, child_id=survivor.id, event_type="app_start",
                    subject_ciphertext=b"survivor-event", subject_nonce=b"n" * 12,
                    subject_key_id="test", duration_sec=None, policy_id=survivor_policy.id,
                )
                db.add_all([target_event, survivor_event])
                db.flush()
                target_report = FalseBlockReport(
                    child_id=target.id, device_id=target_device.id, domain_ciphertext=b"target-domain",
                    domain_nonce=b"n" * 12, domain_key_id="test", created_at=now,
                )
                db.add(target_report)
                db.flush()
                db.add_all([
                    RequestDecision(
                        parent_id=parent.id, child_id=target.id, device_id=target_device.id,
                        request_type="extra_time", unlock_request_event_id=target_event.id,
                        false_block_report_id=None, decision="approved", created_at=now,
                    ),
                    EventBatchKey(device_id=target_device.id, key_hash=b"b" * 32, batch_digest=b"c" * 32, accepted_at=now),
                    Command(child_id=target.id, device_id=target_device.id, command_type="lock", payload={}, status="pending", created_at=now, expires_at=now + timedelta(minutes=1)),
                    DeviceHeartbeat(device_id=target_device.id, agent_status="running", quota_used_seconds=5, reported_policy_version=1, received_at=now),
                    AuditRecord(
                        actor_type="parent", actor_id=parent.id, action="test", object_type="child",
                        object_id=target.id, parent_id=parent.id, ip_ciphertext=b"ip", ip_nonce=b"n" * 12,
                        value_key_id="test", created_at=now,
                    ),
                    PairingCode(child_id=target.id, created_by_parent_id=parent.id, code_hash=b"f" * 32,
                                created_at=now, expires_at=now + timedelta(minutes=5)),
                ])
                target_child_session = ChildViewSession(
                    parent_id=parent.id, child_id=target.id, session_token_hash=b"g" * 32,
                    created_at=now, expires_at=now + timedelta(minutes=30),
                )
                db.add(target_child_session)
                db.flush()
                code = db.scalar(select(PairingCode).where(PairingCode.child_id == target.id))
                db.add(PairingConsent(
                    pairing_code_id=code.id, parent_id=parent.id, child_id=target.id,
                    statement_version="test", statement_sha256=b"h" * 32, consented_at=now,
                ))
                db.flush()
                target_child_id = target.id
                survivor_child_id = survivor.id
                target_device_id = target_device.id
                survivor_device_id = survivor_device.id
                db.commit()

                progress = request_child_data_deletion(
                    db, parent_id=parent.id, child_id=target.id, now=now
                )
                db.commit()
                db.expire_all()
                check(not progress.completed and progress.pending_devices == 1, "offline device was not kept pending")
                check(db.get(UsageEvent, target_event.id) is None and db.get(UsageEvent, survivor_event.id) is not None, "server event scope was not isolated")
                check(db.get(Policy, target_policy.id) is None and db.get(Policy, survivor_policy.id) is not None, "server policy scope was not isolated")
                check(db.get(FalseBlockReport, target_report.id) is None, "false-block data remained on server")
                check(db.scalar(select(func.count()).select_from(RequestDecision).where(RequestDecision.child_id == target.id)) == 0, "request decision remained on server")
                check(db.scalar(select(func.count()).select_from(AuditRecord).where(AuditRecord.object_id == target.id)) == 0, "child audit data remained on server")
                check(db.scalar(select(func.count()).select_from(EventBatchKey).where(EventBatchKey.device_id == target_device.id)) == 0, "idempotency metadata remained on server")
                check(db.scalar(select(func.count()).select_from(Command).where(Command.child_id == target.id)) == 0, "queued commands remained on server")
                check(db.get(DeviceHeartbeat, target_device.id) is None, "heartbeat remained on server")
                check(db.get(ChildViewSession, target_child_session.id) is None, "child-view session remained on server")
                check(db.scalar(select(func.count()).select_from(PairingCode).where(PairingCode.child_id == target.id)) == 0, "pairing code remained on server")
                check(db.scalar(select(func.count()).select_from(PairingConsent).where(PairingConsent.child_id == target.id)) == 0, "pairing consent remained on server")
                check(db.get(Child, target.id).display_name_ciphertext == b"", "profile display name was not scrubbed while awaiting offline wipe")
                check(db.get(Device, target_device.id).revoked_at is not None, "deleted device credential was not revoked")
                try:
                    validate_access_token(db, target_tokens.access_token, signing_key, now=now)
                except DeviceTokenError:
                    pass
                else:
                    raise AssertionError("deleted device token could still use normal API access")
                ticket = pending_deletion_for_device(db, device_id=target_device.id)
                check(ticket is not None and ticket[0].id == progress.deletion_id, "offline wipe ticket unavailable")
                print("Server erases one child's data immediately and blocks normal device access; other child remains: PASS")
        finally:
            engine.dispose()

        target_store = LocalStateStore(Path(temp) / "target-agent.sqlite3")
        survivor_store = LocalStateStore(Path(temp) / "survivor-agent.sqlite3")
        for store, child_id, policy_id in (
            (target_store, target_child_id, "policy-target"),
            (survivor_store, survivor_child_id, "policy-survivor"),
        ):
            store.enqueue_event({
                "ts": now.isoformat(), "device_id": "device01", "child_id": child_id,
                "type": "app_start", "subject": "notepad.exe", "duration_sec": None, "policy_id": None,
            })
            store.save_remote_policy(
                1, policy_id=policy_id, child_id=child_id,
                payload={"daily_quota": {"weekday_minutes": 60, "weekend_minutes": 60}},
                verified_at=now,
            )
        target_store.add_application_group_usage(now.astimezone().date().isoformat(), "games", 300)
        survivor_store.add_application_group_usage(now.astimezone().date().isoformat(), "games", 600)
        local_result = target_store.erase_child_data(target_child_id)
        check(local_result["pending_events"] == 1 and target_store.pending_events() == [], "target agent outbox was not erased")
        check(target_store.latest_remote_policy() is None, "target agent policy cache was not erased")
        check(target_store.application_group_usage(now.astimezone().date().isoformat(), "games") is None,
              "target application-group quota cache was not erased")
        check(len(survivor_store.pending_events()) == 1 and survivor_store.latest_remote_policy() is not None, "another child's local cache was erased")
        check(survivor_store.application_group_usage(now.astimezone().date().isoformat(), "games")["used_seconds"] == 600,
              "another child's application-group quota cache was erased")
        print("Agent cache erase is scoped to the target child and preserves another child's cache: PASS")

        try:
            with sessions() as db:
                completed = acknowledge_child_data_deletion(
                    db,
                    deletion_id=progress.deletion_id,
                    device_id=target_device_id,
                    now=now + timedelta(seconds=1),
                )
                repeated_ack = acknowledge_child_data_deletion(
                    db,
                    deletion_id=progress.deletion_id,
                    device_id=target_device_id,
                    now=now + timedelta(seconds=2),
                )
                db.commit()
                db.expire_all()
                check(completed and repeated_ack, "wipe acknowledgement was not completed/idempotent")
                check(db.get(Child, target_child_id) is None and db.get(Device, target_device_id) is None, "completed target identity remained on server")
                check(db.get(Child, survivor_child_id) is not None and db.get(Device, survivor_device_id) is not None, "survivor identity was deleted")
                check(pending_deletion_for_device(db, device_id=target_device_id) is None, "acknowledged ticket remained pending")
        finally:
            # This second session is created after the first engine disposal above.
            # Dispose again so Windows releases SQLite/WAL files before temp cleanup.
            engine.dispose()
        print("Reconnect wipe acknowledgement finalizes deletion without restoring old events: PASS")
        print("TASK-072 synthetic verification: PASS (temporary databases removed)")


if __name__ == "__main__":
    main()
