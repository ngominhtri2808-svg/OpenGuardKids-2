"""Check application scope, category rules, group budgets, time events, audit and the child's own report.

Uses temporary stores and synthetic accounts. The one real process it stops is a
uniquely named copy of a Windows console tool that this script started itself.
"""

from __future__ import annotations

import base64
import os
import queue
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.security import HTTPAuthorizationCredentials  # noqa: E402
from sqlalchemy import select  # noqa: E402
from starlette.requests import Request  # noqa: E402

from app import windows_app_controller as controller  # noqa: E402
from app.agent_runtime import AgentRuntime  # noqa: E402
from app.application_identity import sha256_file  # noqa: E402
from app.category_filter import RULE_SET_BY, effective_domain_policy  # noqa: E402
from app.database import create_store  # noqa: E402
from app.dns_filter import decide_domain  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import AuditRecord, AuthSession, Child, Device, Parent, Policy  # noqa: E402
from app.routes import child_view, parent_audit, parent_policies, parent_usage_reports, reward_tasks  # noqa: E402
from app.schemas.applications import ApplicationPolicy  # noqa: E402
from app.schemas.parent_policies import ParentChildCreateRequest, ProtectionWriteRequest  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.sessions import SESSION_COOKIE_NAME, get_active_session, issue_session  # noqa: E402
from app.services.child_data_deletion import request_child_data_deletion  # noqa: E402
from app.services.event_ingestion import persist_usage_event  # noqa: E402
from app.services.policies import decode_policy_payload  # noqa: E402
from app.services.reward_tasks import submit_reward_task  # noqa: E402
from app.tray_agent import child_report_text  # noqa: E402


CHILD, DEVICE = "gap-child", "gap-device"


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def own_sid() -> str:
    import win32api
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), 8)
    return win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token, win32security.TokenUser)[0])


