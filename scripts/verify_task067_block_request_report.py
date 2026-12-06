"""Verify block counts and child-request report using known data in a temp DB."""

from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import (  # noqa: E402
    Child,
    Device,
    FalseBlockReport,
    Parent,
    RequestDecision,
    UsageEvent,
)
from app.services.usage_reports import build_block_request_report  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def local_time(day: date, hour: int = 12) -> datetime:
    return datetime(
        day.year,
        day.month,
        day.day,
        hour,
        0,
        tzinfo=timezone(timedelta(hours=7)),
    )


def add_event(
    session,
    *,
    child_id: str,
    device_id: str,
    event_type: str,
    subject: str,
    event_day: date,
    duration_sec: int | None = None,
) -> UsageEvent:
    row = UsageEvent(
        ts=local_time(event_day).astimezone(timezone.utc),
        child_id=child_id,
        device_id=device_id,
        event_type=event_type,
        subject_ciphertext=subject.encode("utf-8"),
        subject_nonce=b"n" * 12,
        subject_key_id="synthetic-key",
        duration_sec=duration_sec,
        policy_id=None,
    )
    session.add(row)
    session.flush()
    return row


def main() -> None:
    parent_id = "task067-parent"
    child_id = "task067-child"
    device_id = "task067-device"
    other_child_id = "task067-other-child"
    other_device_id = "task067-other-device"
    empty_child_id = "task067-empty-child"
    empty_device_id = "task067-empty-device"
    known_today = date(2026, 12, 5)

    with tempfile.TemporaryDirectory(prefix="ogk-task067-") as temp:
        engine, sessions = create_store(Path(temp) / "block-request-report.sqlite3")
        try:
            with sessions() as session:
                session.add(
                    Parent(
                        id=parent_id,
                        email_lookup_hash=b"p" * 32,
                        email_ciphertext=b"synthetic-email",
                        email_nonce=b"a" * 12,
                        email_key_id="synthetic-key",
                        password_hash="synthetic-password-hash",
                    )
                )
                session.add_all(
                    [
                        Child(
                            id=child_id,
                            parent_id=parent_id,
                            display_name_ciphertext=b"child",
                            display_name_nonce=b"b" * 12,
                            display_name_key_id="synthetic-key",
                        ),
                        Child(
                            id=other_child_id,
                            parent_id=parent_id,
                            display_name_ciphertext=b"other-child",
                            display_name_nonce=b"o" * 12,
                            display_name_key_id="synthetic-key",
                        ),
                        Child(
                            id=empty_child_id,
                            parent_id=parent_id,
                            display_name_ciphertext=b"empty-child",
                            display_name_nonce=b"e" * 12,
                            display_name_key_id="synthetic-key",
                        ),
                    ]
                )
                session.flush()
                session.add_all(
                    [
                        Device(id=device_id, child_id=child_id, fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"d" * 32),
                        Device(id=other_device_id, child_id=other_child_id, fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"x" * 32),
                        Device(id=empty_device_id, child_id=empty_child_id, fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"z" * 32),
                    ]
                )
                session.flush()

                add_event(session, child_id=child_id, device_id=device_id, event_type="blocked_app", subject="Math App", event_day=date(2026, 12, 1))
                add_event(session, child_id=child_id, device_id=device_id, event_type="blocked_app", subject="Game App", event_day=date(2026, 12, 2))
                add_event(session, child_id=child_id, device_id=device_id, event_type="blocked_domain", subject="game.example", event_day=date(2026, 12, 1))
                add_event(session, child_id=child_id, device_id=device_id, event_type="blocked_domain", subject="video.example", event_day=date(2026, 12, 3))
                add_event(session, child_id=child_id, device_id=device_id, event_type="blocked_domain", subject="game.example", event_day=date(2026, 12, 4))
                add_event(session, child_id=child_id, device_id=device_id, event_type="blocked_app", subject="Old App", event_day=date(2026, 10, 11))
                add_event(session, child_id=other_child_id, device_id=other_device_id, event_type="blocked_domain", subject="other-child.example", event_day=date(2026, 12, 2))

                approved_unlock = add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    event_type="unlock_request",
                    subject="extra_time",
                    duration_sec=900,
                    event_day=date(2026, 12, 3),
                )
                rejected_unlock = add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    event_type="unlock_request",
                    subject="extra_time",
                    duration_sec=900,
                    event_day=date(2026, 12, 4),
                )
                add_event(
                    session,
                    child_id=other_child_id,
                    device_id=other_device_id,
                    event_type="unlock_request",
                    subject="extra_time",
                    duration_sec=900,
                    event_day=date(2026, 12, 2),
                )

                approved_report = FalseBlockReport(
                    id="task067-false-approved",
                    child_id=child_id,
                    device_id=device_id,
                    domain_ciphertext=b"school.example",
                    domain_nonce=b"f" * 12,
                    domain_key_id="synthetic-key",
                    status="approved",
                    created_at=local_time(date(2026, 12, 2)).astimezone(timezone.utc),
                )
                pending_report = FalseBlockReport(
                    id="task067-false-pending",
                    child_id=child_id,
                    device_id=device_id,
                    domain_ciphertext=b"blocked.example",
                    domain_nonce=b"g" * 12,
                    domain_key_id="synthetic-key",
                    status="pending",
                    created_at=local_time(date(2026, 12, 4)).astimezone(timezone.utc),
                )
                old_report = FalseBlockReport(
                    id="task067-false-old",
                    child_id=child_id,
                    device_id=device_id,
                    domain_ciphertext=b"old.example",
                    domain_nonce=b"h" * 12,
                    domain_key_id="synthetic-key",
                    status="pending",
                    created_at=local_time(date(2026, 10, 11)).astimezone(timezone.utc),
                )
                session.add_all([approved_report, pending_report, old_report])
                session.flush()
                session.add_all(
                    [
                        RequestDecision(
                            parent_id=parent_id,
                            child_id=child_id,
                            device_id=device_id,
                            request_type="extra_time",
                            unlock_request_event_id=approved_unlock.id,
                            decision="approved",
                            created_at=local_time(date(2026, 12, 3)).astimezone(timezone.utc),
                        ),
                        RequestDecision(
                            parent_id=parent_id,
                            child_id=child_id,
                            device_id=device_id,
                            request_type="extra_time",
                            unlock_request_event_id=rejected_unlock.id,
                            decision="rejected",
                            created_at=local_time(date(2026, 12, 4)).astimezone(timezone.utc),
                        ),
                        RequestDecision(
                            parent_id=parent_id,
                            child_id=child_id,
                            device_id=device_id,
                            request_type="false_block",
                            false_block_report_id=approved_report.id,
                            decision="approved",
                            created_at=local_time(date(2026, 12, 2)).astimezone(timezone.utc),
                        ),
                    ]
                )
                session.commit()

            decoder = lambda ciphertext, _nonce, _key_id, _purpose: ciphertext.decode("utf-8")
            with sessions() as session:
                report = build_block_request_report(
                    session,
                    child_id,
                    decode_subject=decoder,
                    today=known_today,
                )
                require(report["blocked_app_count"] == 2, f"Expected 2 app blocks, got {report['blocked_app_count']}")
                require(report["blocked_domain_count"] == 3, f"Expected 3 domain blocks, got {report['blocked_domain_count']}")
                require(report["blocked_total"] == 5, f"Expected 5 total blocks, got {report['blocked_total']}")
                require(len(report["blocks"]) == 5, f"Expected 5 listed block events, got {len(report['blocks'])}")
                print("App/domain block totals and recent list match the known five events: PASS")

                request_summary = {
                    (item["kind"], item["subject"], item["status"])
                    for item in report["requests"]
                }
                expected_requests = {
                    ("Xin thêm 15 phút", "15 phút", "approved"),
                    ("Xin thêm 15 phút", "15 phút", "rejected"),
                    ("Báo chặn nhầm", "school.example", "approved"),
                    ("Báo chặn nhầm", "blocked.example", "pending"),
                }
                require(request_summary == expected_requests, f"Unexpected request/status list: {request_summary}")
                require(len(report["requests"]) == 4, f"Expected four in-window requests, got {len(report['requests'])}")
                print("Extra-time and false-block requests show the exact known decision states: PASS")
                print("Out-of-window and another-child block/request rows are excluded: PASS")

                empty_report = build_block_request_report(
                    session,
                    empty_child_id,
                    decode_subject=decoder,
                    today=known_today,
                )
                require(empty_report["blocked_total"] == 0 and not empty_report["has_blocks"], "Empty child should have zero blocks")
                require(not empty_report["has_requests"], "Empty child should have no requests")
                print("No-event/no-request profile returns explicit empty states: PASS")
        finally:
            engine.dispose()

    print("TASK-067 block/request verification: PASS (temporary database removed; synthetic data only)")


if __name__ == "__main__":
    main()
