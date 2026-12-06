"""Verify daily and weekly usage aggregation with known synthetic events."""

from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent, UsageEvent  # noqa: E402
from app.services.usage_reports import build_usage_report  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def event_time(local_day: date, hour: int, minute: int) -> datetime:
    local = datetime(
        local_day.year,
        local_day.month,
        local_day.day,
        hour,
        minute,
        tzinfo=timezone(timedelta(hours=7)),
    )
    return local.astimezone(timezone.utc)


def add_event(
    session,
    *,
    device_id: str,
    child_id: str,
    local_day: date,
    hour: int,
    minute: int,
    event_type: str,
    duration_sec: int | None,
) -> None:
    session.add(
        UsageEvent(
            ts=event_time(local_day, hour, minute),
            device_id=device_id,
            child_id=child_id,
            event_type=event_type,
            subject_ciphertext=b"synthetic-ciphertext",
            subject_nonce=b"n" * 12,
            subject_key_id="synthetic-key",
            duration_sec=duration_sec,
            policy_id=None,
        )
    )


def main() -> None:
    parent_id = "task064-parent"
    child_id = "task064-child"
    device_id = "task064-device"
    other_child_id = "task064-other-child"
    other_device_id = "task064-other-device"
    empty_child_id = "task064-empty-child"
    empty_device_id = "task064-empty-device"
    known_today = date(2026, 12, 5)

    with tempfile.TemporaryDirectory(prefix="ogk-task064-") as temp:
        engine, sessions = create_store(Path(temp) / "usage-report.sqlite3")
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
                            display_name_nonce=b"c" * 12,
                            display_name_key_id="synthetic-key",
                        ),
                    ]
                )
                session.flush()
                session.add_all(
                    [
                        Device(
                            id=device_id,
                            child_id=child_id,
                            fingerprint_minimal={"platform": "synthetic"},
                            device_secret_hash=b"d" * 32,
                        ),
                        Device(
                            id=other_device_id,
                            child_id=other_child_id,
                            fingerprint_minimal={"platform": "synthetic"},
                            device_secret_hash=b"o" * 32,
                        ),
                        Device(
                            id=empty_device_id,
                            child_id=empty_child_id,
                            fingerprint_minimal={"platform": "synthetic"},
                            device_secret_hash=b"e" * 32,
                        ),
                    ]
                )
                session.flush()

                add_event(
                    session,
                    device_id=device_id,
                    child_id=child_id,
                    local_day=date(2026, 11, 29),
                    hour=23,
                    minute=30,
                    event_type="app_stop",
                    duration_sec=300,
                )
                add_event(
                    session,
                    device_id=device_id,
                    child_id=child_id,
                    local_day=date(2026, 11, 30),
                    hour=0,
                    minute=30,
                    event_type="app_stop",
                    duration_sec=60,
                )
                add_event(
                    session,
                    device_id=device_id,
                    child_id=child_id,
                    local_day=date(2026, 11, 30),
                    hour=23,
                    minute=40,
                    event_type="app_stop",
                    duration_sec=120,
                )
                add_event(
                    session,
                    device_id=device_id,
                    child_id=child_id,
                    local_day=date(2026, 12, 1),
                    hour=0,
                    minute=10,
                    event_type="app_stop",
                    duration_sec=180,
                )
                # Must not be counted: duration on a start or a non-session event.
                add_event(
                    session,
                    device_id=device_id,
                    child_id=child_id,
                    local_day=date(2026, 12, 1),
                    hour=1,
                    minute=0,
                    event_type="app_start",
                    duration_sec=600,
                )
                add_event(
                    session,
                    device_id=device_id,
                    child_id=child_id,
                    local_day=date(2026, 12, 2),
                    hour=1,
                    minute=0,
                    event_type="quota_warning",
                    duration_sec=900,
                )
                # Same date, different child: must not leak into this child's chart.
                add_event(
                    session,
                    device_id=other_device_id,
                    child_id=other_child_id,
                    local_day=date(2026, 12, 1),
                    hour=2,
                    minute=0,
                    event_type="app_stop",
                    duration_sec=999,
                )
                session.commit()

            with sessions() as session:
                report = build_usage_report(session, child_id, today=known_today)
                daily = {item["date"]: item["seconds"] for item in report["daily"]}
                weekly = {item["week_start"]: item["seconds"] for item in report["weekly"]}
                require(
                    daily == {
                        "2026-11-29": 300,
                        "2026-11-30": 180,
                        "2026-12-01": 180,
                        "2026-12-02": 0,
                        "2026-12-03": 0,
                        "2026-12-04": 0,
                        "2026-12-05": 0,
                    },
                    f"Unexpected daily buckets: {daily}",
                )
                require(
                    weekly["2026-11-23"] == 300 and weekly["2026-11-30"] == 360,
                    f"Unexpected Monday-based week totals: {weekly}",
                )
                require(sum(weekly.values()) == 660, "Weekly total does not match known 660 seconds")
                require(report["daily_total"] == "11 phút", "Daily summary label is incorrect")
                require(report["weekly_total"] == "11 phút", "Weekly summary label is incorrect")
                print("Known completed sessions produce exact daily totals and handle UTC+7 day rollover: PASS")
                print("Monday-based weekly buckets match the expected 300s and 360s totals: PASS")
                print("Start/non-session durations and another child's usage are excluded: PASS")

                empty_report = build_usage_report(session, empty_child_id, today=known_today)
                require(not empty_report["has_usage"], "Empty child report should not claim usage")
                require(empty_report["daily_total"] == "0 giây", "Empty daily report should be zero")
                print("No-event report remains an explicit zero/empty state: PASS")
        finally:
            engine.dispose()

    print("TASK-064 usage-report verification: PASS (temporary database removed; synthetic events only)")


if __name__ == "__main__":
    main()
