"""Exercise TASK-078 HTTP/WSS and tray IPC on loopback with a disposable database."""

from __future__ import annotations

import base64
import json
import os
import secrets
import sqlite3
import ssl
import sys
import tempfile
import threading
import time
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, HTTPCookieProcessor, ProxyHandler, Request, build_opener

import uvicorn
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import func, select

from verify_local_agent_integration import request_json
from verify_task018_certificate_pin import create_certificate

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent_runtime import AgentRuntime, DeviceEnrollment
from app.database_dependencies import _session_factory
from app.dns_filter import decide_domain
from app.local_channel import LocalControlChannel
from app.local_store import LocalStateStore
from app.main import app
from app.models import Child, Command, Device, DeviceHeartbeat, UsageEvent
from app.security.tls import certificate_sha256_pin, create_server_context


def wait_for(check, seconds: float, label: str):
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        result = check()
        if result:
            return result
        time.sleep(0.05)
    raise RuntimeError(f"{label} exceeded {seconds:g} seconds")


class ParentBrowser:
    def __init__(self, origin: str, certificate: Path) -> None:
        self.origin = origin
        self.csrf = ""
        self.opener = build_opener(
            ProxyHandler({}), HTTPCookieProcessor(CookieJar()),
            HTTPSHandler(context=ssl.create_default_context(cafile=str(certificate))),
        )

    def request(self, path: str, *, method="GET", data=None, expected=200, csrf=True):
        request = Request(
            self.origin + path,
            method=method,
            data=json.dumps(data).encode() if data is not None else None,
            headers={
                "Origin": self.origin, "Content-Type": "application/json",
                **({"X-CSRF-Token": self.csrf} if csrf else {}),
            },
        )
        try:
            with self.opener.open(request, timeout=5) as response:
                assert response.status == expected
                if response.headers.get_content_type() == "application/json":
                    return json.load(response)
                return response.read().decode()
        except HTTPError as error:
            with error:
                assert error.code == expected, (path, error.code, expected)
                return json.load(error)

    def login_new_parent(self):
        email, password = "task078@example.test", secrets.token_urlsafe(24)
        csrf = self.request("/auth/csrf")["csrf_token"]
        credentials = {"email": email, "password": password, "csrf_token": csrf}
        self.request(
            "/auth/register", method="POST",
            data={**credentials, "password_confirmation": password}, expected=202,
        )
        credentials["csrf_token"] = self.request("/auth/csrf")["csrf_token"]
        self.csrf = self.request("/auth/login", method="POST", data=credentials)["csrf_token"]


def verify(root: Path) -> None:
    certificate, key = create_certificate(root, "task078")
    pin = certificate_sha256_pin(ssl.PEM_cert_to_DER_cert(certificate.read_text()))
    signer = Ed25519PrivateKey.generate()
    env = {
        "OPENGUARD_DB_PATH": str(root / "server.sqlite3"),
        "OPENGUARD_POLICY_SIGNING_KEY_ID": "task078",
        "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": base64.b64encode(signer.private_bytes_raw()).decode(),
        "OPENGUARD_DATA_KEY_ID": "task078",
        "OPENGUARD_DATA_KEY_B64": base64.b64encode(os.urandom(32)).decode(),
        "OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64": base64.b64encode(os.urandom(32)).decode(),
    }
    context = create_server_context(certificate, key)
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=0, lifespan="off", access_log=False,
        log_level="warning", timeout_graceful_shutdown=2,
        ssl_context_factory=lambda _config, _default: context,
    ))
    thread = threading.Thread(target=server.run, daemon=True)
    with patch.dict(os.environ, env):
        _session_factory.cache_clear()
        thread.start()
        try:
            wait_for(lambda: server.started, 5, "HTTPS server startup")
            origin = f"https://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
            parent = ParentBrowser(origin, certificate)
            parent.login_new_parent()
            child_id = parent.request("/parent/children", method="POST", data={"display_name": "Child to erase"}, expected=201)["child_id"]
            survivor_id = parent.request("/parent/children", method="POST", data={"display_name": "Survivor"}, expected=201)["child_id"]
            child_path = f"/parent/children/{child_id}"
            parent.request(child_path + "/quota", method="PUT", data={"weekday_minutes": 3, "weekend_minutes": 3})
            consent = parent.request("/enroll/consent")
            payload = {"child_id": child_id, "consent_confirmed": True, "consent_statement_version": consent["version"]}
            parent.request("/enroll/codes", method="POST", data=payload, expected=403, csrf=False)
            code = parent.request("/enroll/codes", method="POST", data=payload, expected=201)["code"]
            enrollment = DeviceEnrollment(root)
            enrollment.ca_file.write_bytes(certificate.read_bytes())
            enrollment.trust_file.write_text(json.dumps({
                "key_id": "task078", "public_key_b64": base64.b64encode(signer.public_key().public_bytes_raw()).decode(),
            }))
            api = enrollment.api(origin, pin)
            body = {"code": code, "device_fingerprint": {"platform": "windows", "agent_version": "task078-smoke"}}
            device = api.post("/enroll", body)
            try:
                api.post("/enroll", body)
            except HTTPError as error:
                with error:
                    assert error.code == 409 and json.load(error)["detail"] == "pairing_code_consumed"
            else:
                raise AssertionError("Pairing code replay succeeded")
            assert device["child_id"] == child_id and len(code) == 8
            enrollment.write({field: device[field] for field in (
                "child_id", "device_id", "access_token", "access_expires_at", "refresh_token",
            )} | {"base_url": origin, "certificate_pin": pin})
            print("INT-01 loopback: consent, CSRF, pairing, replay rejection PASS")
            run_managed_cases(root, parent, child_path, survivor_id, enrollment)
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            factory = _session_factory()
            factory.kw["bind"].dispose()
            _session_factory.cache_clear()
            assert not thread.is_alive(), "HTTPS server still running"


