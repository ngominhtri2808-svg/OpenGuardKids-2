"""Verify top-ten app ranking with known synthetic events in a temporary DB."""

from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent, UsageEvent  # noqa: E402
from app.services.usage_reports import build_top_apps_report  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def add_event(
    session,
    *,
    child_id: str,
    device_id: str,
    app_name: str,
    duration_sec: int,
    event_type: str = "app_stop",
    event_day: date = date(2026, 12, 1),
) -> None:
    local_ts = datetime(
        event_day.year,
        event_day.month,
        event_day.day,
        12,
        0,
        tzinfo=timezone(timedelta(hours=7)),
    )
    session.add(
        UsageEvent(
            ts=local_ts.astimezone(timezone.utc),
            device_id=device_id,
            child_id=child_id,
            event_type=event_type,
            subject_ciphertext=app_name.encode("utf-8"),
            subject_nonce=b"n" * 12,
            subject_key_id="synthetic-key",
            duration_sec=duration_sec,
            policy_id=None,
        )
    )


def main() -> None:
    parent_id = "task065-parent"
    child_id = "task065-child"
    device_id = "task065-device"
    other_child_id = "task065-other-child"
    other_device_id = "task065-other-device"
    empty_child_id = "task065-empty-child"
    empty_device_id = "task065-empty-device"
    known_today = date(2026, 12, 5)

    with tempfile.TemporaryDirectory(prefix="ogk-task065-") as temp:
        engine, sessions = create_store(Path(temp) / "top-apps.sqlite3")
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
                            device_secret_hash=b"x" * 32,
                        ),
                        Device(
                            id=empty_device_id,
                            child_id=empty_child_id,
                            fingerprint_minimal={"platform": "synthetic"},
                            device_secret_hash=b"z" * 32,
                        ),
                    ]
                )
                session.flush()

                app_names = [
                    "App A", "App B", "App C", "App D", "App E", "App F",
                    "App G", "App H", "App I", "App J", "App K", "App L",
                ]
                durations = [1300, 1200, 1100, 1000, 900, 800, 700, 600, 500, 400, 300, 200]
                for name, seconds in zip(app_names, durations, strict=True):
                    add_event(
                        session,
                        child_id=child_id,
                        device_id=device_id,
                        app_name=name,
                        duration_sec=seconds,
                    )
                add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    app_name="App Tie",
                    duration_sec=400,
                )
                add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    app_name="App A",
                    duration_sec=30,
                )
                add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    app_name="Not A Session",
                    duration_sec=99999,
                    event_type="app_start",
                )
                add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    app_name="Old App",
                    duration_sec=999999,
                    event_day=date(2026, 10, 11),
                )
                add_event(
                    session,
                    child_id=other_child_id,
                    device_id=other_device_id,
                    app_name="Other Child App",
                    duration_sec=999999,
                )
                # A zero-duration close must not rank as application usage.
                add_event(
                    session,
                    child_id=child_id,
                    device_id=device_id,
                    app_name="Zero Duration App",
                    duration_sec=0,
                )
                session.commit()

            with sessions() as session:
                decode_subject = lambda ciphertext, _nonce, _key_id: ciphertext.decode("utf-8")
                report = build_top_apps_report(
                    session,
                    child_id,
                    decode_subject=decode_subject,
                    today=known_today,
                )
                names_and_seconds = [(item["name"], item["seconds"]) for item in report["apps"]]
                expected = [
                    ("App A", 1330),
                    ("App B", 1200),
                    ("App C", 1100),
                    ("App D", 1000),
                    ("App E", 900),
                    ("App F", 800),
                    ("App G", 700),
                    ("App H", 600),
                    ("App I", 500),
                    ("App J", 400),
                ]
                require(names_and_seconds == expected, f"Unexpected top-ten order: {names_and_seconds}")
                require(report["total_apps"] == 13, f"Expected 13 eligible apps, got {report['total_apps']}")
                require("App Tie" not in [name for name, _ in names_and_seconds], "Alphabetical tie-break should retain App J at rank 10")
                print("Thirteen eligible apps ranked by duration; exact top-ten order: PASS")
                print("Repeated sessions aggregate; alphabetical tie-break is deterministic: PASS")
                print("App-start, zero-duration, old-window, and another-child events are excluded: PASS")

                empty_report = build_top_apps_report(
                    session,
                    empty_child_id,
                    decode_subject=decode_subject,
                    today=known_today,
                )
                require(not empty_report["has_usage"] and empty_report["apps"] == [], "Empty child should have no ranking")
                print("No-event profile returns an explicit empty ranking: PASS")
        finally:
            engine.dispose()

    print("TASK-065 top-apps verification: PASS (temporary database removed; synthetic data only)")


if __name__ == "__main__":
    main()
