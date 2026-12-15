"""Verify parent audit logging and access control with an isolated SQLite DB."""

from __future__ import annotations

import base64
import html
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import AuditRecord, Child, Device, FalseBlockReport, Parent, UsageEvent  # noqa: E402
from app.routes.parent_audit import get_child_audit_page  # noqa: E402
from app.routes.parent_policies import (  # noqa: E402
    decide_child_request,
    put_child_applications,
    put_child_domains,
    put_child_quota,
    put_child_schedule,
)
from app.schemas.applications import ApplicationPolicy, ApplicationRule  # noqa: E402
from app.schemas.domains import DomainFilterPolicy  # noqa: E402
from app.schemas.parent_policies import DailyQuotaWriteRequest  # noqa: E402
from app.schemas.schedule import WeeklySchedule  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session, issue_session  # noqa: E402
from app.services.audit_log import decrypt_audit_value  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def make_request(path: str, token: str, method: str = "PUT") -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "headers": [
                (b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode("ascii")),
                (b"origin", b"http://127.0.0.1:8000"),
            ],
            "client": ("127.0.0.1", 48123),
            "server": ("127.0.0.1", 8000),
            "root_path": "",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
        }
    )


def main() -> None:
    parent_id, other_parent_id = "task069-parent", "task069-other-parent"
    child_id, other_child_id = "task069-child", "task069-other-child"
    device_id, other_device_id = "task069-device", "task069-other-device"
    key = b"a" * 32
    cipher = DataCipher(key, "task069-test-key")
    env_names = (
        "OPENGUARD_DATA_KEY_B64",
        "OPENGUARD_DATA_KEY_ID",
        "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64",
        "OPENGUARD_POLICY_SIGNING_KEY_ID",
    )
    previous_env = {name: os.environ.get(name) for name in env_names}
    os.environ["OPENGUARD_DATA_KEY_B64"] = base64.b64encode(key).decode("ascii")
    os.environ["OPENGUARD_DATA_KEY_ID"] = cipher.key_id
    os.environ["OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"] = base64.b64encode(b"s" * 32).decode("ascii")
    os.environ["OPENGUARD_POLICY_SIGNING_KEY_ID"] = "task069-test-signing"

    try:
        with tempfile.TemporaryDirectory(prefix="ogk-task069-") as temp:
            engine, sessions = create_store(Path(temp) / "audit.sqlite3")
            try:
                with sessions() as session:
                    for identity, email_byte in ((parent_id, b"p"), (other_parent_id, b"q")):
                        session.add(
                            Parent(
                                id=identity,
                                email_lookup_hash=email_byte * 32,
                                email_ciphertext=b"test",
                                email_nonce=b"e" * 12,
                                email_key_id=cipher.key_id,
                                password_hash="synthetic-hash",
                            )
                        )
                    child_name = cipher.encrypt_text("Test Child", purpose="children.display_name")
                    session.add_all(
                        [
                            Child(id=child_id, parent_id=parent_id, display_name_ciphertext=child_name.ciphertext, display_name_nonce=child_name.nonce, display_name_key_id=child_name.key_id),
                            Child(id=other_child_id, parent_id=other_parent_id, display_name_ciphertext=child_name.ciphertext, display_name_nonce=child_name.nonce, display_name_key_id=child_name.key_id),
                        ]
                    )
                    session.flush()
                    session.add_all(
                        [
                            Device(id=device_id, child_id=child_id, fingerprint_minimal={"platform": "windows"}, device_secret_hash=b"d" * 32),
                            Device(id=other_device_id, child_id=other_child_id, fingerprint_minimal={"platform": "windows"}, device_secret_hash=b"o" * 32),
                        ]
                    )
                    session.flush()
                    token, auth_session = issue_session(session, parent_id)
                    now = datetime.now(timezone.utc)
                    request_subject = cipher.encrypt_text("extra_time", purpose="usage_events.subject")
                    unlock_event = UsageEvent(
                        ts=now,
                        child_id=child_id,
                        device_id=device_id,
                        event_type="unlock_request",
                        subject_ciphertext=request_subject.ciphertext,
                        subject_nonce=request_subject.nonce,
                        subject_key_id=request_subject.key_id,
                        duration_sec=900,
                        policy_id=None,
                    )
                    false_domain = cipher.encrypt_text("review.example", purpose="false_block_reports.domain")
                    false_report = FalseBlockReport(
                        id="task069-false-block",
                        child_id=child_id,
                        device_id=device_id,
                        domain_ciphertext=false_domain.ciphertext,
                        domain_nonce=false_domain.nonce,
                        domain_key_id=false_domain.key_id,
                        status="pending",
                        created_at=now,
                    )
                    session.add_all([unlock_event, false_report])
                    session.commit()
                    unlock_id = unlock_event.id

                with sessions() as session:
                    auth_session = get_active_session(session, token)
                    require(auth_session is not None, "Could not load the synthetic parent session")
                    prefix = f"/parent/children/{child_id}"
                    request = make_request(f"{prefix}/quota", token)
                    for quota in (
                        DailyQuotaWriteRequest(weekday_minutes=90, weekend_minutes=120),
                        DailyQuotaWriteRequest(weekday_minutes=100, weekend_minutes=150),
                    ):
                        put_child_quota(child_id, quota, request, auth_session, session)

                    request = make_request(f"{prefix}/schedule", token)
                    for value in (False, True):
                        put_child_schedule(child_id, WeeklySchedule(days=[[value] * 48 for _ in range(7)]), request, auth_session, session)

                    request = make_request(f"{prefix}/applications", token)
                    for digest, action in (("a" * 64, "block"), ("b" * 64, "allow")):
                        app_policy = ApplicationPolicy(
                            rules=[ApplicationRule(app_id="game-demo", process_name="game.exe", sha256=digest, action=action)]
                        )
                        put_child_applications(child_id, app_policy, request, auth_session, session)

                    request = make_request(f"{prefix}/domains", token)
                    for allowed in ([], ["school.example"]):
                        put_child_domains(
                            child_id,
                            DomainFilterPolicy(blocked_domains=["blocked.example"], allowed_domains=allowed),
                            request,
                            auth_session,
                            session,
                        )

                    decision_request = make_request(f"{prefix}/requests/extra-time/{unlock_id}/approved", token, method="POST")
                    decide_child_request(child_id, "extra-time", str(unlock_id), "approved", decision_request, auth_session=auth_session, db=session)
                    decision_request = make_request(f"{prefix}/requests/false-block/{false_report.id}/rejected", token, method="POST")
                    decide_child_request(child_id, "false-block", false_report.id, "rejected", decision_request, auth_session=auth_session, db=session)
                    session.commit()
                    print("Quota, schedule, application, domain, and both request decisions save successfully: PASS")

                    records = session.scalars(
                        select(AuditRecord).where(AuditRecord.parent_id == parent_id).order_by(AuditRecord.id)
                    ).all()
                    actions = [row.action for row in records]
                    expected_actions = [
                        "policy.quota.update", "policy.quota.update",
                        "policy.weekly_schedule.update", "policy.weekly_schedule.update",
                        "policy.applications.update", "policy.applications.update",
                        "policy.domains.update", "policy.domains.update",
                        "request.extra_time.decision", "request.false_block.decision",
                    ]
                    require(actions == expected_actions, f"Unexpected audit action sequence: {actions}")
                    for row in records:
                        require(row.actor_type == "parent" and row.actor_id == parent_id, "Audit actor identity missing or incorrect")
                        require(row.created_at is not None and row.ip_ciphertext and row.ip_nonce, "Audit timestamp/IP missing")
                        require(row.before_ciphertext and row.before_nonce and row.after_ciphertext and row.after_nonce, "Audit before/after missing")
                        require(b"127.0.0.1" not in row.ip_ciphertext, "IP was stored as plaintext")
                    require(b"policy_version" not in row.before_ciphertext and b"policy_version" not in row.after_ciphertext, "Policy snapshot was stored as plaintext")
                    print("Every successful change has actor, time, encrypted IP, and encrypted before/after values: PASS")

                    latest = {}
                    for action in set(expected_actions):
                        latest[action] = next(row for row in reversed(records) if row.action == action)
                    snapshots = {}
                    for action, row in latest.items():
                        before_text = decrypt_audit_value(cipher, row.before_ciphertext, row.before_nonce, row.value_key_id, field="before")
                        after_text = decrypt_audit_value(cipher, row.after_ciphertext, row.after_nonce, row.value_key_id, field="after")
                        snapshots[action] = (json.loads(before_text), json.loads(after_text))
                    require(snapshots["policy.quota.update"][0]["value"] == {"weekday_minutes": 90, "weekend_minutes": 120}, "Quota old value mismatch")
                    require(snapshots["policy.quota.update"][1]["value"] == {"weekday_minutes": 100, "weekend_minutes": 150}, "Quota new value mismatch")
                    require(snapshots["policy.weekly_schedule.update"][0]["value"]["days"][0][0] is False, "Schedule old value mismatch")
                    require(snapshots["policy.weekly_schedule.update"][1]["value"]["days"][0][0] is True, "Schedule new value mismatch")
                    require(snapshots["policy.applications.update"][0]["value"]["rules"][0]["action"] == "block", "App old value mismatch")
                    require(snapshots["policy.applications.update"][1]["value"]["rules"][0]["action"] == "allow", "App new value mismatch")
                    require(snapshots["policy.domains.update"][0]["value"]["allowed_domains"] == [], "Domain old value mismatch")
                    require(snapshots["policy.domains.update"][1]["value"]["allowed_domains"] == ["school.example"], "Domain new value mismatch")
                    require(snapshots["request.extra_time.decision"][0]["status"] == "pending" and snapshots["request.extra_time.decision"][1]["status"] == "approved", "Extra-time before/after mismatch")
                    require(snapshots["request.false_block.decision"][0]["status"] == "pending" and snapshots["request.false_block.decision"][1]["status"] == "rejected", "False-block before/after mismatch")
                    print("Before/after snapshots match all four policy types and both request decisions: PASS")

                    audit_response = get_child_audit_page(child_id, make_request(f"{prefix}/audit", token, method="GET"), session)
                    audit_html = html.unescape(audit_response.body.decode("utf-8"))
                    require(audit_response.status_code == 200 and audit_response.headers.get("cache-control") == "no-store", "Audit page status/cache headers invalid")
                    require("127.0.0.1" in audit_html and "school.example" in audit_html and "100" in audit_html, "Audit page omitted IP or before/after details")
                    require("password" not in audit_html.casefold() and "bearer" not in audit_html.casefold() and "credential" not in audit_html.casefold(), "Audit page disclosed a credential field")
                    print("Owner's audit page shows decrypted IP and values, without credentials: PASS")

                    try:
                        get_child_audit_page(other_child_id, make_request(f"/parent/children/{other_child_id}/audit", token, method="GET"), session)
                    except HTTPException as exc:
                        require(exc.status_code == 404, "Cross-family audit access should return HTTP 404")
                    else:
                        raise RuntimeError("Cross-family audit access was not rejected")
                    print("Parent cannot view another family's audit history: PASS")
            finally:
                engine.dispose()
    finally:
        for name, value in previous_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    print("TASK-069 audit-log verification: PASS (temporary database removed; synthetic data only)")


if __name__ == "__main__":
    main()
