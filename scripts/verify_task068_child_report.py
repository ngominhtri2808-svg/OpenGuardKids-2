"""Verify the child-facing report matches parent report aggregates in a temp DB."""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, FalseBlockReport, Parent, RequestDecision, UsageEvent  # noqa: E402
from app.routes.parent_usage_reports import get_child_friendly_report  # noqa: E402
from app.security.data_cipher import DataCipher, EncryptedValue  # noqa: E402
from app.security.sessions import SESSION_COOKIE_NAME, issue_session  # noqa: E402
from app.services.usage_reports import (  # noqa: E402
    REPORT_TZ,
    build_block_request_report,
    build_top_apps_report,
    build_top_domains_report,
    build_usage_report,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def add_event(
    session,
    cipher: DataCipher,
    *,
    child_id: str,
    device_id: str,
    event_type: str,
    subject: str,
    day: date,
    duration: int | None = None,
) -> UsageEvent:
    encrypted = cipher.encrypt_text(subject, purpose="usage_events.subject")
    row = UsageEvent(
        ts=datetime(day.year, day.month, day.day, 12, tzinfo=REPORT_TZ).astimezone(timezone.utc),
        child_id=child_id,
        device_id=device_id,
        event_type=event_type,
        subject_ciphertext=encrypted.ciphertext,
        subject_nonce=encrypted.nonce,
        subject_key_id=encrypted.key_id,
        duration_sec=duration,
        policy_id=None,
    )
    session.add(row)
    session.flush()
    return row


def request_for(path: str, cookie: str | None = None) -> Request:
    headers = []
    if cookie:
        headers.append((b"cookie", f"{SESSION_COOKIE_NAME}={cookie}".encode("ascii")))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "headers": headers,
            "client": ("127.0.0.1", 45678),
            "server": ("127.0.0.1", 8000),
            "root_path": "",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
        }
    )


