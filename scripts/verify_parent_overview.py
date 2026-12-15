"""Verify the parent dashboard overview, pending-request badges and device names.

Uses a temporary database and synthetic parents, children and devices only.
Checks: today's usage against the latest quota, pending counts for the three
request types, encrypted device names with owner scoping, validation and audit,
plain-language device rows, and removal of names when a child's data is deleted.
"""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from sqlalchemy import select
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AuditRecord, Child, Device, DeviceHeartbeat, DeviceWebFilter, DeviceLabel, FalseBlockReport, Parent,
    RequestDecision, RewardTask, UsageEvent,
)
from app.routes import parent_policies  # noqa: E402
from app.routes.parent_policies import parent_dashboard, rename_device  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.sessions import SESSION_COOKIE_NAME, issue_session  # noqa: E402
from app.services.usage_reports import format_duration  # noqa: E402
from app.services.child_data_deletion import request_child_data_deletion  # noqa: E402
from app.services.parent_overview import child_policy_summary, dashboard_activity, granted_seconds_today, pending_request_counts, pending_request_items  # noqa: E402
from app.services.policies import save_daily_quota_version, save_policy_version  # noqa: E402
from app.services.usage_reports import REPORT_TZ  # noqa: E402


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def put_request(path: str) -> Request:
    return Request({
        "type": "http", "method": "PUT", "scheme": "http", "path": path, "query_string": b"",
        "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000), "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8000"), (b"origin", b"http://127.0.0.1:8000")],
    })


def encrypted(cipher: DataCipher, text: str, purpose: str) -> dict[str, object]:
    value = cipher.encrypt_text(text, purpose=purpose)
    return {"ciphertext": value.ciphertext, "nonce": value.nonce, "key_id": value.key_id}


def main() -> None:
    env = {
        "OPENGUARD_DATA_KEY_ID": "overview-test",
        "OPENGUARD_DATA_KEY_B64": base64.b64encode(os.urandom(32)).decode(),
    }
    with tempfile.TemporaryDirectory(prefix="ogk-overview-") as temp, patch.dict(os.environ, env):
        engine, sessions = create_store(Path(temp) / "server.sqlite3")
        try:
            run(sessions)
        finally:
            engine.dispose()
    print("Parent overview verification: PASS (temporary database removed; no real child data)")


