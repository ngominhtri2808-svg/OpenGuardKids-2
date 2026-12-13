"""Verify the parent code for leaving the tray end to end with synthetic data.

Server: CSRF-protected routes scoped to the parent's own child; only a salted hash is
stored and neither code nor hash reaches the audit record. Agent: the hash is cached
for offline use, the service checks the code and pauses after repeated wrong codes.
Tray: it leaves only when the service allows it or the service is not running.
"""

from __future__ import annotations

import base64
import io
import json
import os
import queue
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app import exit_code  # noqa: E402
from app.agent_runtime import AgentRuntime  # noqa: E402
from app.database import create_store  # noqa: E402
from app.local_channel import LocalControlChannel  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.main import app as server_app  # noqa: E402
from app.models import AuditRecord, Child, ChildExitCode, Device, Parent  # noqa: E402
from app.routes import exit_codes  # noqa: E402
from app.security.data_cipher import DataCipher, EncryptedValue  # noqa: E402
from app.services.child_data_deletion import request_child_data_deletion  # noqa: E402
from app.tray_agent import TrayApplication, exit_refusal_text  # noqa: E402

CODE = "482913"


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def parent_request(method: str, origin: str = "http://127.0.0.1:8000") -> Request:
    return Request({
        "type": "http", "method": method, "scheme": "http", "path": "/parent/children/c/exit-code",
        "query_string": b"", "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000), "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8000"), (b"origin", origin.encode())],
    })


def rejected(call, status: int) -> None:
    try:
        call()
    except HTTPException as exc:
        check(exc.status_code == status, f"expected {status}, got {exc.status_code} {exc.detail}")
    else:
        raise AssertionError(f"request was accepted instead of {status}")


def verify_server(sessions, cipher: DataCipher) -> str:
    for route in exit_codes.router.routes:
        calls = {dependency.call for dependency in route.dependant.dependencies}
        if route.path.startswith("/parent/"):
            check(exit_codes._require_parent_csrf in calls, "parent route is not CSRF-protected")
    paths = server_app.openapi()["paths"]
    check(set(paths["/parent/children/{child_id}/exit-code"]) == {"put", "delete"}
          and set(paths["/device/exit-code"]) == {"get"}, "exit-code routes are not registered")

    with sessions() as db:
        for identity, byte in (("p1", b"p"), ("p2", b"q")):
            db.add(Parent(id=identity, email_lookup_hash=byte * 32, email_ciphertext=b"x", email_nonce=b"n" * 12,
                          email_key_id=cipher.key_id, password_hash="synthetic"))
        name = cipher.encrypt_text("Bé thử", purpose="children.display_name")
        db.add(Child(id="c1", parent_id="p1", display_name_ciphertext=name.ciphertext,
                     display_name_nonce=name.nonce, display_name_key_id=name.key_id))
        db.flush()
        db.add(Device(id="d1", child_id="c1", fingerprint_minimal={"platform": "synthetic"}, device_secret_hash=b"1" * 32))
        db.commit()
        parent, other = SimpleNamespace(parent_id="p1"), SimpleNamespace(parent_id="p2")
        put = lambda code, who=parent, **kw: exit_codes.set_exit_code("c1", {"code": code}, parent_request("PUT", **kw), who, db)
        for bad in ("123", "123456789", "12a4", "", "１２３４", 1234, None):
            rejected(lambda: put(bad), 422)
        rejected(lambda: put(CODE, other), 404)
        rejected(lambda: put(CODE, origin="https://evil.example"), 403)
        rejected(lambda: exit_codes.get_device_exit_code(None, db), 401)
        check(db.query(ChildExitCode).count() == 0, "a rejected request stored a code")
        check(put(CODE) == {"set": True}, "valid code was not stored")
        first = db.get(ChildExitCode, "c1").code_hash
        check(CODE not in first and exit_code.verify_exit_code(CODE, first), "stored value is not a usable hash")
        check(put(CODE) == {"set": True} and db.get(ChildExitCode, "c1").code_hash != first, "salt is reused")
        stored = db.get(ChildExitCode, "c1").code_hash
        audits = db.query(AuditRecord).filter(AuditRecord.action == "child.exit_code").all()
        check(len(audits) == 2, "changes were not audited")
        for record in audits:
            text = cipher.decrypt_text(EncryptedValue(record.after_ciphertext, record.after_nonce, record.value_key_id),
                                       purpose="audit_records.after")
            check(CODE not in text and "scrypt" not in text, "audit record reveals the code or its hash")
        original = exit_codes._device
        exit_codes._device = lambda _credentials, session: session.get(Device, "d1")
        try:
            check(exit_codes.get_device_exit_code(None, db) == {"child_id": "c1", "code_hash": stored}, "device got another hash")
            check(exit_codes.remove_exit_code("c1", parent_request("DELETE"), parent, db) == {"set": False}, "remove failed")
            check(exit_codes.get_device_exit_code(None, db)["code_hash"] is None, "removed code is still delivered")
        finally:
            exit_codes._device = original
        put(CODE)
        request_child_data_deletion(db, parent_id="p1", child_id="c1")
        db.commit()
        check(db.query(ChildExitCode).count() == 0, "child deletion kept the exit code")
    print("Server: scope, CSRF, format, salted hash, audit and deletion: PASS")
    return stored