def verify_process_scope(root: Path) -> None:
    """Outside the lab folder: recognise by name and by hash, and leave everything else alone."""
    windows = Path(os.environ["SystemRoot"])
    check(controller.is_protected(windows / "explorer.exe"), "the Windows shell is not protected")
    check(controller.is_protected(PROJECT_ROOT / "anything.exe"), "the agent's own folder is not protected")
    check(not controller.is_protected(root / "explorer.exe"), "a renamed look-alike is protected")

    name = f"ogk-gap-{uuid4().hex[:8]}.exe"
    original = root / name
    shutil.copyfile(windows / "System32" / "ping.exe", original)
    with original.open("ab") as stream:  # A unique hash cannot match any real program.
        stream.write(uuid4().bytes)
    renamed = root / f"renamed-{name}"
    shutil.copyfile(original, renamed)
    sid = own_sid()
    rules = {
        "name": [{"app_id": "by-name", "process_name": name, "action": "block"}],
        "hash": [{"app_id": "by-hash", "process_name": name, "sha256": sha256_file(original), "action": "block"}],
    }
    for label, executable, expected in (
        ("name", original, True), ("hash", original, True), ("hash", renamed, True), ("name", renamed, False),
    ):
        process = subprocess.Popen(
            [str(executable), "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            check(controller.foreground_application(process.pid, sid) == executable.resolve(), "app was not resolved")
            check(controller.foreground_application(process.pid, "S-1-5-21-1-2-3-4") is None, "another account leaked")
            stopped = []
            with patch.object(controller.psutil, "pids", return_value=[process.pid]):
                controller.enforce_applications(
                    ApplicationPolicy.model_validate({"rules": rules[label]}), child_sid=sid,
                    handle_block=lambda identity, pid, terminate: (stopped.append(identity["app_id"]), terminate(pid)),
                )
            check(bool(stopped) is expected, f"{label} rule gave the wrong result for {executable.name}")
            if expected:
                process.wait(5)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(5)
    print("Any child application is matched by name or SHA-256; renaming escapes only a name rule: PASS")
    print("Windows shell, agent files and other accounts are left alone: PASS")


class Enrollment:
    def __init__(self, root: Path) -> None:
        self.path = root / "enrollment"
        self.trust_file = root / "trust.json"
        key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
        self.trust_file.write_text(
            '{"key_id": "gap", "public_key_b64": "' + base64.b64encode(key).decode() + '"}', encoding="ascii",
        )

    def read(self) -> dict[str, str]:
        return {
            "base_url": "https://localhost", "certificate_pin": "0" * 64, "child_id": CHILD,
            "device_id": DEVICE, "access_token": "synthetic",
        }

    def api(self, _origin: str, _pin: str) -> None:
        return None


class Agent:
    """One runtime with a hand-moved clock and a chosen foreground application."""

    def __init__(self, root: Path, payload: dict) -> None:
        root.mkdir()
        self.store = LocalStateStore(root / "agent.sqlite3")
        self.runtime = AgentRuntime(self.store, Enrollment(root), tray_present=lambda: True, log=lambda _: None)
        self.runtime.child_account_sid = "S-1-5-21-1-2-3-4"
        self.monotonic = 1000.0
        self.revision = 0
        self.save(payload)

    def save(self, payload: dict) -> None:
        self.revision += 1
        now = datetime.now(timezone.utc)
        self.store.save_remote_policy(
            self.revision, policy_id=f"gap-policy-{self.revision}", child_id=CHILD, payload=payload,
            verified_at=now, expires_at=now + timedelta(hours=1),
        )

    def run(self, seconds: int, executable: Path) -> None:
        for _ in range(seconds):
            self.monotonic += 1
            with patch("app.agent_runtime.time.monotonic", return_value=self.monotonic), \
                    patch("app.agent_runtime.foreground_application", return_value=executable):
                self.runtime.observe_activity(0, False, 42)

    def blocked(self) -> dict[str, str]:
        """Applications the next scan would stop, with the explanation shown to the child."""
        found: dict[str, str] = {}

        def scan(policy, *, child_sid, handle_block):
            for rule in policy.rules:
                if rule.action == "block":
                    for pid in (7, 8):  # Two processes of one application.
                        handle_block({
                            "app_id": rule.app_id, "process_name": rule.process_name, "recognized": True, "action": "block",
                        }, pid, lambda _pid: None)

        while not self.runtime.app_notices.empty():
            self.runtime.app_notices.get_nowait()
        self.runtime.app_notices = queue.Queue()
        with patch("app.agent_runtime.enforce_applications", side_effect=scan), \
                patch("app.agent_runtime.time.monotonic", return_value=self.monotonic):
            self.runtime._scan_apps("S-1-5-21-1-2-3-4")
        while not self.runtime.app_notices.empty():
            notice = self.runtime.app_notices.get_nowait()
            check(notice["title"] not in found, "one application was explained twice in a scan")
            found[notice["title"]] = notice["message"]
        return found

    def domain(self, name: str) -> dict:
        policy, safety, _ = self.runtime._dns_policies()
        return decide_domain(name, policy, safety_policy=safety)

    def events(self, kind: str) -> list[dict]:
        return [row["payload"] for row in self.store.pending_events(100) if row["payload"]["type"] == kind]


def verify_categories(root: Path) -> None:
    quota = {"weekday_minutes": 60, "weekend_minutes": 60}
    agent = Agent(root / "category", {"category_filter": {}})
    check(agent.domain("www.khanacademy.org")["action"] == "forward", "education was blocked")
    check(agent.domain("unlisted.example")["action"] == "forward", "an unclassified site was blocked")
    check(agent.domain("www.youtube.com")["action"] == "block", "LIMIT without a limit must wait for the parent")
    check(agent.domain("open.spotify.com")["action"] == "block", "a catalogue service address was ignored")
    check("minecraftlauncher.exe" in agent.blocked(), "a catalogue game ran without a limit or approval")

    agent.save({"category_filter": {}, "daily_quota": quota})
    check(agent.domain("www.youtube.com")["action"] == "forward", "LIMIT blocked while time remains")
    check(agent.domain("age-blocked-01.example")["action"] == "block", "age-inappropriate site was open")
    check(not agent.blocked(), "a LIMIT application was blocked while time remains")
    now = datetime.now(timezone.utc)
    agent.store.apply_parent_lock(child_id=CHILD, locked=True, issued_at=now, command_id="lock")
    check(agent.domain("www.youtube.com")["action"] == "block", "LIMIT stayed open during a lock")
    blocked = agent.blocked()
    check({"steam.exe", "spotify.exe"} <= blocked.keys(), "LIMIT applications stayed open during a lock")
    check("duolingo.exe" not in blocked and "winword.exe" not in blocked, "a learning application was blocked")
    check(RULE_SET_BY in blocked["steam.exe"], "the child is not told which policy blocked the application")
    agent.runtime._dns_policies()
    agent.runtime._note_dns_block("youtube.com", "static", "static")
    notice = agent.runtime.dns_notices.get_nowait()
    check("Giải trí" in notice["reason"] and notice["rule_set_by"] == RULE_SET_BY, "the web notice hides the category")
    agent.store.apply_parent_lock(child_id=CHILD, locked=False, issued_at=now + timedelta(seconds=1), command_id="unlock")

    agent.save({
        "category_filter": {"games": "BLOCK"}, "daily_quota": quota,
        "domain_filter_policy": {"allowed_domains": ["age-blocked-01.example"], "blocked_domains": ["khanacademy.org"]},
        "application_policy": {"rules": [{"app_id": "approved", "process_name": "steam.exe", "action": "allow"}]},
        "safety_exception_policy": {"school_portal_domains": ["khanacademy.org"]},
    })
    check(agent.domain("age-blocked-01.example")["action"] == "allow", "the parent's allow rule did not win")
    check(agent.domain("www.khanacademy.org")["reason"] == "safety_exception", "www of a school site was not exempt")
    blocked = agent.blocked()
    check("steam.exe" not in blocked and "minecraftlauncher.exe" in blocked, "parent application rule did not win")
    agent.save({"daily_quota": quota})
    check(agent.domain("age-blocked-01.example")["action"] == "forward" and not agent.blocked(), "categories applied while off")
    print("Default 6–11 categories: allow, limit, block; parent rules and school sites win; off means off: PASS")


def verify_budget_and_events(root: Path) -> None:
    rules = [
        {"app_id": "game", "process_name": "game.exe", "action": "allow", "group_id": "games"},
        {"app_id": "study", "process_name": "study.exe", "action": "allow", "group_id": "study"},
    ]
    executable = root / "game.exe"
    executable.write_bytes(b"synthetic")
    study = root / "study.exe"
    study.write_bytes(b"synthetic study")
    payload = {
        "application_policy": {"rules": rules, "games_limit_minutes": 2},
        "daily_quota": {"weekday_minutes": 60, "weekend_minutes": 60},
    }
    agent = Agent(root / "budget", payload)
    agent.run(101, study)
    agent.run(119, executable)
    check(not agent.blocked(), "the group closed before its limit")
    agent.run(5, executable)
    check(not agent.blocked(), "the child had no time to save")
    agent.run(61, study)
    blocked = agent.blocked()
    check(set(blocked) == {"game.exe"} and "nhóm Trò chơi" in blocked["game.exe"], f"wrong budget block: {blocked}")
    check(len(agent.events("blocked_app")) == 1, "two processes of one application were counted twice")
    starts = [(row["type"], row["subject"]) for row in agent.events("app_start")]
    check(starts == [("app_start", "study.exe"), ("app_start", "game.exe"), ("app_start", "study.exe")], "app use was not recorded")

    agent.runtime.device_status = "paired"
    command = {"command_id": "grant", "command_type": "add_time_15m", "payload": {}}
    for _ in range(2):
        check(agent.runtime._apply_command(command)[0] == "applied", "extra time was refused")
    check(not agent.blocked(), "extra time did not reopen the group")
    granted = agent.events("override_granted")
    check([(row["subject"], row["duration_sec"]) for row in granted] == [("extra_time", 900)], "grant was not recorded once")
    print("Group budget closes only its group after 60 seconds to save; extra time reopens it: PASS")

    timed = Agent(root / "events", {"daily_quota": {"weekday_minutes": 2, "weekend_minutes": 2}})
    timed.run(200, study)
    warnings = [row["duration_sec"] for row in timed.events("quota_warning")]
    check(warnings == [120, 60], f"unexpected warnings: {warnings}")
    check([row["subject"] for row in timed.events("locked")] == ["daily_quota"], "the quota lock was not recorded once")
    now = datetime.now(timezone.utc)
    timed.store.apply_parent_lock(child_id=CHILD, locked=True, issued_at=now, command_id="lock")
    timed.run(2, study)
    check([row["subject"] for row in timed.events("locked")] == ["daily_quota", "parent_lock"], "parent lock not recorded")
    print("quota_warning, locked and override_granted are recorded once per change: PASS")


def make_request(path: str, token: str, method: str = "GET") -> Request:
    from app.main import app

    return Request({
        "type": "http", "http_version": "1.1", "method": method, "scheme": "https", "path": path,
        "raw_path": path.encode(), "query_string": b"", "root_path": "", "app": app, "router": app.router,
        "headers": [(b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode()), (b"origin", b"https://127.0.0.1:8443")],
        "client": ("127.0.0.1", 48123), "server": ("127.0.0.1", 8443),
    })


def verify_server(root: Path) -> None:
    key = lambda: base64.b64encode(os.urandom(32)).decode()  # noqa: E731
    env = {
        "OPENGUARD_DATA_KEY_ID": "gap", "OPENGUARD_DATA_KEY_B64": key(),
        "OPENGUARD_POLICY_SIGNING_KEY_ID": "gap", "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": key(),
    }
    engine, sessions = create_store(root / "server.sqlite3")
    try:
        with patch.dict(os.environ, env), sessions() as db:
            cipher = DataCipher.from_environment()
            db.add(Parent(
                id="gap-parent", email_lookup_hash=os.urandom(32), email_ciphertext=b"fixture",
                email_nonce=b"x" * 12, email_key_id="gap", password_hash="fixture",
            ))
            db.flush()
            token, _ = issue_session(db, "gap-parent")
            db.commit()
            session: AuthSession = get_active_session(db, token)
            created = parent_policies.create_parent_child(
                ParentChildCreateRequest(display_name="Bé thử"), make_request("/parent/children", token, "POST"), session, db,
            )
            child_id = created.child_id
            first = decode_policy_payload(db.scalar(select(Policy).where(Policy.child_id == child_id)), data_cipher=cipher)
            check(first["category_filter"]["age_inappropriate"] == "BLOCK", "a new profile has no default categories")
            check("tongdai111.vn" in first["safety_exception_policy"]["rescue_service_domains"], "111 site is not exempt")
            check(effective_domain_policy(first, None)[1], "the default policy blocks nothing")
            print("A new child profile starts with the signed 6–11 policy: PASS")

            for wrong in ("*.truong.edu.vn", "https://truong.edu.vn"):
                try:
                    ProtectionWriteRequest(category_filter=None, school_portal_domains=[wrong], rescue_service_domains=[])
                except ValueError:
                    continue
                raise RuntimeError(f"accepted an invalid safety site: {wrong}")
            parent_policies.put_child_protection(
                child_id,
                ProtectionWriteRequest(
                    category_filter={"social": "BLOCK"}, school_portal_domains=["truong.edu.vn"],
                    rescue_service_domains=["tongdai111.vn"],
                ),
                make_request("/protection", token, "PUT"), session, db,
            )
            page = parent_policies.get_child_domains_page(child_id, make_request("/domains", token), db).body.decode()
            check("truong.edu.vn" in page and 'id="category-enabled"' in page, "the saved protection is not shown")
            preview = parent_policies.preview_child_domain(child_id, make_request("/p", token), "m.facebook.com", db)
            check((preview.action, preview.reason) == ("block", "category_rule"), "preview ignores categories")

            task = reward_tasks.assign_parent_reward_task(
                child_id, reward_tasks.NewRewardTask(title="Đọc sách", reward_minutes=15),
                make_request("/r", token, "POST"), session, db,
            )
            submit_reward_task(db, task_id=task["id"], child_id=child_id)
            db.commit()
            for _ in range(2):
                reward_tasks.decide_parent_reward_task(
                    child_id, task["id"], "approved", make_request("/r", token, "POST"), session=session, db=db,
                )
            actions = [item.action for item in db.scalars(select(AuditRecord).where(AuditRecord.object_id == child_id))]
            check(actions.count("reward.assign") == actions.count("reward.decision") == 1, "reward audit is wrong")

            device = Device(id=DEVICE, child_id=child_id, fingerprint_minimal={}, device_secret_hash=os.urandom(32))
            db.add(device)
            db.commit()
            now = datetime.now(timezone.utc)
            for kind, subject, seconds in (
                ("app_stop", "winword.exe", 600), ("locked", "daily_quota", None), ("quota_warning", "daily_quota", 300),
                ("override_granted", "extra_time", 900), ("unlock_request", "extra_time", 900),
            ):
                event = persist_usage_event(db, {
                    "ts": now.isoformat(), "device_id": DEVICE, "child_id": child_id, "type": kind,
                    "subject": subject, "duration_sec": seconds, "policy_id": None,
                }, encode_subject=cipher.encode_usage_subject)
            db.commit()
            request_path = make_request("/q", token, "POST")
            parent_policies.decide_child_request(child_id, "extra-time", event.id, "approved", request_path, auth_session=session, db=db)
            audit = parent_audit.get_child_audit_page(child_id, make_request("/a", token), db).body.decode()
            check("Quyết định yêu cầu thêm giờ" in audit, "an answered request is missing from the parent's history")
            check("Giao nhiệm vụ thưởng giờ" in audit, "a reward is missing from the parent's history")
            blocks = parent_usage_reports.get_child_block_request_report(child_id, make_request("/b", token), db).body.decode()
            check("Bắt đầu khoá" in blocks and "Được cộng thêm giờ" in blocks, "time events are not shown to the parent")
            print("Categories, school sites, rewards and answered requests are saved and audited: PASS")

            bearer = HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic")
            with patch("app.routes.child_view._device", return_value=device):
                report = child_view.get_device_child_report(make_request("/device/child-report", ""), bearer, db)
            text = child_report_text(report)
            for expected in ("winword.exe", "10 phút", "Các nhóm trang web", "truong.edu.vn",
                             "Nhiệm vụ: Đọc sách: bố mẹ đồng ý", "Xin thêm 15 phút: bố mẹ đồng ý"):
                check(expected in text, f"the child's report lacks: {expected}")
            check("127.0.0.1" not in text and "gap-parent" not in text, "the child's report exposes parent details")
            try:
                child_view.get_device_child_report(make_request("/device/child-report", ""), None, db)
            except HTTPException as exc:
                check(exc.status_code == 401, "wrong status without a device token")
            else:
                raise RuntimeError("the child's report needs no device token")
            print("The child's tray report shows use, blocks, requests and every rule change: PASS")

            request_child_data_deletion(db, parent_id="gap-parent", child_id=child_id)
            db.commit()
            check(not db.scalars(select(AuditRecord)).all(), "audit rows of a deleted child remain")
            check(db.get(Child, child_id) is not None, "offline devices need the tombstone")
            print("Deleting the child also deletes answers to requests from the history: PASS")
    finally:
        engine.dispose()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-gaps-", ignore_cleanup_errors=True) as directory:
        root = Path(directory)
        verify_process_scope(root)
        verify_categories(root)
        verify_budget_and_events(root)
        verify_server(root)
    print("Assignment gap verification: PASS")


if __name__ == "__main__":
    main()
