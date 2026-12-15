"""Verify the child's block window and removing one computer from the dashboard.

Synthetic data only: a temporary database, the real Tk windows with the shell icon
stubbed, and a stub server for pairing. No service, DNS setting or real device is used.
"""

from __future__ import annotations

import base64
import os
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from fastapi import HTTPException
from sqlalchemy import select
from starlette.requests import Request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app import agent_runtime  # noqa: E402
from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditRecord, Child, Command, Device, Parent  # noqa: E402
from app.routes import parent_policies  # noqa: E402
from app.routes.child_view import _summarize_policy  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.device_tokens import (  # noqa: E402
    DeviceTokenError, issue_device_tokens, refresh_device_tokens, validate_access_token,
)
from app.security.sessions import SESSION_COOKIE_NAME, issue_session  # noqa: E402

KEY = b"k" * 32


def check(ok: object, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def verify_window() -> None:
    import win32gui

    from app import tray_agent

    win32gui.Shell_NotifyIcon = lambda *_args: None
    tray_agent.token_path = lambda: PROJECT_ROOT / "no-such-token"
    tray = tray_agent.TrayApplication(request_access_token="synthetic", request_api_url="https://lab.invalid",
                                      report_false_blocks=True)
    tray.root.withdraw()
    text = lambda: (tray._block_title_var.get(), tray._block_text_var.get())  # noqa: E731
    message = tray_agent.format_block_explanation("application", "game.exe", "Đã hết hạn mức hôm nay.", "Phụ huynh")
    tray._show_blocked_application_notice("game.exe", message)
    tray.root.update()
    window = tray._block_window
    check(window.winfo_viewable() and window.attributes("-topmost"), "the reason is not visible above other windows")
    check("game.exe" in text()[0] and "Đã hết hạn mức" in text()[1] and "Phụ huynh" in text()[1], f"text {text()}")
    check(not tray._block_report_button.winfo_ismapped(), "an app block offers a website report")
    tray._show_blocked_domain_notice("one.example", "Trang nằm trong danh sách chặn.", "Phụ huynh")
    check("game.exe" in text()[0], "a website replaced the reason an app was closed")
    tray._show_blocked_application_notice("other.exe", message)
    check(tray._block_window is window and "other.exe" in text()[0], "a second app did not reuse the window")
    tray._show_blocked_application_notice("Nhóm Trò chơi", "Con có 60 giây để lưu bài.", time_warning=True)
    check("sắp hết giờ" in text()[0] and "đã được đóng" not in text()[0], f"a warning says the app was closed: {text()}")
    tray._show_blocked_application_notice("game.exe", message)
    check("game.exe đã được đóng" == text()[0], f"text after closing {text()}")
    tray._block_close_button.invoke()
    check(not window.winfo_exists(), "the window cannot be closed")
    print("App block: reason and rule author stay on screen until closed, one window: PASS")

    tray._show_blocked_domain_notice("two.example", "Trang nằm trong danh sách chặn.", "Phụ huynh")
    tray.root.update()
    check("two.example" in text()[0] and tray._block_report_button.winfo_ismapped(), "website window is incomplete")
    opened = []
    tray.show_window = lambda: opened.append(True)
    tray._block_report_button.invoke()
    check(opened and tray._current_blocked_domain == "two.example", "the report button lost the address")
    tray._show_blocked_domain_notice("two.example", "Trang nằm trong danh sách chặn.", "Phụ huynh")
    check(not tray._block_window.winfo_exists(), "the same address opened the window again at once")
    tray._block_domain_shown["two.example"] = time.monotonic() - tray_agent.BLOCK_WINDOW_REPEAT_SECONDS
    tray._show_blocked_domain_notice("two.example", "Trang nằm trong danh sách chặn.", "Phụ huynh")
    check(tray._block_window.winfo_exists(), "the address never shows again")
    tray.close()
    print("Website block: window with report button, at most once per address in 30 minutes: PASS")


def post(path: str) -> Request:
    return Request({
        "type": "http", "method": "POST", "scheme": "http", "path": path, "query_string": b"",
        "server": ("127.0.0.1", 8000), "client": ("127.0.0.1", 50000), "root_path": "",
        "headers": [(b"host", b"127.0.0.1:8000"), (b"origin", b"http://127.0.0.1:8000")],
    })


def verify_server(sessions) -> None:
    cipher, now = DataCipher.from_environment(), datetime.now(timezone.utc)
    with sessions.begin() as db:
        for parent_id, byte in (("own", b"o"), ("other", b"x")):
            db.add(Parent(id=parent_id, email_lookup_hash=byte * 32, email_ciphertext=b"e", email_nonce=b"n" * 12,
                          email_key_id=cipher.key_id, password_hash="synthetic"))
        db.flush()
        name = cipher.encrypt_text("Bé An", purpose="children.display_name")
        db.add(Child(id="kid", parent_id="own", display_name_ciphertext=name.ciphertext,
                     display_name_nonce=name.nonce, display_name_key_id=name.key_id))
        db.flush()
        for device_id in ("dev-a", "dev-b"):
            db.add(Device(id=device_id, child_id="kid", fingerprint_minimal={}, device_secret_hash=b"s" * 32,
                          enrolled_at=now))
        db.flush()
        tokens = {device_id: issue_device_tokens(db, device_id, KEY) for device_id in ("dev-a", "dev-b")}
        db.add(Command(id="lock-a", child_id="kid", device_id="dev-a", command_type="lock", payload={},
                       status="pending", created_at=now, expires_at=now + timedelta(days=1)))
        cookie, _ = issue_session(db, "own")

    route = next(r for r in parent_policies.router.routes if getattr(r, "path", "") == "/parent/devices/{device_id}/remove")
    check(parent_policies._require_parent_csrf in {d.call for d in route.dependant.dependencies}, "no CSRF check")
    with sessions() as db:
        def rejected(device_id: str, parent_id: str) -> None:
            try:
                parent_policies.remove_device(device_id, post("/x"), SimpleNamespace(parent_id=parent_id), db)
            except HTTPException as exc:
                check(exc.status_code == 404, f"unexpected {exc.status_code}")
            else:
                raise AssertionError(f"{parent_id} removed {device_id}")

        rejected("dev-a", "other")
        check(validate_access_token(db, tokens["dev-a"].access_token, KEY) == "dev-a", "a stranger's try had an effect")
        check(parent_policies._manual_lock_state(db, "kid")["locked"], "the lock was not set up")
        parent_policies.remove_device("dev-a", post("/x"), SimpleNamespace(parent_id="own"), db)
        rejected("dev-a", "own")
        for use in (
            lambda: validate_access_token(db, tokens["dev-a"].access_token, KEY),
            lambda: refresh_device_tokens(db, tokens["dev-a"].refresh_token, KEY),
        ):
            try:
                use()
            except DeviceTokenError:
                continue
            raise AssertionError("a removed computer can still sign in")
        check(validate_access_token(db, tokens["dev-b"].access_token, KEY) == "dev-b", "the other computer was affected")
        check(db.get(Command, "lock-a").status == "expired", "a command still waits for the removed computer")
        check(not parent_policies._manual_lock_state(db, "kid")["locked"], "the removed computer still holds the lock")
        record = db.scalar(select(AuditRecord).where(AuditRecord.action == "device.remove"))
        check(record is not None and record.object_id == "dev-a", "the removal is not in the history")
        check("đã gỡ" in _summarize_policy("device.remove", '{"name": null, "paired": false}'), "child text")
    print("Removal: owner only, CSRF, tokens rejected at once, other computer unaffected, recorded: PASS")

    page = Request({
        "type": "http", "method": "GET", "path": "/parent/dashboard", "scheme": "https",
        "client": ("127.0.0.1", 10000), "server": ("127.0.0.1", 8443), "query_string": b"",
        "headers": [(b"cookie", f"{SESSION_COOKIE_NAME}={cookie}".encode())], "router": app.router, "app": app,
    })
    with sessions() as db:
        html = parent_policies.parent_dashboard(page, db).body.decode()
    check("/parent/devices/dev-b/remove" in html and "dev-a" not in html, "the dashboard list is wrong")
    check("1/1 máy đang kết nối" in html or "0/1 máy đang kết nối" in html, "the removed computer is still counted")
    print("Dashboard lists and counts only paired computers: PASS")


class Enrollment:
    def __init__(self, root: Path, state: dict | None) -> None:
        self.path, self.trust_file, self.state = root / "enrollment", root / "trust", state
        if state is not None:
            self.path.write_text("synthetic")

    def read(self) -> dict:
        return dict(self.state)

    def write(self, state: dict) -> None:
        self.state = dict(state)

    def api(self, *_args) -> SimpleNamespace:
        return SimpleNamespace(base_url="https://lab.invalid", server_key_pin="key-pin", post=lambda *_a: {
            "device_id": "new-device", "child_id": "new-kid", "access_token": "a", "refresh_token": "r",
            "access_expires_at": "2030-01-01T00:00:00+00:00",
        })


def verify_pair_again(root: Path) -> None:
    import win32com.shell.shell as shell

    store = LocalStateStore(root / "agent.sqlite3")
    store.save_remote_policy(1, policy_id="old", child_id="old-kid", payload={})
    enrollment = Enrollment(root, {"child_id": "old-kid", "device_id": "old", "refresh_token": "old"})

    def pair() -> None:
        with (
            patch.object(shell, "IsUserAnAdmin", lambda: True), patch.object(agent_runtime, "_load_trust", lambda _p: {}),
            patch.object(agent_runtime, "DeviceEnrollment", lambda _root: enrollment),
            patch.object(agent_runtime, "data_directory", lambda: root),
            patch.object(agent_runtime, "LocalStateStore", lambda: store),
            patch.object(agent_runtime.getpass, "getpass", lambda _p: "ABCD2345"),
        ):
            agent_runtime.pair_device("https://lab.invalid", "pin")

    try:
        pair()
    except RuntimeError:
        pass
    else:
        raise AssertionError("a computer that is still paired was paired again")

    runtime = agent_runtime.AgentRuntime.__new__(agent_runtime.AgentRuntime)
    runtime.state, runtime.enrollment, runtime.log = enrollment.read(), enrollment, lambda _m: None
    runtime._command_lock, runtime.command_stop, runtime.command_thread = threading.Lock(), threading.Event(), None
    code = 503

    def refuse(*_args):
        raise HTTPError("https://lab.invalid", code, "synthetic", {}, None)

    runtime.api = SimpleNamespace(post=refuse)
    for code, marked in ((503, None), (401, True)):
        try:
            runtime._refresh()
        except HTTPError:
            pass
        check(enrollment.state.get("removed_by_server") is marked, f"HTTP {code} marked the pairing wrongly")
    pair()
    check(enrollment.state["device_id"] == "new-device" and "removed_by_server" not in enrollment.state, "not paired")
    check(store.latest_remote_policy() is None, "the old rules stayed after pairing again")
    print("A removed computer can be paired again with a new code and no old rules: PASS")


def main() -> None:
    env = {"OPENGUARD_DATA_KEY_ID": "unpair-test", "OPENGUARD_DATA_KEY_B64": base64.b64encode(os.urandom(32)).decode()}
    verify_window()
    with tempfile.TemporaryDirectory(prefix="ogk-unpair-") as temp, patch.dict(os.environ, env):
        engine, sessions = create_store(Path(temp) / "server.sqlite3")
        try:
            verify_server(sessions)
        finally:
            engine.dispose()
        verify_pair_again(Path(temp))
    print("Block window and computer removal verification: PASS")


if __name__ == "__main__":
    main()
