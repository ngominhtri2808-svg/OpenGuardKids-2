"""Verify top-ten domain ranking with reserved synthetic domains and a temp DB."""

from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent, UsageEvent  # noqa: E402
from app.services.usage_reports import build_top_domains_report  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def add_event(
    session,
    *,
    child_id: str,
    device_id: str,
    domain: str,
    event_type: str = "domain_query",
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
            subject_ciphertext=domain.encode("ascii"),
            subject_nonce=b"n" * 12,
            subject_key_id="synthetic-key",
            duration_sec=None,
            policy_id=None,
        )
    )


def main() -> None:
    parent_id = "task066-parent"
    child_id = "task066-child"
    device_id = "task066-device"
    other_child_id = "task066-other-child"
    other_device_id = "task066-other-device"
    empty_child_id = "task066-empty-child"
    empty_device_id = "task066-empty-device"
    known_today = date(2026, 12, 5)

    with tempfile.TemporaryDirectory(prefix="ogk-task066-") as temp:
        engine, sessions = create_store(Path(temp) / "top-domains.sqlite3")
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

                # Thirteen safe, reserved .example domains. d01 has 15 queries,
                # d02 has 14, through d12 with 4. z-tie ties d10 at 6.
                for index, count in enumerate(range(15, 3, -1), start=1):
                    for _ in range(count):
                        add_event(
                            session,
                            child_id=child_id,
                            device_id=device_id,
                            domain=f"d{index:02d}.example",
                        )
                for _ in range(6):
                    add_event(
                        session,
                        child_id=child_id,
                        device_id=device_id,
                        domain="z-tie.example",
                    )

                # Exclusions: blocked attempt, event outside period, other child.
                for _ in range(500):
                    add_event(
                        session,
                        child_id=child_id,
                        device_id=device_id,
                        domain="blocked-only.example",
                        event_type="blocked_domain",
                    )
                for _ in range(500):
                    add_event(
                        session,
                        child_id=child_id,
                        device_id=device_id,
                        domain="old-only.example",
                        event_day=date(2026, 10, 11),
                    )
                for _ in range(500):
                    add_event(
                        session,
                        child_id=other_child_id,
                        device_id=other_device_id,
                        domain="other-child-only.example",
                    )
                session.commit()

            with sessions() as session:
                decode_subject = lambda ciphertext, _nonce, _key_id: ciphertext.decode("ascii")
                report = build_top_domains_report(
                    session,
                    child_id,
                    decode_subject=decode_subject,
                    today=known_today,
                )
                actual = [(item["domain"], item["count"]) for item in report["domains"]]
                expected = [
                    (f"d{index:02d}.example", count)
                    for index, count in enumerate(range(15, 5, -1), start=1)
                ]
                require(actual == expected, f"Unexpected top-ten order: {actual}")
                require(report["total_domains"] == 13, f"Expected 13 eligible domains, got {report['total_domains']}")
                require(report["total_queries"] == 120, f"Expected 120 eligible queries, got {report['total_queries']}")
                require(report["top_queries"] == 105, f"Expected 105 queries in top ten, got {report['top_queries']}")
                print("Thirteen safe domains rank by known query counts; exact top ten: PASS")
                print("Repeated query events aggregate and alphabetical tie-break is deterministic: PASS")
                print("Blocked events, out-of-window events, and another child's queries are excluded: PASS")

                empty_report = build_top_domains_report(
                    session,
                    empty_child_id,
                    decode_subject=decode_subject,
                    today=known_today,
                )
                require(not empty_report["has_usage"] and empty_report["domains"] == [], "Empty child should have no ranking")
                print("No-event profile returns an explicit empty ranking: PASS")
        finally:
            engine.dispose()

    print("TASK-066 top-domains verification: PASS (temporary database removed; reserved synthetic domains only)")


if __name__ == "__main__":
    main()