def verify_agent(root: Path, code_hash: str) -> None:
    store = LocalStateStore(root / "agent.sqlite3")
    agent = AgentRuntime.__new__(AgentRuntime)
    agent.store, agent.state, logs = store, {"child_id": "c1", "access_token": "t"}, []
    agent.log, agent.exit_guard = logs.append, exit_code.ExitGuard()
    agent.device_status, agent.tray_present, agent.stop_event = "credentials_rejected", (lambda: True), threading.Event()
    reply: dict[str, object] = {"child_id": "c1", "code_hash": code_hash}

    def open_api(request):
        if isinstance(reply.get("error"), int):
            raise urllib.error.HTTPError(request.full_url, reply["error"], "x", {}, io.BytesIO(b"{}"))
        return io.BytesIO(json.dumps(reply).encode())

    agent.api = SimpleNamespace(base_url="https://agent.example", open=open_api)
    ask = lambda code: agent.tray_request({"action": "exit", "code": code})
    check(ask("") == {"allowed": True}, "without a code the tray must exit freely")
    agent._sync_exit_code("t")
    agent._sync_exit_code("t")
    check(logs == ["Parent exit code updated."], f"unexpected log {logs}")
    check(LocalStateStore(root / "agent.sqlite3").exit_code_hash("c1") == code_hash, "hash does not survive a restart")
    for bad in ({"child_id": "c2", "code_hash": code_hash}, {"child_id": "c1"}, {"child_id": "c1", "code_hash": "plain"}):
        reply.clear(); reply.update(bad)
        try:
            agent._sync_exit_code("t")
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad}")
    reply.clear(); reply.update(error=404)
    agent._sync_exit_code("t")
    check(store.exit_code_hash("c1") == code_hash, "an older server cleared the code")
    print("Agent: sync, durable cache, malformed or foreign replies and older server: PASS")

    check(ask("")["reason"] == "code_required", "exit was not refused")
    check(ask("")["reason"] == "code_required", "asking consumed an attempt")
    check(ask(CODE) == {"allowed": True}, "the correct code was refused")
    for left in (4, 3, 2, 1):
        check(ask("000000") == {"allowed": False, "reason": "wrong_code", "attempts_left": left}, "wrong attempt count")
    check(ask("000000")["reason"] == "too_many_attempts", "no pause after five wrong codes")
    check(ask(CODE)["allowed"] is False, "the correct code works during the pause")
    agent.exit_guard._blocked_until = time.monotonic() - 1
    check(ask(CODE) == {"allowed": True}, "the code does not work after the pause")
    check(not any("000000" in line or CODE in line for line in logs), "a code was logged")
    print("Service: offline check, attempt limit, pause and clean log: PASS")

    # Real loopback IPC, as the tray uses it.
    import app.tray_agent as tray_module
    channel = LocalControlChannel(auth_token="exit-test-token-" + "x" * 32, store=store, port=0, managed=True)
    channel.request_handler = agent.tray_request
    channel.start()
    original = tray_module.DEFAULT_PORT
    tray_module.DEFAULT_PORT = channel._httpd.server_address[1]
    try:
        tray = make_tray(channel.auth_token)
        tray._start_exit()
        finish(tray)
        check(tray.closed == 0 and tray.opened == 1, "tray left or did not ask for a code")
        tray._check_exit("111111"); finish(tray)
        check(tray.closed == 0 and "Còn 4" in tray.message, f"wrong code message: {tray.message}")
        tray._check_exit(CODE); finish(tray)
        check(tray.closed == 1, "tray did not exit with the correct code")
        channel.request_handler = None
        unpaired = make_tray(channel.auth_token)
        unpaired._start_exit(); finish(unpaired)
        check(unpaired.closed == 1, "unpaired tray could not exit")
    finally:
        channel.stop()
    stopped = make_tray(channel.auth_token)
    stopped._start_exit(); finish(stopped)
    check(stopped.closed == 1, "tray could not exit while the service is stopped")
    tray_module.DEFAULT_PORT = original
    hung = make_tray("x")
    hung._request = lambda *_a: (_ for _ in ()).throw(TimeoutError())
    hung._start_exit(); finish(hung)
    check(hung.closed == 0 and "Chưa kiểm tra" in hung.message, "a busy service let the tray exit")
    print("Tray: asks, refuses, accepts, and leaves freely when unpaired or stopped: PASS")

    store.save_remote_policy(1, policy_id="p", child_id="c1", payload={})
    check(store.erase_child_data("c1")["parent_exit_code"] == 1 and store.exit_code_hash("c1") is None, "local hash survived deletion")
    check(exit_refusal_text({"reason": "too_many_attempts", "retry_after": 300}).endswith("5 phút."), "pause text is wrong")
    print("Local data deletion removes the hash: PASS")