def run(sessions) -> None:
    cipher = DataCipher.from_environment()
    now = datetime.now(timezone.utc)
    with sessions.begin() as db:
        for parent_id, byte in (("own", b"o"), ("other", b"x")):
            db.add(Parent(id=parent_id, email_lookup_hash=byte * 32, email_ciphertext=b"e", email_nonce=b"n" * 12,
                          email_key_id=cipher.key_id, password_hash="synthetic"))
        db.flush()
        for child_id, parent_id, name in (("kid", "own", "Bé An"), ("other-kid", "other", "Bé khác")):
            value = encrypted(cipher, name, "children.display_name")
            db.add(Child(id=child_id, parent_id=parent_id, display_name_ciphertext=value["ciphertext"],
                         display_name_nonce=value["nonce"], display_name_key_id=value["key_id"]))
        db.flush()
        for device_id, child_id, enrolled in (
            ("dev-first", "kid", now - timedelta(days=3)),
            ("dev-second", "kid", now - timedelta(days=1)),
            ("dev-other", "other-kid", now),
        ):
            db.add(Device(id=device_id, child_id=child_id, fingerprint_minimal={"platform": "windows"},
                          device_secret_hash=os.urandom(32), enrolled_at=enrolled))
        db.flush()
        signing_key = Ed25519PrivateKey.generate()
        policy = save_daily_quota_version(db, parent_id="own", child_id="kid", weekday_minutes=120,
                                          weekend_minutes=120, data_cipher=cipher, signing_key=signing_key,
                                          signing_key_id="overview-signing")
        db.add(DeviceHeartbeat(device_id="dev-first", agent_status="running", quota_used_seconds=3600,
                               reported_policy_version=policy.version, received_at=now))
        db.add(DeviceHeartbeat(device_id="dev-second", agent_status="degraded", quota_used_seconds=600,
                               reported_policy_version=policy.version - 1 if policy.version > 1 else 0, received_at=now))
        # Pending: two extra-time requests (one decided), one false-block report, one submitted reward.
        events = []
        for _ in range(2):
            subject = encrypted(cipher, "extra_time", "usage_events.subject")
            event = UsageEvent(child_id="kid", device_id="dev-first", ts=now, event_type="unlock_request",
                               subject_ciphertext=subject["ciphertext"], subject_nonce=subject["nonce"],
                               subject_key_id=subject["key_id"], duration_sec=900)
            db.add(event)
            events.append(event)
        for child_id, device_id, kind, seconds, timestamp in (
            ("kid", "dev-first", "app_stop", 600, now),
            ("kid", "dev-first", "app_stop", 300, now - timedelta(days=6)),
            ("kid", "dev-first", "app_stop", 7200, now - timedelta(days=7)),
            ("kid", "dev-first", "blocked_app", None, now),
            ("other-kid", "dev-other", "app_stop", 3600, now),
            ("other-kid", "dev-other", "blocked_domain", None, now),
        ):
            subject = encrypted(cipher, "sample.exe", "usage_events.subject")
            db.add(UsageEvent(child_id=child_id, device_id=device_id, ts=timestamp, event_type=kind,
                              subject_ciphertext=subject["ciphertext"], subject_nonce=subject["nonce"],
                              subject_key_id=subject["key_id"], duration_sec=seconds))
        db.flush()
        db.add(RequestDecision(parent_id="own", child_id="kid", device_id="dev-first", request_type="extra_time",
                               unlock_request_event_id=events[0].id, decision="approved", created_at=now))
        domain = encrypted(cipher, "learn.example", "false_block_reports.domain")
        db.add(FalseBlockReport(child_id="kid", device_id="dev-first", domain_ciphertext=domain["ciphertext"],
                                domain_nonce=domain["nonce"], domain_key_id=domain["key_id"], status="pending"))
        title = encrypted(cipher, "Đọc sách", "reward_tasks.title")
        db.add(RewardTask(parent_id="own", child_id="kid", title_ciphertext=title["ciphertext"],
                          title_nonce=title["nonce"], title_key_id=title["key_id"], reward_minutes=15,
                          status="submitted"))
        token, _ = issue_session(db, "own")

    with sessions() as db:
        counts = pending_request_counts(db, "kid")
        check(counts == {"extra_time": 1, "false_block": 1, "reward": 1, "total": 3}, f"pending counts wrong: {counts}")
        check(pending_request_counts(db, "other-kid")["total"] == 0, "pending counts leaked across children")
        activity = dashboard_activity(db, ["kid"], now.astimezone(REPORT_TZ).date())
        check(activity["blocked_apps"] == 1 and activity["blocked_domains"] == 0, "activity counts leaked across children")
        check([day["percent"] for day in activity["daily"]] == [50, 0, 0, 0, 0, 0, 100],
              "activity uses the wrong date range or includes a different family's events")
        child_rules = child_policy_summary(db, cipher, "kid")
        check(child_rules["remaining"] == "1 giờ" and child_rules["remaining_percent"] == 50,
              "child ring does not use the current heartbeat and base quota")
        # Minutes the child's computer reports adding: today's count for that machine only.
        today = now.astimezone(REPORT_TZ).date()
        check(granted_seconds_today(db, cipher, "kid", today) == {}, "an approval the machine has not applied counted as added time")
        for device_id, child_id, timestamp, seconds in (
            ("dev-first", "kid", now, 900), ("dev-first", "kid", now, 1800), ("dev-second", "kid", now, 600),
            ("dev-first", "kid", now - timedelta(days=1), 3600), ("dev-other", "other-kid", now, 7200),
        ):
            subject = encrypted(cipher, "extra_time" if seconds == 900 else "reward_task", "usage_events.subject")
            db.add(UsageEvent(child_id=child_id, device_id=device_id, ts=timestamp, event_type="override_granted",
                              subject_ciphertext=subject["ciphertext"], subject_nonce=subject["nonce"],
                              subject_key_id=subject["key_id"], duration_sec=seconds))
        db.flush()
        check(granted_seconds_today(db, cipher, "kid", today)
              == {"dev-first": {"extra_time": 900, "reward": 1800}, "dev-second": {"extra_time": 0, "reward": 600}},
              "added time must be per machine, today only, and scoped to the child")
        rewarded = child_policy_summary(db, cipher, "kid")
        check(rewarded["quota"] == format_duration(165 * 60) and rewarded["remaining"] == format_duration(105 * 60),
              f"child page must include the added minutes: {rewarded}")
        dashboard = parent_policies.parent_dashboard(Request({
            "type": "http", "method": "GET", "path": "/parent/dashboard", "raw_path": b"/parent/dashboard", "scheme": "https",
            "client": ("127.0.0.1", 10000), "server": ("127.0.0.1", 8443), "query_string": b"",
            "headers": [(b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode())], "router": app.router, "app": app,
        }), db).body.decode()
        check(all(text in dashboard for text in ("<dd>120 phút</dd>", "<span>Xin thêm giờ</span><b>+15 phút</b>", "<span>Nhiệm vụ thưởng</span><b>+30 phút</b>", "<dd>60 phút</dd>", "<dd>105 phút</dd>")),
              "parent dashboard differs from the child's countdown after a reward")
        # Rendering the dashboard commits its CSRF token, so remove the sample grants again.
        for event in db.query(UsageEvent).filter_by(event_type="override_granted"):
            db.delete(event)
        db.commit()
    print("Reward minutes: both web pages use what the machine really added, per machine and day: PASS")
    print("Pending counts: undecided extra time, pending false-block, submitted reward only: PASS")

    route = next(r for r in parent_policies.router.routes if getattr(r, "path", "") == "/parent/devices/{device_id}/name")
    check(parent_policies._require_parent_csrf in {d.call for d in route.dependant.dependencies}, "rename is not CSRF-protected")
    with sessions() as db:
        owner = SimpleNamespace(parent_id="own")
        result = rename_device("dev-first", {"name": "  Laptop   của An  "}, put_request("/parent/devices/dev-first/name"), owner, db)
        check(result["name"] == "Laptop của An", "name was not normalised")
        for device_id, payload, parent, detail in (
            ("dev-other", {"name": "Lấy máy"}, owner, "device_not_found"),
            ("dev-first", {"name": "x" * 41}, owner, "device_name_too_long"),
            ("dev-first", {"name": "   "}, owner, "device_name_required"),
            ("dev-first", {"name": "a\x01b"}, owner, "device_name_invalid"),
            ("dev-first", {"name": "ok", "extra": 1}, owner, "device_name_required"),
            ("dev-first", {"name": "Lấy máy"}, SimpleNamespace(parent_id="other"), "device_not_found"),
        ):
            try:
                rename_device(device_id, payload, put_request(f"/parent/devices/{device_id}/name"), parent, db)
            except HTTPException as exc:
                check(exc.detail == detail, f"expected {detail}, got {exc.detail}")
            else:
                raise AssertionError(f"rename {device_id} {payload} was accepted")
        label = db.get(DeviceLabel, "dev-first")
        check(label is not None and "Laptop".encode() not in label.name_ciphertext, "device name is not encrypted at rest")
        check(db.scalar(select(AuditRecord).where(AuditRecord.action == "device.rename")) is not None, "rename not audited")
    print("Rename: owner-only, CSRF, normalised, length/control checks, encrypted, audited: PASS")

    request = Request({
        "type": "http", "method": "GET", "path": "/parent/dashboard", "scheme": "https",
        "client": ("127.0.0.1", 10000), "server": ("127.0.0.1", 8443), "query_string": b"",
        "headers": [(b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode())],
        "router": app.router, "app": app,
    })
    with sessions() as db:
        response = parent_dashboard(request, db)
    check(response.status_code == 200, "dashboard did not render")
    html = response.body.decode()
    check("<dd>120 phút</dd>" in html and html.count("<dd>60 phút</dd>") == 2 and "15 phút đang chờ máy nhận" in html and html.count("chờ duyệt</small>") == 2, "today's usage vs quota missing")
    check('aria-label="Đã dùng 50 phần trăm hạn mức hôm nay"' in html, "progress percentage wrong")
    with sessions() as db:
        items = pending_request_items(db, cipher, "kid")
        check([item["kind"] for item in items] == ["extra_time", "reward", "false_block"], f"review items wrong: {items}")
        check(pending_request_items(db, cipher, "other-kid") == [], "review items leaked across children")
    check(html.count('<article class="review-item"') == 3 and "Bé An xin thêm 15 phút" in html
          and "Đọc sách" in html and "learn.example" in html, "quick review rows missing")
    check(f'data-url="/parent/children/kid/requests/extra-time/{items[0]["id"]}/"' in html
          and f'data-url="/parent/children/kid/reward-tasks/{items[1]["id"]}/"' in html, "quick review targets wrong")
    check('href="/parent/children/kid/requests#false_block">Xem lại</a>' in html, "false-block review link missing")
    print("Quick review lists only undecided requests of this parent's children and posts to the audited routes: PASS")
    check('<span class="badge" aria-hidden="true">3</span>' in html, "pending badge missing")
    check("<strong>2/2</strong>" in html and "<strong data-pending-total>3</strong>" in html, "overview tiles wrong")
    check("1 máy báo dịch vụ có vấn đề" in html and "Tất cả máy vừa liên lạc" not in html,
          "dashboard signalled a healthy state for a degraded device")
    check("Laptop của An" in html and "Máy tính 2" in html, "device names / numbering missing")
    check("Đang chờ máy nhận cài đặt mới" in html, "settings status wording missing")
    check("Ghép ngày" in html and "Chính sách " not in html and "Bé khác" not in html, "jargon or other family's data shown")
    check("web-filter-note" not in html, "a filter warning appeared without a report")
    for state, recent, text in (("other_account", True, "Lọc web đang tắt."), ("unavailable", True, "Lọc web chưa chạy được."),
                                ("on", True, None), ("other_account", False, None)):
        with sessions() as db:
            db.merge(DeviceWebFilter(device_id="dev-first", state=state, received_at=now))
            beats = {beat.device_id: beat for beat in db.scalars(select(DeviceHeartbeat))}
            beats["dev-first"].received_at = now if recent else now - timedelta(hours=1)
            beats["dev-second"].agent_status = "running"
            db.commit()
            page = parent_dashboard(request, db).body.decode()
            check(page.count("web-filter-note") == (1 if text else 0) and (text is None or text in page),
                  f"wrong filter warning for {state}, recent={recent}")
            check(("1 máy đang tắt lọc web" in page) == bool(text), f"wrong filter headline for {state}, recent={recent}")
            beats["dev-first"].received_at, beats["dev-second"].agent_status = now, "degraded"
            db.delete(db.get(DeviceWebFilter, "dev-first"))
            db.commit()
    print("Web filter warning: shown only for a connected device that reports it off: PASS")
    print("Dashboard shows overview tiles, today's figures, badge and friendly device rows: PASS")
    check('href="#child-kid"' in html and 'id="child-kid"' in html, "sidebar child anchor missing")
    check('<span class="nav-count" aria-label="3 yêu cầu chờ">3</span>' in html, "sidebar pending count missing")
    for path in ("quota", "schedule", "reward-tasks/page", "applications", "domains", "requests#false_block",
                 "usage", "usage/apps", "usage/domains", "reports/blocks", "audit", "child-report"):
        check(f'href="/parent/children/kid/{path}"' in html, f"grouped link {path} missing")
    check(html.count('<nav class="child-links"') == 1 and html.count('exit-panel" data-exit-url=') == 1, "main links or exit-code row missing")
    print("Dashboard sidebar lists children with counts; main links and other settings kept: PASS")

    # Opt-in browser notice: counts only, this parent's children only, 401 when signed out.
    with sessions() as db:
        summary = parent_policies.parent_pending_summary(request, db)
    body = summary.body.decode()
    check(summary.status_code == 200 and summary.headers.get("cache-control") == "no-store", "pending summary response")
    import json as _json
    check(_json.loads(body) == {"extra_time": 1, "false_block": 1, "reward": 1, "total": 3}, f"pending summary wrong: {body}")
    check("kid" not in body and "An" not in body and "example" not in body, "pending summary must not name children or sites")
    signed_out = Request({
        "type": "http", "method": "GET", "path": "/parent/pending-summary", "scheme": "https",
        "client": ("127.0.0.1", 10000), "server": ("127.0.0.1", 8443), "query_string": b"",
        "headers": [], "router": app.router, "app": app,
    })
    with sessions() as db:
        check(parent_policies.parent_pending_summary(signed_out, db).status_code == 401, "pending summary without session")
    with sessions() as db:
        names = parent_policies.parent_child_names(request, db)
        check(parent_policies.parent_child_names(signed_out, db).status_code == 401, "child names without session")
    listed = _json.loads(names.body.decode())["children"]
    check([(child["id"], child["pending"]) for child in listed] == [("kid", 3)] and listed[0]["name"],
          f"child switcher must list only this parent's children: {listed}")
    with sessions() as db:
        page = parent_policies.get_child_requests_page("kid", request, db).body.decode()
    waiting = page.split("Đã xử lý</h2>")[0]
    check(all(f'<article class="card request" data-kind="{kind}"' in waiting for kind in ("extra_time", "false_block", "reward")),
          "requests page must show the three waiting kinds together")
    print("Child switcher list is owner-scoped; requests page joins the three kinds from real tables: PASS")
    print("Pending summary for the browser notice: owner-scoped counts only, 401 when signed out: PASS")

    with sessions.begin() as db:
        day = [index in {0, 1, 3, 47} for index in range(48)]
        save_policy_version(
            db, parent_id="own", child_id="kid", data_cipher=cipher,
            signing_key=signing_key, signing_key_id="overview-signing",
            payload={
                "daily_quota": {"weekday_minutes": 120, "weekend_minutes": 120},
                "weekly_schedule": {"days": [day] * 7},
                "application_policy": {"rules": [
                    {"app_id": "study", "process_name": "study.exe", "action": "allow"},
                    {"app_id": "game", "process_name": "games.exe", "action": "block"},
                ]},
            },
        )
        saved_rules = child_policy_summary(db, cipher, "kid")
        check(saved_rules["time_ranges"] == ["00:00 – 01:00", "01:30 – 02:00", "23:30 – 24:00"],
              "child schedule must merge adjacent allow cells without losing midnight")
        check(saved_rules["allowed_apps"] == ["study.exe"], "child allowed app list includes a blocked rule")
        check(saved_rules["remaining"] is None, "outdated policy heartbeat populated the child quota ring")
    print("Child overview uses saved schedule and explicitly allowed apps; outdated heartbeat excluded: PASS")

    with sessions.begin() as db:
        request_child_data_deletion(db, parent_id="own", child_id="kid")
    with sessions() as db:
        check(db.get(DeviceLabel, "dev-first") is None, "device name survived child deletion")
    print("Child data deletion removes device names: PASS")


if __name__ == "__main__":
    main()
