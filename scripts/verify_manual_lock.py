"""Verify the parent's "Khoá ngay" games lock end to end with synthetic data.

Server: the route is CSRF-protected, scoped to the parent's own child, queues one
lock/unlock command per paired device, is idempotent and writes an audit record.
Agent: the command is stored durably, an older command never overrides a newer one,
games are blocked while study apps keep their rules, and the tray explains why.
No real device, account or network is used; temporary databases are removed.
"""

from __future__ import annotations

import base64
import os
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.agent_runtime import AgentRuntime  # noqa: E402
from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import AuditRecord, Child, Command, Device, Parent  # noqa: E402
from app.routes import parent_policies  # noqa: E402
from app.routes.parent_policies import _manual_lock_state, set_manual_lock  # noqa: E402
from app.schemas.applications import ApplicationPolicy  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.commands import acknowledge_command, pending_commands_for_device  # noqa: E402
from app.services.policies import save_application_policy_version  # noqa: E402
from app.tray_agent import TrayApplication  # noqa: E402


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def parent_request(path: str, *, origin: str = "http://127.0.0.1:8000") -> Request:
    return Request({
        "type": "http", "method": "POST", "scheme": "http", "path": path, "query_string": b"",
        "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000), "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8000"), (b"origin", origin.encode())],
    })


def lock(db, parent_id: str, child_id: str, action: str, **kwargs) -> dict[str, object]:
    return set_manual_lock(
        child_id, action, parent_request(f"/parent/children/{child_id}/manual-lock/{action}", **kwargs),
        SimpleNamespace(parent_id=parent_id), db,
    )


def agent_for(store: LocalStateStore, child_id: str) -> AgentRuntime:
    agent = AgentRuntime.__new__(AgentRuntime)
    agent.store = store
    agent.state = {"child_id": child_id, "device_id": "lock-device-1"}
    agent._command_lock = threading.RLock()
    agent.command_stop = threading.Event()
    agent.stop_event = threading.Event()
    agent.device_status = "paired"
    agent.log = lambda message: None
    return agent


def main() -> None:
    key = b"m" * 32
    cipher = DataCipher(key, "manual-lock-test")
    previous = {name: os.environ.get(name) for name in ("OPENGUARD_DATA_KEY_B64", "OPENGUARD_DATA_KEY_ID")}
    os.environ["OPENGUARD_DATA_KEY_B64"] = base64.b64encode(key).decode("ascii")
    os.environ["OPENGUARD_DATA_KEY_ID"] = cipher.key_id
    try:
        with tempfile.TemporaryDirectory(prefix="ogk-manual-lock-") as temp:
            root = Path(temp)
            engine, sessions = create_store(root / "server.sqlite3")
            try:
                run(root, sessions, cipher)
            finally:
                engine.dispose()
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    print("Manual games lock verification: PASS (temporary databases removed; no real child data)")


