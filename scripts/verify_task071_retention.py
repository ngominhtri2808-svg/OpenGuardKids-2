"""Synthetic before/after 90-day retention check; never touches the lab database."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import (  # noqa: E402
    AuditRecord,
    AuthSession,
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
from app.services.retention import purge_expired_history, retention_cutoff  # noqa: E402


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    now = datetime.now(timezone.utc)
    cutoff = retention_cutoff(now)
    old = cutoff - timedelta(seconds=1)
    recent = cutoff + timedelta(seconds=1)

    with tempfile.TemporaryDirectory(prefix="ogk-task071-") as temp:
        engine, sessions = create_store(Path(temp) / "retention.sqlite3")
        try:
            with sessions() as db:
                parent = Parent(
                    email_lookup_hash=b"p" * 32,
                    email_ciphertext=b"email",
                    email_nonce=b"n" * 12,
                    email_key_id="test",
                    password_hash="not-a-real-password-hash",
                    created_at=old,
                )
                db.add(parent)
                db.flush()
                old_deletion = ChildDeletionRequest(
                    parent_id=parent.id, child_id=None, created_at=old, completed_at=old
                )
                recent_deletion = ChildDeletionRequest(
                    parent_id=parent.id, child_id=None, created_at=recent, completed_at=recent
                )
                pending_deletion = ChildDeletionRequest(
                    parent_id=parent.id, child_id="pending-child-tombstone", created_at=old
                )
                db.add_all([old_deletion, recent_deletion, pending_deletion])
                db.flush()
                old_deletion_ticket = ChildDeletionDevice(
                    deletion_id=old_deletion.id, device_id_hash=b"r" * 32, acknowledged_at=old
                )
                recent_deletion_ticket = ChildDeletionDevice(
                    deletion_id=recent_deletion.id, device_id_hash=b"s" * 32, acknowledged_at=recent
                )
                pending_deletion_ticket = ChildDeletionDevice(
                    deletion_id=pending_deletion.id, device_id_hash=b"t" * 32
                )
                db.add_all([old_deletion_ticket, recent_deletion_ticket, pending_deletion_ticket])
                child = Child(
                    parent_id=parent.id,
                    display_name_ciphertext=b"child",
                    display_name_nonce=b"n" * 12,
                    display_name_key_id="test",
                    created_at=old,
                )
                db.add(child)
                db.flush()
                old_device = Device(
                    child_id=child.id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"d" * 32,
                    enrolled_at=old,
                )
                recent_device = Device(
                    child_id=child.id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"e" * 32,
                    enrolled_at=recent,
                )
                db.add_all([old_device, recent_device])
                db.flush()

                old_policy = Policy(
                    child_id=child.id, version=1, payload_ciphertext=b"p1", payload_nonce=b"n" * 12,
                    payload_key_id="test", signature_algorithm="test", signature_key_id="test",
                    signature=b"sig", issued_at=old,
                )
                referenced_policy = Policy(
                    child_id=child.id, version=2, payload_ciphertext=b"p2", payload_nonce=b"n" * 12,
                    payload_key_id="test", signature_algorithm="test", signature_key_id="test",
                    signature=b"sig", issued_at=old,
                )
                current_policy = Policy(
                    child_id=child.id, version=3, payload_ciphertext=b"p3", payload_nonce=b"n" * 12,
                    payload_key_id="test", signature_algorithm="test", signature_key_id="test",
                    signature=b"sig", issued_at=recent,
                )
                db.add_all([old_policy, referenced_policy, current_policy])
                db.flush()

                old_event = UsageEvent(
                    ts=old, device_id=old_device.id, child_id=child.id, event_type="unlock_request",
                    subject_ciphertext=b"old", subject_nonce=b"n" * 12, subject_key_id="test",
                    duration_sec=900, policy_id=old_policy.id,
                )
                recent_event = UsageEvent(
                    ts=recent, device_id=recent_device.id, child_id=child.id, event_type="app_start",
                    subject_ciphertext=b"new", subject_nonce=b"n" * 12, subject_key_id="test",
                    duration_sec=None, policy_id=referenced_policy.id,
                )
                db.add_all([old_event, recent_event])
                db.flush()

                old_report = FalseBlockReport(
                    child_id=child.id, device_id=old_device.id, domain_ciphertext=b"old",
                    domain_nonce=b"n" * 12, domain_key_id="test", status="pending", created_at=old,
                )
                recent_report = FalseBlockReport(
                    child_id=child.id, device_id=recent_device.id, domain_ciphertext=b"new",
                    domain_nonce=b"n" * 12, domain_key_id="test", status="pending", created_at=recent,
                )
                db.add_all([old_report, recent_report])
                db.flush()

                def decision(
                    *, event_id: int | None, report_id: str | None,
                    device_id: str, created_at: datetime,
                ) -> RequestDecision:
                    return RequestDecision(
                        parent_id=parent.id, child_id=child.id,
                        device_id=device_id,
                        request_type="extra_time" if event_id else "false_block",
                        unlock_request_event_id=event_id, false_block_report_id=report_id,
                        decision="approved", created_at=created_at,
                    )

                old_event_decision = decision(event_id=old_event.id, report_id=None, device_id=old_device.id, created_at=recent)
                old_report_decision = decision(event_id=None, report_id=old_report.id, device_id=old_device.id, created_at=recent)
                recent_event_decision = decision(event_id=recent_event.id, report_id=None, device_id=recent_device.id, created_at=recent)
                recent_report_decision = decision(event_id=None, report_id=recent_report.id, device_id=recent_device.id, created_at=recent)
                db.add_all([old_event_decision, old_report_decision, recent_event_decision, recent_report_decision])

                db.add_all([
                    AuditRecord(
                        actor_type="parent", actor_id=parent.id, action="test", object_type="child",
                        object_id=child.id, parent_id=parent.id, ip_ciphertext=b"ip", ip_nonce=b"n" * 12,
                        before_ciphertext=None, before_nonce=None, after_ciphertext=None, after_nonce=None,
                        value_key_id="test", created_at=old,
                    ),
                    AuditRecord(
                        actor_type="parent", actor_id=parent.id, action="test", object_type="child",
                        object_id=child.id, parent_id=parent.id, ip_ciphertext=b"ip", ip_nonce=b"n" * 12,
                        before_ciphertext=None, before_nonce=None, after_ciphertext=None, after_nonce=None,
                        value_key_id="test", created_at=recent,
                    ),
                    EventBatchKey(device_id=old_device.id, key_hash=b"a" * 32, batch_digest=b"b" * 32, accepted_at=old),
                    EventBatchKey(device_id=recent_device.id, key_hash=b"c" * 32, batch_digest=b"d" * 32, accepted_at=recent),
                    Command(child_id=child.id, device_id=old_device.id, command_type="lock", payload={}, status="expired", created_at=old, expires_at=old),
                    Command(child_id=child.id, device_id=recent_device.id, command_type="lock", payload={}, status="pending", created_at=recent, expires_at=recent + timedelta(days=1)),
                    DeviceHeartbeat(device_id=old_device.id, agent_status="running", quota_used_seconds=1, reported_policy_version=1, received_at=old),
                    DeviceHeartbeat(device_id=recent_device.id, agent_status="running", quota_used_seconds=1, reported_policy_version=3, received_at=recent),
                    AuthSession(parent_id=parent.id, session_token_hash=b"f" * 32, csrf_token_hash=b"g" * 32, created_at=old, expires_at=old),
                    AuthSession(parent_id=parent.id, session_token_hash=b"h" * 32, csrf_token_hash=b"i" * 32, created_at=recent, expires_at=recent + timedelta(hours=1)),
                    ChildViewSession(parent_id=parent.id, child_id=child.id, session_token_hash=b"j" * 32, created_at=old, expires_at=old),
                    ChildViewSession(parent_id=parent.id, child_id=child.id, session_token_hash=b"k" * 32, created_at=recent, expires_at=recent + timedelta(minutes=30)),
                ])

                old_code = PairingCode(child_id=child.id, created_by_parent_id=parent.id, code_hash=b"l" * 32, created_at=old, expires_at=old)
                recent_code = PairingCode(child_id=child.id, created_by_parent_id=parent.id, code_hash=b"m" * 32, created_at=recent, expires_at=recent + timedelta(minutes=10))
                db.add_all([old_code, recent_code])
                db.flush()
                db.add_all([
                    PairingConsent(pairing_code_id=old_code.id, parent_id=parent.id, child_id=child.id, statement_version="test", statement_sha256=b"o" * 32, consented_at=old),
                    PairingConsent(pairing_code_id=recent_code.id, parent_id=parent.id, child_id=child.id, statement_version="test", statement_sha256=b"q" * 32, consented_at=recent),
                ])
                db.commit()

                counts = purge_expired_history(db, now=now)
                db.expire_all()
                check(counts["usage_events"] == 1 and counts["false_block_reports"] == 1, "old activity/request history was not removed")
                check(db.get(UsageEvent, old_event.id) is None and db.get(UsageEvent, recent_event.id) is not None, "usage event boundary was incorrect")
                check(db.get(FalseBlockReport, old_report.id) is None and db.get(FalseBlockReport, recent_report.id) is not None, "report boundary was incorrect")
                check(db.get(RequestDecision, old_event_decision.id) is None and db.get(RequestDecision, old_report_decision.id) is None, "decisions referencing expired source rows remained")
                check(db.get(RequestDecision, recent_event_decision.id) is not None and db.get(RequestDecision, recent_report_decision.id) is not None, "recent decisions were deleted")
                check(db.get(Policy, old_policy.id) is None and db.get(Policy, referenced_policy.id) is not None and db.get(Policy, current_policy.id) is not None, "policy retention removed a referenced/current policy")
                check(db.get(ChildDeletionRequest, old_deletion.id) is None and db.get(ChildDeletionDevice, old_deletion_ticket.id) is None, "completed deletion receipt older than 90 days remained")
                check(db.get(ChildDeletionRequest, recent_deletion.id) is not None and db.get(ChildDeletionDevice, recent_deletion_ticket.id) is not None, "recent completed deletion receipt was deleted")
                check(db.get(ChildDeletionRequest, pending_deletion.id) is not None and db.get(ChildDeletionDevice, pending_deletion_ticket.id) is not None, "pending offline tombstone was deleted before device acknowledgement")
                check(db.get(Parent, parent.id) is not None and db.get(Child, child.id) is not None and db.get(Device, old_device.id) is not None, "identity/configuration data was deleted")
                check(
                    db.get(PairingCode, old_code.id) is not None
                    and db.scalar(select(PairingConsent).where(PairingConsent.pairing_code_id == old_code.id)) is not None,
                    "consent evidence was deleted",
                )
                print("Server-side before/after 90-day cleanup, foreign-key ordering, and retained current data: PASS")
        finally:
            engine.dispose()

        local = LocalStateStore(Path(temp) / "local.sqlite3")
        local_old = now - timedelta(days=90, seconds=1)
        local_recent = now - timedelta(days=89)
        for event_time in (local_old, local_recent):
            local.enqueue_event({
                "ts": event_time.isoformat(), "device_id": "device01", "child_id": "child001",
                "type": "app_start", "subject": "notepad.exe", "duration_sec": None, "policy_id": None,
            })
        old_day = (now.astimezone().date() - timedelta(days=100)).isoformat()
        recent_day = (now.astimezone().date() - timedelta(days=1)).isoformat()
        local.add_daily_quota_usage(old_day, 10, lock_at_seconds=100)
        local.add_daily_quota_usage(recent_day, 10, lock_at_seconds=100)
        local.add_application_group_usage(old_day, "games", 10)
        local.add_application_group_usage(recent_day, "games", 10)
        local.persist_clock_guard_observation(now)
        local.save_remote_policy(
            1,
            policy_id="policy001",
            child_id="child001",
            payload={"daily_quota": {"weekday_minutes": 60, "weekend_minutes": 60}},
            verified_at=local_old,
        )
        local_counts = local.purge_expired_data(now=now)
        check(local_counts["pending_events"] == 1 and len(local.pending_events()) == 1, "local outbox retention boundary was incorrect")
        check(local.daily_quota_usage(old_day) is None and local.daily_quota_usage(recent_day) is not None, "local quota history retention boundary was incorrect")
        check(local.application_group_usage(old_day, "games") is None, "old application-group usage was retained")
        check(local.application_group_usage(recent_day, "games") is not None, "recent application-group usage was deleted")
        check(local_counts["application_group_quota_state"] == 1, "application-group retention count was incorrect")
        check(local.clock_guard_logical_time() is not None, "anti-rollback high-water mark was deleted")
        check(local_counts["remote_policy"] == 1 and local.latest_remote_policy() is None, "stale local policy cache was not removed")
        print("Local outbox/quota/cache cleanup preserves recent rows and the clock high-water mark: PASS")
        print("TASK-071 synthetic retention verification: PASS (temporary databases removed)")


if __name__ == "__main__":
    main()