def main() -> None:
    parent_id = "task068-parent"
    other_parent_id = "task068-other-parent"
    child_id = "task068-child"
    other_child_id = "task068-other-child"
    device_id = "task068-device"
    other_device_id = "task068-other-device"
    today = datetime.now(REPORT_TZ).date()
    yesterday = today - timedelta(days=1)
    key = b"k" * 32
    cipher = DataCipher(key, "task068-test-key")
    previous_env = {
        "OPENGUARD_DATA_KEY_B64": os.environ.get("OPENGUARD_DATA_KEY_B64"),
        "OPENGUARD_DATA_KEY_ID": os.environ.get("OPENGUARD_DATA_KEY_ID"),
    }
    os.environ["OPENGUARD_DATA_KEY_B64"] = base64.b64encode(key).decode("ascii")
    os.environ["OPENGUARD_DATA_KEY_ID"] = cipher.key_id

    with tempfile.TemporaryDirectory(prefix="ogk-task068-") as temp:
        engine, sessions = create_store(Path(temp) / "child-report.sqlite3")
        try:
            with sessions() as session:
                for identity, email_byte in ((parent_id, b"p"), (other_parent_id, b"q")):
                    session.add(
                        Parent(
                            id=identity,
                            email_lookup_hash=email_byte * 32,
                            email_ciphertext=b"synthetic-email",
                            email_nonce=b"e" * 12,
                            email_key_id=cipher.key_id,
                            password_hash="synthetic-password-hash",
                        )
                    )
                child_name = cipher.encrypt_text("Minh Anh", purpose="children.display_name")
                other_name = cipher.encrypt_text("Child khác", purpose="children.display_name")
                session.add_all(
                    [
                        Child(
                            id=child_id,
                            parent_id=parent_id,
                            display_name_ciphertext=child_name.ciphertext,
                            display_name_nonce=child_name.nonce,
                            display_name_key_id=child_name.key_id,
                        ),
                        Child(
                            id=other_child_id,
                            parent_id=other_parent_id,
                            display_name_ciphertext=other_name.ciphertext,
                            display_name_nonce=other_name.nonce,
                            display_name_key_id=other_name.key_id,
                        ),
                    ]
                )
                session.flush()
                session.add_all(
                    [
                        Device(id=device_id, child_id=child_id, fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"d" * 32),
                        Device(id=other_device_id, child_id=other_child_id, fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"o" * 32),
                    ]
                )
                session.flush()

                add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="app_stop", subject="Math Reader", day=today, duration=1800)
                add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="app_stop", subject="Puzzle Game", day=today, duration=300)
                add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="app_stop", subject="Math Reader", day=yesterday, duration=1200)
                add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="app_stop", subject="Drawing", day=yesterday, duration=600)
                for domain in ("learn.example", "learn.example", "learn.example", "learn.example", "video.example"):
                    add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="domain_query", subject=domain, day=today)
                add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="blocked_app", subject="Puzzle Game", day=today)
                add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="blocked_domain", subject="video.example", day=yesterday)

                approved = add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="unlock_request", subject="extra_time", day=today, duration=900)
                rejected = add_event(session, cipher, child_id=child_id, device_id=device_id, event_type="unlock_request", subject="extra_time", day=yesterday, duration=900)
                false_report_domain = cipher.encrypt_text("learn.example", purpose="false_block_reports.domain")
                false_report = FalseBlockReport(
                    id="task068-false-block",
                    child_id=child_id,
                    device_id=device_id,
                    domain_ciphertext=false_report_domain.ciphertext,
                    domain_nonce=false_report_domain.nonce,
                    domain_key_id=false_report_domain.key_id,
                    status="pending",
                    created_at=datetime(today.year, today.month, today.day, 13, tzinfo=REPORT_TZ).astimezone(timezone.utc),
                )
                session.add(false_report)
                session.flush()
                for event, decision in ((approved, "approved"), (rejected, "rejected")):
                    session.add(
                        RequestDecision(
                            parent_id=parent_id,
                            child_id=child_id,
                            device_id=device_id,
                            request_type="extra_time",
                            unlock_request_event_id=event.id,
                            decision=decision,
                            created_at=datetime.now(timezone.utc),
                        )
                    )
                session.add(
                    RequestDecision(
                        parent_id=parent_id,
                        child_id=child_id,
                        device_id=device_id,
                        request_type="false_block",
                        false_block_report_id=false_report.id,
                        decision="rejected",
                        created_at=datetime.now(timezone.utc),
                    )
                )
                # These rows must never leak into the selected child's report.
                add_event(session, cipher, child_id=other_child_id, device_id=other_device_id, event_type="app_stop", subject="Other App", day=today, duration=9999)
                add_event(session, cipher, child_id=other_child_id, device_id=other_device_id, event_type="domain_query", subject="other.example", day=today)
                add_event(session, cipher, child_id=other_child_id, device_id=other_device_id, event_type="blocked_domain", subject="other.example", day=today)
                session.commit()

            decoder = lambda ciphertext, nonce, key_id, purpose: cipher.decrypt_text(
                EncryptedValue(ciphertext, nonce, key_id), purpose=purpose
            )
            with sessions() as session:
                parent_report = {
                    "usage": build_usage_report(session, child_id, today=today),
                    "apps": build_top_apps_report(
                        session,
                        child_id,
                        decode_subject=lambda c, n, k: decoder(c, n, k, "usage_events.subject"),
                        today=today,
                    ),
                    "domains": build_top_domains_report(
                        session,
                        child_id,
                        decode_subject=lambda c, n, k: decoder(c, n, k, "usage_events.subject"),
                        today=today,
                    ),
                    "activity": build_block_request_report(session, child_id, decode_subject=decoder, today=today),
                }
                token, _ = issue_session(session, parent_id)
                session.commit()

                path = f"/parent/children/{child_id}/child-report"
                response = get_child_friendly_report(child_id, request_for(path, token), session)
                html = response.body.decode("utf-8")
                usage_today = next(item for item in parent_report["usage"]["daily"] if item["date"] == today.isoformat())
                require(response.status_code == 200, f"Expected report HTTP 200, got {response.status_code}")
                require(response.headers.get("cache-control") == "no-store", "Child report must be no-store")
                require(usage_today["duration"] in html, "Today's child duration differs from parent report")
                require([item["name"] for item in parent_report["apps"]["apps"]] == ["Math Reader", "Drawing", "Puzzle Game"], "Unexpected synthetic parent app ranking")
                require(all(item["name"] in html and item["duration"] in html for item in parent_report["apps"]["apps"]), "Child app list differs from parent top-app report")
                require([item["domain"] for item in parent_report["domains"]["domains"]] == ["learn.example", "video.example"], "Unexpected synthetic parent domain ranking")
                require(all(item["domain"] in html and f"{item['count']} lượt hỏi" in html for item in parent_report["domains"]["domains"]), "Child domain list differs from parent top-domain report")
                print("Today duration and complete app/domain rankings match the parent reports: PASS")

                activity = parent_report["activity"]
                require(activity["blocked_total"] == 2 and activity["blocked_app_count"] == 1 and activity["blocked_domain_count"] == 1, "Unexpected synthetic block totals")
                require(str(activity["blocked_total"]) in html and str(activity["blocked_app_count"]) in html and str(activity["blocked_domain_count"]) in html, "Child block totals differ from parent report")
                require(all(item["subject"] in html for item in activity["blocks"]), "Child recent block list differs from parent report")
                require(all(item["subject"] in html and item["requested_at"] in html for item in activity["requests"]), "Child request list differs from parent report")
                require("Đã đồng ý" in html and "Chưa đồng ý" in html and "Đang chờ" not in html, "Child request decisions do not match parent states")
                require(parent_report["apps"]["window_start"].strftime("%d/%m/%Y") in html, "Child report start date differs from parent eight-week window")
                require(parent_report["apps"]["window_end"].strftime("%d/%m/%Y") in html, "Child report end date differs from parent eight-week window")
                require("Other App" not in html and "other.example" not in html, "Another child's synthetic data leaked")
                print("Block counts, recent block rows, request decisions, date window, and child scope match: PASS")

                no_session = get_child_friendly_report(child_id, request_for(path), session)
                require(no_session.status_code == 303 and no_session.headers.get("location") == "/auth/login", "Unauthenticated request should redirect to login")
                try:
                    get_child_friendly_report(
                        other_child_id,
                        request_for(f"/parent/children/{other_child_id}/child-report", token),
                        session,
                    )
                except HTTPException as exc:
                    require(exc.status_code == 404, "Wrong child request should return HTTP 404")
                else:
                    raise RuntimeError("Parent must not view another parent's child report")
                print("Parent session is required and another parent's child is denied: PASS")
        finally:
            engine.dispose()

    for name, value in previous_env.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    print("TASK-068 child-report verification: PASS (temporary database removed; synthetic data only)")


if __name__ == "__main__":
    main()
