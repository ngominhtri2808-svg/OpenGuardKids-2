"""Regression checks for the service worker on temporary data and loopback."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import ssl
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import Request

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.requests import Request as WebRequest
from websockets.sync.client import connect
from websockets.sync.server import serve

from verify_local_agent_integration import request_json
from verify_task018_certificate_pin import create_certificate

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent_runtime import AgentApi, AgentRuntime
from app.command_client import _apply_lab_command, run_command_channel
from app.database import create_store
from app.dns_filter import decide_domain
from app.local_channel import LocalControlChannel
from app.local_store import LocalStateStore
from app.main import app
from app.models import Child, Device, DeviceHeartbeat, Parent
from app.offline_policy import offline_policy_status
from app.security.tls import certificate_sha256_pin, create_server_context
from app.security.data_cipher import DataCipher
from app.security.sessions import SESSION_COOKIE_NAME, issue_session
from app.routes.parent_policies import parent_dashboard


def verify_pin(root: Path) -> None:
    certificate, key = create_certificate(root, "managed-agent")
    pin = certificate_sha256_pin(ssl.PEM_cert_to_DER_cert(certificate.read_text()))
    context = create_server_context(certificate, key)
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f"https://127.0.0.1:{server.server_port}"
        request = Request(origin + "/health")
        try:
            with AgentApi(origin, pin, certificate).open(request) as response:
                assert response.status == 200
            try:
                AgentApi(origin, "0" * 64, certificate).open(request)
            except URLError as exc:
                assert isinstance(exc.reason, ssl.SSLCertVerificationError)
            else:
                raise AssertionError("Managed HTTPS accepted the wrong certificate pin")
            assert hits == ["/health"]
        finally:
            server.shutdown()
            worker.join()

    handled = threading.Event()
    stop = threading.Event()

    def command_peer(socket):
        socket.send(json.dumps({"type": "command", "command_id": "probe", "command_type": "add_time_15m"}))
        for status in ("received", "applied"):
            assert json.loads(socket.recv(timeout=2)) == {"command_id": "probe", "status": status}
            socket.send(json.dumps({"type": "acknowledged", "command_id": "probe", "status": status}))
        handled.set()

    with serve(command_peer, "127.0.0.1", 0, ssl=context) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f"https://127.0.0.1:{server.socket.getsockname()[1]}"
        command_worker = threading.Thread(target=run_command_channel, kwargs={
            "base_url": origin, "token": "synthetic-token", "child_id": "test-child",
            "store": LocalStateStore(root / "command.sqlite3"),
            "stop_event": stop, "tls_context": AgentApi(origin, pin, certificate).context,
            "apply_command": lambda _: ("applied", "synthetic"),
            "log": lambda _: None,
        })
        command_worker.start()
        try:
            assert handled.wait(4), "Pinned command connection did not acknowledge the command"
        finally:
            stop.set()
            command_worker.join()
            server.shutdown()
            worker.join()

    with serve(lambda socket: socket.send("connected"), "127.0.0.1", 0, ssl=context) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f"https://127.0.0.1:{server.socket.getsockname()[1]}"
        uri = origin.replace("https:", "wss:") + "/commands/ws"
        try:
            with connect(uri, ssl=AgentApi(origin, pin, certificate).context, proxy=None) as socket:
                assert socket.recv(timeout=2) == "connected"
            try:
                connect(uri, ssl=AgentApi(origin, "0" * 64, certificate).context, proxy=None)
            except ssl.SSLCertVerificationError:
                pass
            else:
                raise AssertionError("Managed WSS accepted the wrong certificate pin")
        finally:
            server.shutdown()
            worker.join()


def verify_activity(root: Path) -> None:
    store = LocalStateStore(root / "agent.sqlite3")
    store.initialize_demo_policy()
    channel = LocalControlChannel(store, port=0, auth_token="synthetic-token", managed=True)
    channel.start()
    url = f"http://127.0.0.1:{channel.port}/v1"
    try:
        assert request_json(url + "/status", channel.auth_token)[1]["policy_revision"] is None
        assert not channel.tray_active()
        malformed = {"idle_seconds": -1, "workstation_locked": False}
        assert request_json(url + "/activity", channel.auth_token, malformed)[0] == 400
        assert not channel.tray_active()

        class Enrollment:
            trust_file = root / "trust.json"
            path = root / "enrollment.dpapi"

            def read(self):
                return {
                    "base_url": "https://localhost", "certificate_pin": "0" * 64,
                    "child_id": "test-child", "device_id": "test-device", "access_token": "synthetic-token",
                }

            def api(self, origin, pin):
                return AgentApi(origin, pin, None)

        signing_key = Ed25519PrivateKey.generate()
        public_bytes = signing_key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw,
        )
        Enrollment.trust_file.write_text(json.dumps({
            "key_id": "test", "public_key_b64": base64.b64encode(public_bytes).decode(),
        }))
        runtime = AgentRuntime(store, Enrollment(), tray_present=channel.tray_active, log=print)
        channel.activity_handler = runtime.observe_activity
        channel.request_handler = runtime.tray_request
        now = datetime.now(timezone.utc)
        store.save_remote_policy(
            1, policy_id="test-policy", child_id="test-child",
            payload={
                "daily_quota": {"weekday_minutes": 3, "weekend_minutes": 3},
                "domain_filter_policy": {"blocked_domains": ["blocked.example"]},
            },
            verified_at=now, expires_at=now + timedelta(hours=1),
        )
        store.mark_server_connectivity("offline")
        active = {"idle_seconds": 0, "workstation_locked": False}
        status = request_json(url + "/activity", channel.auth_token, active)[1]
        assert channel.tray_active() and status["remaining_seconds"] == 180
        assert status["server_connectivity"] == "offline" and not status["enforcement_enabled"]
        policy, safety, _ = runtime._dns_policies()
        assert decide_domain("sub.blocked.example", policy, safety_policy=safety)["action"] == "block"
        assert request_json(url + "/requests", channel.auth_token, {"action": "extra_time"})[1]["queued"]
        assert store.pending_events()[-1]["payload"]["type"] == "unlock_request"
        time.sleep(1.05)
        status = request_json(url + "/activity", channel.auth_token, active)[1]
        assert status["remaining_seconds"] == 179 and runtime.quota_used_seconds == 1
        locked = {**active, "workstation_locked": True}
        assert request_json(url + "/activity", channel.auth_token, locked)[1]["remaining_seconds"] == 179
        assert offline_policy_status(store, now=now + timedelta(hours=1))["policy_status"] == "policy_expired"
        runtime.child_account_sid = "S-1-5-21-1-2-3-1001"
        foreground = {**active, "foreground_pid": 42}
        with patch("app.agent_runtime.foreground_application", return_value=Path("learning.exe")):
            request_json(url + "/activity", channel.auth_token, foreground)
            time.sleep(1.05)
            request_json(url + "/activity", channel.auth_token, foreground)
        request_json(url + "/activity", channel.auth_token, locked)
        sessions = [row["payload"] for row in store.pending_events() if row["payload"]["subject"] == "learning.exe"]
        assert [event["type"] for event in sessions] == ["app_start", "app_stop"]
        assert sessions[1]["duration_sec"] == 1 and "foreground_pid" not in sessions[1]

        from app.daily_quota import record_daily_usage

        quota = {"weekday_minutes": 3, "weekend_minutes": 3}
        application = {"rules": [
            {"app_id": "game", "process_name": "game.exe", "sha256": "a" * 64, "action": "allow", "group_id": "games"},
            {"app_id": "study", "process_name": "study.exe", "sha256": "b" * 64, "action": "allow", "group_id": "study"},
        ]}
        store.save_remote_policy(
            2, policy_id="test-policy-two", child_id="test-child",
            payload={"daily_quota": quota, "application_policy": application},
        )
        day = datetime.now().astimezone().date()
        record_daily_usage(store, quota, local_day=day, additional_seconds=500)
        expected_rules = []
        terminated = []

        def scan_apps(rules, *, child_sid, handle_block):
            expected_rules.append([(rule.app_id, rule.action) for rule in rules.rules])
            for rule in rules.rules:
                if rule.action == "block":
                    handle_block({
                        "app_id": rule.app_id, "process_name": rule.process_name,
                        "recognized": True, "action": "block",
                    }, 42, terminated.append)

        with patch("app.agent_runtime.enforce_applications", side_effect=scan_apps):
            runtime._scan_apps(runtime.child_account_sid)
            assert terminated == [42] and expected_rules[-1] == [("game", "block"), ("study", "allow")]
            command = {"command_id": "grant-once", "command_type": "add_time_15m", "payload": {}}
            for day_offset in (0, 1):
                day_label = (day + timedelta(days=day_offset)).isoformat()
                assert _apply_lab_command(command, child_id="test-child", store=store, local_day=day_label)[0] == "applied"
            assert store.reward_seconds(child_id="test-child", local_day=day.isoformat()) == 900
            assert store.reward_seconds(child_id="test-child", local_day=(day + timedelta(days=1)).isoformat()) == 0
            runtime._scan_apps(runtime.child_account_sid)
            assert terminated == [42] and expected_rules[-1] == [("game", "allow"), ("study", "allow")]
        store.save_remote_policy(
            3, policy_id="test-policy-three", child_id="test-child",
            payload={"daily_quota": quota, "domain_filter_policy": {"blocked_domains": ["blocked.example"]}},
        )
        runtime.device_status = "credentials_rejected"
        assert request_json(url + "/activity", channel.auth_token, active)[1]["remaining_seconds"] is None
        policy, safety, _ = runtime._dns_policies()
        assert decide_domain("sub.blocked.example", policy, safety_policy=safety)["action"] == "forward"
    finally:
        channel.stop()


def verify_outbox(root: Path) -> None:
    path = root / "outbox.sqlite3"
    store = LocalStateStore(path)
    event = {
        "ts": datetime.now(timezone.utc).isoformat(), "device_id": "test-device",
        "child_id": "test-child", "type": "app_start", "subject": "Synthetic",
        "duration_sec": None, "policy_id": "test-policy",
    }
    first = store.enqueue_event(event)
    original = store.claim_event_batch()
    second = store.enqueue_event({**event, "subject": "Another app"})
    reopened = LocalStateStore(path)
    assert reopened.claim_event_batch() == original
    assert reopened.remove_events([first]) == 1
    new_batch = reopened.claim_event_batch()
    assert new_batch[0] != original[0] and new_batch[2][0]["event_id"] == second


def verify_dashboard(root: Path) -> None:
    env = {
        "OPENGUARD_DATA_KEY_ID": "managed-test",
        "OPENGUARD_DATA_KEY_B64": base64.b64encode(os.urandom(32)).decode(),
    }
    engine, sessions = create_store(root / "dashboard.sqlite3")
    now = datetime.now(timezone.utc)
    try:
        with patch.dict(os.environ, env):
            cipher = DataCipher.from_environment()
            with sessions.begin() as db:
                for owner in ("own", "other"):
                    db.add(Parent(
                        id=owner, email_lookup_hash=hashlib.sha256(owner.encode()).digest(),
                        email_ciphertext=b"fixture", email_nonce=b"x" * 12,
                        email_key_id=env["OPENGUARD_DATA_KEY_ID"], password_hash="fixture",
                    ))
                    db.flush()
                    name = cipher.encrypt_text("Child fixture " + owner, purpose="children.display_name")
                    db.add(Child(
                        id=f"child-{owner}", parent_id=owner, display_name_ciphertext=name.ciphertext,
                        display_name_nonce=name.nonce, display_name_key_id=name.key_id,
                    ))
                db.flush()
                for name, owner, received, seconds in (
                    ("own-device", "own", now, 125),
                    ("other-device", "other", now, 125),
                    ("stale-device", "own", now - timedelta(minutes=30), 599),
                ):
                    db.add(Device(id=name, child_id=f"child-{owner}", fingerprint_minimal={}, device_secret_hash=os.urandom(32)))
                    db.flush()
                    db.add(DeviceHeartbeat(
                        device_id=name, agent_status="degraded", quota_used_seconds=seconds,
                        reported_policy_version=3, received_at=received,
                    ))
                token, _ = issue_session(db, "own")
            request = WebRequest({
                "type": "http", "method": "GET", "path": "/parent/dashboard", "scheme": "https",
                "client": ("127.0.0.1", 10000), "server": ("127.0.0.1", 8443),
                "headers": [(b"cookie", f"{SESSION_COOKIE_NAME}={token}".encode())],
                "router": app.router, "app": app,
            })
            with sessions() as db:
                result = parent_dashboard(request, db)
            assert result.status_code == 200
            html = result.body.decode()
            assert "own-devi" in html and "Đã dùng 2 phút</div>" in html and "Máy tính 1" in html and "Chính sách 3" not in html
            assert "stale-de" in html and "Mất liên lạc" in html and "9 phút 59" not in html
            assert "other-de" not in html and "Child fixture other" not in html
    finally:
        engine.dispose()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-managed-") as directory:
        root = Path(directory)
        verify_pin(root)
        print("HTTPS/WSS certificate pin checked before application data: PASS")
        verify_activity(root)
        print("Managed IPC, visible tray signal, offline usage and policy expiry: PASS")
        print("Scoped app duration, quota-limited games and cross-day command replay: PASS")
        verify_outbox(root)
        print("Outbox batch survives new events and database reopen: PASS")
        verify_dashboard(root)
        print("Dashboard shows recent, child-scoped heartbeat and quota data: PASS")


if __name__ == "__main__":
    main()
