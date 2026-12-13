"""Authenticated loopback-only HTTP channel between service and tray UI."""

from __future__ import annotations

import hmac
import json
import math
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

from pydantic import ValidationError

from app.local_store import LocalStateStore, data_directory
from app.offline_policy import offline_policy_status


LOOPBACK_HOST = "127.0.0.1"
DEFAULT_PORT = 45731
IPC_DIRECTORY_NAME = "IPC"
TOKEN_FILENAME = "tray.token"
MAX_REQUEST_BYTES = 16_384


def token_path() -> Path:
    return data_directory() / IPC_DIRECTORY_NAME / TOKEN_FILENAME


class LocalControlChannel:
    def __init__(
        self,
        store: LocalStateStore | None = None,
        *,
        auth_token: str | None = None,
        host: str = LOOPBACK_HOST,
        port: int = DEFAULT_PORT,
        tray_start_grace: float = 90,
        tray_timeout: float = 30,
        tray_active_timeout: float | None = None,
        managed: bool = False,
    ) -> None:
        if host != LOOPBACK_HOST:
            raise ValueError("The local channel may bind only to 127.0.0.1")
        self.store = store or LocalStateStore()
        self.auth_token = auth_token or token_path().read_text(encoding="ascii").strip()
        if not self.auth_token or len(self.auth_token) > 256:
            raise RuntimeError("Local IPC token is missing or invalid")
        self.host = host
        self.port = port
        self.tray_start_grace = tray_start_grace
        self.tray_timeout = tray_timeout
        self.tray_active_timeout = tray_active_timeout
        self.managed = managed
        self.activity_handler = None
        self.request_handler = None
        self.started_at = time.monotonic()
        self.last_heartbeat: float | None = None
        self._presence_lock = threading.Lock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        channel = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "OpenGuardLocal/1"
            sys_version = ""

            def setup(self) -> None:
                self.request.settimeout(3)
                super().setup()

            def log_message(self, _format: str, *_args: object) -> None:
                # Never write request headers or event contents to console/logs.
                return

            def _authorized(self) -> bool:
                if self.client_address[0] != LOOPBACK_HOST:
                    self._send_json(403, {"error": "loopback only"})
                    return False
                prefix = "Bearer "
                supplied = self.headers.get("Authorization", "")
                if not supplied.isascii() or not supplied.startswith(prefix) or not hmac.compare_digest(
                    supplied[len(prefix) :], channel.auth_token
                ):
                    self._send_json(401, {"error": "unauthorized"})
                    return False
                return True

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(encoded)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(encoded)

            def do_GET(self) -> None:
                if not self._authorized():
                    return
                if self.path == "/v1/status":
                    if not channel.managed:
                        with channel._presence_lock:
                            channel.last_heartbeat = time.monotonic()
                    self._send_status({})
                    return
                if self.path == "/v1/policy" and not channel.managed:
                    snapshot = offline_policy_status(channel.store)
                    policy = snapshot["policy"]
                    if policy is None:
                        self._send_json(404, {"error": "no cached policy"})
                    else:
                        effective_policy = {
                            **policy,
                            "payload": snapshot["effective_policy"],
                            "policy_status": snapshot["policy_status"],
                            "offline_age_seconds": snapshot["offline_age_seconds"],
                            "enforcement_enabled": snapshot["enforcement_enabled"],
                            "safety_exceptions_preserved": snapshot["safety_exceptions_preserved"],
                            "emergency_calls_allowed": snapshot["emergency_calls_allowed"],
                        }
                        self._send_json(200, effective_policy)
                    return
                self._send_json(404, {"error": "not found"})

            def _send_status(self, activity: dict[str, object]) -> None:
                snapshot = offline_policy_status(channel.store, remote_only=channel.managed)
                policy = snapshot["policy"]
                payload = policy["payload"] if policy else {}
                self._send_json(
                    200,
                    {
                        "service": "running",
                        "server_time_utc": datetime.now(timezone.utc).isoformat(),
                        "policy_revision": policy["revision"] if policy else None,
                        "remaining_seconds": snapshot["remaining_seconds"],
                        "policy_status": snapshot["policy_status"],
                        "offline_age_seconds": snapshot["offline_age_seconds"],
                        "server_connectivity": snapshot["server_connectivity"],
                        "enforcement_enabled": snapshot["enforcement_enabled"] and not channel.managed,
                        "safety_exceptions_preserved": snapshot["safety_exceptions_preserved"],
                        "demo_mode": payload.get("mode") == "demo",
                        "notice": (
                            "Không kết nối được máy chủ; đang dùng chính sách đã xác minh gần nhất."
                            if snapshot["server_connectivity"] == "offline"
                            and snapshot["policy_status"] == "cached_valid"
                            else "Đang dùng chính sách đã xác minh gần nhất."
                            if snapshot["policy_status"] == "cached_valid"
                            else "Không xác minh được máy chủ trong 7 ngày; đã chuyển fail-open có giới hạn."
                            if snapshot["policy_status"] == "limited_fail_open"
                            else payload.get("notice")
                        ),
                        **activity,
                    },
                )

            def do_POST(self) -> None:
                if not self._authorized():
                    return
                paths = {"/v1/activity", "/v1/requests"} if channel.managed else {"/v1/events"}
                if self.path not in paths:
                    self._send_json(404, {"error": "not found"})
                    return
                content_length = self.headers.get("Content-Length")
                if content_length is None:
                    self._send_json(411, {"error": "content length required"})
                    return
                try:
                    length = int(content_length)
                except ValueError:
                    self._send_json(400, {"error": "invalid content length"})
                    return
                if length < 0:
                    self._send_json(400, {"error": "invalid content length"})
                    return
                if length == 0:
                    self._send_json(400, {"error": "empty request body"})
                    return
                if length > MAX_REQUEST_BYTES:
                    # Discard a bounded part first; closing with unread bytes makes
                    # Windows reset the connection before the client reads the 413.
                    self.rfile.read(min(length, 4 * MAX_REQUEST_BYTES))
                    self._send_json(413, {"error": "request too large"})
                    return
                try:
                    raw = json.loads(self.rfile.read(length))
                    if not isinstance(raw, dict):
                        raise ValueError("payload must be a JSON object")
                    if self.path == "/v1/activity":
                        self._accept_activity(raw)
                        return
                    if self.path == "/v1/requests":
                        if channel.request_handler is None and raw.get("action") == "exit":
                            self._send_json(200, {"allowed": True})  # Not paired: no parent code exists.
                        elif channel.request_handler is None:
                            self._send_json(503, {"error": "device unavailable"})
                        else:
                            self._send_json(200, channel.request_handler(raw))
                        return
                    event_id = channel.store.enqueue_event(raw)
                except HTTPError as exc:
                    exc.close()
                    self._send_json(exc.code, {"error": "server rejected the operation"})
                    return
                except (OSError, RuntimeError):
                    self._send_json(503, {"error": "device or server unavailable"})
                    return
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError, ValidationError):
                    self._send_json(400, {"error": "invalid event payload"})
                    return
                self._send_json(202, {"event_id": event_id, "queued": True})

            def _accept_activity(self, raw: dict[str, object]) -> None:
                idle = raw.get("idle_seconds")
                locked = raw.get("workstation_locked")
                foreground = raw.get("foreground_pid")
                if (
                    not set(raw) <= {"idle_seconds", "workstation_locked", "foreground_pid"}
                    or type(idle) not in {float, int}
                    or not 0 <= idle <= 4_294_968
                    or not math.isfinite(idle)
                    or type(locked) is not bool
                    or ("foreground_pid" in raw and (type(foreground) is not int or not 1 <= foreground <= 0xFFFFFFFF))
                ):
                    raise ValueError("invalid activity sample")
                with channel._presence_lock:
                    channel.last_heartbeat = time.monotonic()
                activity = channel.activity_handler(float(idle), locked, foreground) if channel.activity_handler else {}
                self._send_status(activity)

        self._httpd = ThreadingHTTPServer((self.host, self.port), Handler)
        self._httpd.daemon_threads = True
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(
            target=self._httpd.serve_forever,
            kwargs={"poll_interval": 0.25},
            name="OpenGuardLocalChannel",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None

    def tray_present(self, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._presence_lock:
            last = self.last_heartbeat
        if last is None:
            return current - self.started_at < self.tray_start_grace
        return current - last < self.tray_timeout

    def wait_for_tray(self) -> None:
        """Restart the startup grace, as if the service had just started."""
        with self._presence_lock:
            self.last_heartbeat = None
            self.started_at = time.monotonic()

    def tray_active(self, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._presence_lock:
            last = self.last_heartbeat
        timeout = self.tray_timeout if self.tray_active_timeout is None else self.tray_active_timeout
        return last is not None and current - last < min(timeout, self.tray_timeout)