def run_managed_cases(root, parent, child_path, survivor_id, enrollment):
    store = LocalStateStore(root / "agent.sqlite3")
    channel = LocalControlChannel(store, auth_token=secrets.token_urlsafe(32), port=0, managed=True)
    runtime = AgentRuntime(store, enrollment, tray_present=channel.tray_active, log=lambda _: None)
    channel.activity_handler = runtime.observe_activity
    channel.request_handler = runtime.tray_request
    channel.start()
    channel_url = f"http://127.0.0.1:{channel.port}/v1"
    offline = threading.Event()
    lost_ack = threading.Event()
    lost_wipe_ack = threading.Event()
    wipe_retry = threading.Event()
    interrupt_command = threading.Event()
    command_saved = threading.Event()
    apply_command = runtime._apply_command
    open_api = runtime.api.open
    erase_child = store.erase_child_data
    sessions = _session_factory()

    def temporarily_locked_store(*args, **kwargs):
        if not wipe_retry.is_set():
            wipe_retry.set()
            raise sqlite3.OperationalError("synthetic locked local database")
        return erase_child(*args, **kwargs)

    def disconnect_after_grant(command):
        outcome = apply_command(command)
        if interrupt_command.is_set():
            assert outcome[0] == "applied"
            runtime.command_stop.set()
            command_saved.set()
            raise ConnectionError("synthetic disconnect before final command ACK")
        return outcome

    def intermittently_open(request):
        if offline.is_set():
            raise URLError("synthetic client-only disconnect")
        response = open_api(request)
        if request.full_url.endswith("/events") and not lost_ack.is_set():
            response.close()
            lost_ack.set()
            raise URLError("synthetic lost response after server commit")
        if "/device/deletions/" in request.full_url and request.full_url.endswith("/ack"):
            response.close()
            lost_wipe_ack.set()
            raise URLError("synthetic lost wipe ACK after server commit")
        return response

    def activity():
        return request_json(channel_url + "/activity", channel.auth_token, {
            "workstation_locked": False, "idle_seconds": 0,
        })[1]

    def tray(action, **kwargs):
        status, result = request_json(channel_url + "/requests", channel.auth_token, {"action": action, **kwargs})
        assert status == 200, (action, status)
        return result

    def queued_requests(count):
        with sessions() as db:
            events = db.scalars(select(UsageEvent).where(UsageEvent.event_type == "unlock_request").order_by(UsageEvent.id)).all()
            return [event.id for event in events] if len(events) == count else None

    def heartbeat():
        with sessions() as db:
            row = db.get(DeviceHeartbeat, runtime.state["device_id"])
            return (row.agent_status, row.reported_policy_version, row.quota_used_seconds) if row else None

    runtime.api.open = intermittently_open
    runtime._apply_command = disconnect_after_grant
    try:
        activity()
        runtime.start()
        version = wait_for(lambda: activity()["policy_revision"], 8, "Initial policy sync")
        assert heartbeat() == ("degraded", 0, 0)
        offline.set()
        wait_for(lambda: activity()["server_connectivity"] == "offline", 8, "Offline detection")
        assert activity()["policy_revision"] == version
        assert tray("extra_time")["queued"] and tray("extra_time")["queued"]
        requested = [row for row in store.pending_events() if row["payload"]["type"] == "unlock_request"]
        assert len(requested) == 2  # A quota warning may be queued with them.
        version = parent.request(child_path + "/quota", method="PUT", data={
            "weekday_minutes": 4, "weekend_minutes": 4,
        })["policy_version"]
        start = time.monotonic()
        offline.clear()
        wait_for(lambda: activity()["policy_revision"] == version, 8, "Policy sync after reconnect")
        policy_latency = time.monotonic() - start
        assert LocalStateStore(store.database_path).latest_remote_policy()["revision"] == version
        first, second = wait_for(lambda: queued_requests(2), 5, "Offline request batch drain")
        assert lost_ack.wait(8), "No upload response was lost"  # set just after the server commits
        # A quota warning raised after the batch was claimed goes out with the next one.
        requested_ids = {row["event_id"] for row in requested}
        wait_for(lambda: not requested_ids & {row["event_id"] for row in store.pending_events()}, 8,
                 "Idempotent upload after lost ACK")
        later_ids = {row["event_id"] for row in store.pending_events()}
        wait_for(lambda: not later_ids & {row["event_id"] for row in store.pending_events()}, 8,
                 "Upload of events raised after the claimed batch")
        with sessions() as db:
            delivered = db.scalars(select(UsageEvent.event_type)).all()
        assert "quota_warning" in delivered and delivered.count("unlock_request") == 2, delivered
        assert queued_requests(2) == [first, second]
        print(f"INT-02/04 loopback: policy synced in {policy_latency:.2f}s; outbox recovered in {time.monotonic() - start:.2f}s PASS")

        # Reproduce one minute of authenticated tray and policy polling within a rate window.
        for _ in range(20):
            assert tray("responses")["responses"] == []
        for _ in range(12):
            request = Request(
                f"{parent.origin}/policy?known_version={version}",
                headers={"Authorization": f"Bearer {runtime.state['access_token']}"},
            )
            try:
                with runtime.api.open(request):
                    raise AssertionError("Unchanged policy should return 304")
            except HTTPError as error:
                with error:
                    assert error.code == 304, error.code
        parent.request(child_path + "/protection", method="PUT", data={
            "category_filter": None, "school_portal_domains": ["school.example"],
            "rescue_service_domains": ["tongdai111.vn"], "review_unknown_domains": True,
        }, expected=200)
        wait_for(lambda: activity()["policy_revision"] == version + 1, 8, "Unknown domain review policy sync")
        version += 1
        domains, safety, _ = runtime._dns_policies()
        assert decide_domain("news.one.example", domains, safety_policy=safety)["reason"] == "pending_parent_approval"
        assert decide_domain("www.school.example", domains, safety_policy=safety)["reason"] == "safety_exception"
        false_block_ids = [
            tray("false_block", domain=domain)["report_id"] for domain in ("one.example", "two.example")
        ]
        profile = {"display_name": "Phụ huynh thử", "child_label": "Mẹ Lan"}
        assert parent.request("/parent/profile", method="PUT", data=profile) == profile
        pending = tray("responses")
        assert pending["recipient"] == "Mẹ Lan" and not pending["responses"]
        assert "display_name" not in pending and "email" not in pending
        start = time.monotonic()
        decisions = [
            parent.request(f"{child_path}/requests/{kind}/{request_id}/{outcome}", method="POST")["decision_id"]
            for kind, request_id, outcome in (
                ("extra-time", first, "approved"), ("extra-time", second, "rejected"),
                ("false-block", false_block_ids[0], "approved"), ("false-block", false_block_ids[1], "rejected"),
            )
        ]

        def applied():
            with sessions() as db:
                return db.scalar(select(Command.status)) == "applied"

        wait_for(applied, max(0.1, 5 - (time.monotonic() - start)), "Applied command ACK")
        elapsed = time.monotonic() - start
        assert elapsed < 5, "Command ACK did not meet the five-second bound"
        assert activity()["remaining_seconds"] > 900
        responses = tray("responses")["responses"]
        assert {item["decision_id"] for item in responses} == set(decisions)
        assert all(item["message"].startswith("Mẹ Lan ") for item in responses)
        for decision_id in decisions:
            tray("ack", decision_id=decision_id)
        assert tray("responses")["responses"] == []
        requests = parent.request(child_path + "/requests")
        assert "Đã duyệt" in requests and "Đã từ chối" in requests
        # Approving the report opens the site through a new signed policy version.
        wait_for(lambda: activity()["policy_revision"] == version + 1, 8, "Approved site policy sync")
        version += 1
        approved = store.latest_remote_policy()["payload"]["domain_filter_policy"]
        assert approved["allowed_domains"] == ["one.example"] and "two.example" not in approved["allowed_domains"]
        domains, safety, _ = runtime._dns_policies()
        assert decide_domain("news.one.example", domains, safety_policy=safety)["action"] == "allow"
        assert decide_domain("news.two.example", domains, safety_policy=safety)["reason"] == "pending_parent_approval"
        false_blocks = parent.request(child_path + "/false-block-reports")
        assert "one.example" in false_blocks and "two.example" in false_blocks
        assert activity()["policy_revision"] == version
        print(f"INT-03/05 loopback: authenticated poll load, applied ACK in {elapsed:.2f}s, tray quota, four decisions and portal reload PASS")

        channel.tray_timeout = 0.25
        wait_for(lambda: runtime.command_thread is None, 8, "No-tray worker suspension")
        assert request_json(channel_url + "/status", channel.auth_token)[0] == 200
        assert not channel.tray_active()
        channel.tray_timeout = 30
        activity()
        print("INT-07 loopback: losing tray samples stops command delivery; status reads do not renew presence PASS")

        # Interrupt one delivery after its local commit and before the final ACK.
        # A fresh Agent must accept the server replay without adding time again.
        parent.csrf = parent.request("/auth/session")["csrf_token"]
        interrupt_command.set()
        assert tray("extra_time")["queued"]
        third = wait_for(lambda: (queued_requests(3) or [None])[-1], 8, "Third tray request upload")
        parent.request(f"{child_path}/requests/extra-time/{third}/approved", method="POST")
        assert command_saved.wait(5), "Command did not commit locally"

        def command_status_counts():
            with sessions() as db:
                return dict(db.execute(select(Command.status, func.count()).group_by(Command.status)).all())

        assert command_status_counts() == {"applied": 1, "received": 1}
        day = datetime.now().astimezone().date().isoformat()
        child_id = runtime.state["child_id"]
        runtime.close()
        store = LocalStateStore(store.database_path)
        assert store.reward_seconds(child_id=child_id, local_day=day) == 1800
        erase_child = store.erase_child_data
        runtime = AgentRuntime(store, enrollment, tray_present=channel.tray_active, log=lambda _: None)
        open_api = runtime.api.open
        runtime.api.open = intermittently_open
        channel.activity_handler = runtime.observe_activity
        channel.request_handler = runtime.tray_request
        assert runtime.quota_used_seconds == 0
        usage = store.daily_quota_usage(day)["used_seconds"]
        assert usage > 0
        activity()
        runtime.start()
        wait_for(lambda: heartbeat() == ("running", version, usage), 8, "Restored quota in restart heartbeat")
        wait_for(lambda: command_status_counts() == {"applied": 2}, 8, "Final ACK after Agent restart")
        assert store.reward_seconds(child_id=child_id, local_day=day) == 1800
        assert 1800 < activity()["remaining_seconds"] <= 2040
        print("INT-03 loopback: lost final command ACK, Agent restart, one grant on replay PASS")

        parent.csrf = parent.request("/auth/session")["csrf_token"]
        offline.set()
        wait_for(lambda: activity()["server_connectivity"] == "offline", 8, "Offline before deletion")
        assert tray("extra_time")["queued"]
        deletion = parent.request(child_path + "/delete-data", method="POST", data={"confirmation": "XOA"}, expected=202)
        assert deletion["status"] == "waiting_for_devices" and deletion["pending_devices"] == 1
        child_id = runtime.state["child_id"]
        store.erase_child_data = temporarily_locked_store
        offline.clear()
        assert wipe_retry.wait(8), "Client did not attempt the local wipe"
        assert not lost_wipe_ack.is_set(), "Client acknowledged a failed local wipe"
        assert lost_wipe_ack.wait(8), "Client did not retry the local wipe"
        runtime.close()
        assert enrollment.read()["pending_deletion_id"] == deletion["deletion_id"]

        # Reopen local state as a restarted service would. The server has already
        # committed the first ACK, so the retry must use the saved ticket.
        reopened = LocalStateStore(store.database_path)
        assert reopened.pending_events() == [] and reopened.latest_remote_policy() is None
        restarted = AgentRuntime(reopened, enrollment, tray_present=channel.tray_active, log=lambda _: None)
        assert restarted.device_status == "deleting"
        restarted.sync_once()
        assert restarted.stop_event.is_set() and not enrollment.path.exists()
        assert reopened.pending_events() == [] and reopened.latest_remote_policy() is None
        receipt = next(row for row in parent.request("/parent/deletions") if row["deletion_id"] == deletion["deletion_id"])
        assert receipt["status"] == "completed" and receipt["pending_devices"] == 0
        with sessions() as db:
            assert db.get(Child, child_id) is None and db.get(Child, survivor_id) is not None
            assert not db.scalar(select(func.count()).select_from(UsageEvent).where(UsageEvent.child_id == child_id))
            assert db.scalar(select(func.count()).select_from(Device)) == 0
        print("INT-06 loopback: offline wipe, locked store retry, lost ACK, restart and unrelated child preserved PASS")
    finally:
        channel.stop()
        runtime.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="ogk-task078-loopback-") as folder:
        verify(Path(folder))