def make_tray(token: str):
    tray = TrayApplication.__new__(TrayApplication)
    tray.token, tray._managed_requests, tray._closed = token, True, False
    tray._exit_dialog, tray._exit_check_active, tray._exit_result_queue = None, False, queue.Queue()
    tray.closed, tray.opened, tray.message = 0, 0, ""
    tray._exit_message_var = SimpleNamespace(set=lambda text: setattr(tray, "message", text))

    def opened() -> None:
        tray.opened += 1
        tray._exit_dialog = object()

    tray._open_exit_dialog = opened
    tray.close = lambda: setattr(tray, "closed", tray.closed + 1)
    return tray


def finish(tray) -> None:
    tray._handle_exit_result(tray._exit_result_queue.get(timeout=10))


def main() -> None:
    cipher = DataCipher(b"e" * 32, "exit-code-test")
    values = {"OPENGUARD_DATA_KEY_B64": base64.b64encode(b"e" * 32).decode(), "OPENGUARD_DATA_KEY_ID": cipher.key_id}
    previous = {name: os.environ.get(name) for name in values}
    os.environ.update(values)
    try:
        with tempfile.TemporaryDirectory(prefix="ogk-exit-code-") as temp:
            engine, sessions = create_store(Path(temp) / "server.sqlite3")
            try:
                code_hash = verify_server(sessions, cipher)
            finally:
                engine.dispose()
            verify_agent(Path(temp), code_hash)
    finally:
        for name, value in previous.items():
            os.environ.pop(name, None) if value is None else os.environ.__setitem__(name, value)
    print("Parent exit code verification: PASS (temporary databases removed; no real child data)")


if __name__ == "__main__":
    main()