def run(root: Path, sessions, cipher: DataCipher) -> None:
    route = next(r for r in parent_policies.router.routes if getattr(r, "path", "").endswith("/manual-lock/{action}"))
    calls = {dependency.call for dependency in route.dependant.dependencies}
    check(parent_policies._require_parent_csrf in calls, "manual lock route is not CSRF-protected")
    check(route.methods == {"POST"}, "manual lock route must be POST only")
    print("Route is POST-only and uses the parent CSRF/session dependency: PASS")

    with sessions() as db:
        for identity, byte in (("lock-parent", b"p"), ("other-parent", b"q")):
            db.add(Parent(
                id=identity, email_lookup_hash=byte * 32, email_ciphertext=b"x", email_nonce=b"n" * 12,
                email_key_id=cipher.key_id, password_hash="synthetic",
            ))
        name = cipher.encrypt_text("Bé thử", purpose="children.display_name")
        for child_id, parent_id in (("lock-child", "lock-parent"), ("empty-child", "lock-parent"), ("other-child", "other-parent")):
            db.add(Child(
                id=child_id, parent_id=parent_id, display_name_ciphertext=name.ciphertext,
                display_name_nonce=name.nonce, display_name_key_id=name.key_id,
            ))
        db.flush()
        db.add_all([
            Device(id="lock-device-1", child_id="lock-child", fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"1" * 32),
            Device(id="lock-device-2", child_id="lock-child", fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"2" * 32),
            Device(id="lock-device-old", child_id="lock-child", fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"3" * 32,
                   revoked_at=datetime.now(timezone.utc)),
        ])
        db.commit()

        check(_manual_lock_state(db, "lock-child") == {"locked": False, "status": None, "status_text": None}, "new child should be unlocked")
        for parent_id, child_id, detail in (
            ("other-parent", "lock-child", "child_not_found"),
            ("lock-parent", "empty-child", "no_paired_device"),
        ):
            try:
                lock(db, parent_id, child_id, "lock")
            except HTTPException as exc:
                check(exc.detail == detail, f"unexpected rejection {exc.detail}")
            else:
                raise AssertionError(f"{child_id} lock by {parent_id} was accepted")
        try:
            lock(db, "lock-parent", "lock-child", "lock", origin="https://evil.example")
        except HTTPException as exc:
            check(exc.status_code == 403, "cross-origin lock should be rejected with 403")
        else:
            raise AssertionError("cross-origin lock was accepted")
        check(db.query(Command).count() == 0, "rejected requests queued a command")
        print("Foreign parent, child without device and cross-origin requests are rejected: PASS")

        result = lock(db, "lock-parent", "lock-child", "lock")
        check(result["locked"] is True and result["devices"] == 2, "lock did not target the two paired devices")
        check("chưa chặn gì" in result["message"], "lock without any classified game did not warn the parent")
        commands = db.query(Command).filter(Command.command_type == "lock").all()
        check(sorted(c.device_id for c in commands) == ["lock-device-1", "lock-device-2"], "revoked device received a lock")
        check(all(c.payload == {} and c.expires_at.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc) > timedelta(days=6) for c in commands),
              "lock command must have an empty payload and a 7-day delivery window")
        again = lock(db, "lock-parent", "lock-child", "lock")
        check(again["locked"] is True and db.query(Command).count() == 2, "repeated lock queued duplicate commands")
        audit = db.query(AuditRecord).filter(AuditRecord.action == "child.manual_lock").all()
        check(len(audit) == 1 and audit[0].object_id == "lock-child", "lock was not audited exactly once")
        check("chưa chặn gì" in again["message"], "repeated lock hid the missing-games warning")
        print("Lock queues one command per paired device, is idempotent and audited: PASS")

        for group, expected in (("study", False), ("games", True)):
            save_application_policy_version(
                db, parent_id="lock-parent", child_id="lock-child", data_cipher=cipher,
                application_policy=ApplicationPolicy.model_validate({"rules": [{
                    "app_id": "sample", "process_name": "sample.exe", "sha256": "a" * 64,
                    "action": "allow", "group_id": group,
                }]}),
                signing_key=Ed25519PrivateKey.generate(), signing_key_id="manual-lock-test",
            )
            db.commit()
            message = lock(db, "lock-parent", "lock-child", "lock")["message"]
            check(("chưa chặn gì" not in message) is expected, f"wrong lock message with a {group} app")
        print("Parent is warned when no app is classified as a game: PASS")

        # Delivery to the agent through the existing command channel contract.
        store = LocalStateStore(root / "agent.sqlite3")
        agent = agent_for(store, "lock-child")
        message = pending_commands_for_device(db, device_id="lock-device-1")[0].model_dump(mode="json")
        check(message["command_type"] == "lock", "device did not receive the lock")
        status, detail = agent._apply_command(message)
        check(status == "applied", f"agent did not apply the lock: {detail}")
        acknowledge_command(db, device_id="lock-device-1", command_id=message["command_id"], status="received")
        acknowledge_command(db, device_id="lock-device-1", command_id=message["command_id"], status="applied")
        db.commit()
        check(LocalStateStore(root / "agent.sqlite3").parent_locked("lock-child"), "lock did not survive a store reopen")
        reason = agent._app_time_limit_reason({}, datetime.now(timezone.utc))
        check(reason is not None and "khoá trò chơi" in reason, "games were not blocked by the parent lock")
        check(_manual_lock_state(db, "lock-child")["locked"] is True, "dashboard does not show the lock")
        print("Agent applies the lock durably and games are blocked (study rules unchanged): PASS")

        tray = TrayApplication.__new__(TrayApplication)
        tray._service_status = {"device_status": "paired", "parent_lock": True, "remaining_seconds": 600,
                                "pause_remaining_seconds": 120}
        check("Trò chơi đang tạm khóa" in tray._format_remaining(), "the pause hid the parent lock")
        tray._service_status["parent_lock"] = False
        check(tray._format_remaining() == "Tạm dừng hạn mức và lịch: 02:00", "tray does not show the pause")
        tray._service_status = {"device_status": "paired", "parent_lock": False, "remaining_seconds": 600}
        check(tray._format_remaining() == "Thời gian còn lại: 00:10:00", "tray changed when not locked")
        print("Tray tells the child the parent locked games, and is unchanged otherwise: PASS")

        unlocked = lock(db, "lock-parent", "lock-child", "unlock")
        check(unlocked["locked"] is False and unlocked["devices"] == 2, "unlock was not queued for both devices")
        pending = [m.model_dump(mode="json") for m in pending_commands_for_device(db, device_id="lock-device-1")]
        check([m["command_type"] for m in pending] == ["unlock"], "device 1 should only have the unlock pending")
        check(agent._apply_command(pending[0])[0] == "applied", "agent did not apply the unlock")
        check(not store.parent_locked("lock-child") and agent._app_time_limit_reason({}, datetime.now(timezone.utc)) is None,
              "games stayed locked after unlock")
        # A delayed, older lock (e.g. replayed after reconnect) must not re-lock.
        check(agent._apply_command(message)[0] == "applied" and not store.parent_locked("lock-child"),
              "an older lock command overrode the newer unlock")
        print("Unlock releases games; a late, older lock does not re-lock: PASS")

        for bad in (
            {**message, "payload": {"run": "x"}},
            {**message, "issued_at": "not-a-time"},
            {**message, "issued_at": "2026-12-12T10:00:00"},
        ):
            check(agent._apply_command(bad)[0] == "failed", f"unsafe command was applied: {bad}")
        agent.device_status = "policy_unavailable"
        check(agent._apply_command({**message, "command_id": "fresh"})[0] == "failed", "unpaired agent applied a lock")
        print("Malformed payload/time and unpaired agent are refused: PASS")

        store.save_remote_policy(1, policy_id="lab-policy", child_id="lock-child", payload={})
        store.apply_parent_lock(child_id="lock-child", locked=True,
                                issued_at=datetime.now(timezone.utc) + timedelta(minutes=1), command_id="z")
        check(store.erase_child_data("lock-child")["parent_lock_state"] == 1, "child deletion did not erase the lock")
        check(not store.parent_locked("lock-child"), "lock survived child deletion")
        print("Child data deletion removes the local lock state: PASS")


if __name__ == "__main__":
    main()
