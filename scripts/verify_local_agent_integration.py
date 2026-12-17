"""Verify local store, loopback IPC, and tray-presence integration (TASK-027/029/031)."""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_channel import LocalControlChannel
from app.local_store import LocalStateStore


def request_json(url: str, token: str | None, payload: dict[str, object] | None = None):
    headers = {"Accept": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers)
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        return exc.code, json.loads(exc.read())


def main() -> None:
    try:
        LocalControlChannel(host="0.0.0.0", auth_token="invalid")
    except ValueError:
        print("Loopback-only bind enforcement: PASS")
    else:
        raise RuntimeError("The local channel accepted a non-loopback bind address")

    with tempfile.TemporaryDirectory(prefix="ogk-task026-031-") as temp:
        root = Path(temp)
        database = root / "agent-state.sqlite3"
        token = "A" * 43
        store = LocalStateStore(database)
        store.initialize_demo_policy()
        initial_policy = store.latest_policy()
        if not initial_policy or initial_policy["payload"].get("remaining_seconds") != 3600:
            raise RuntimeError("Demo countdown policy was not initialized")
        store.save_policy(
            2,
            {"mode": "demo", "remaining_seconds": 1800, "notice": "verification"},
        )
        reopened = LocalStateStore(database)
        if reopened.latest_policy()["revision"] != 2:
            raise RuntimeError("Cached policy did not persist after reopening SQLite")
        print("SQLite policy initialization, update and restart persistence: PASS")

        event = {
            "ts": "2026-12-03T00:00:00Z",
            "device_id": "lab-device",
            "child_id": "lab-child",
            "type": "app_start",
            "subject": "Example App",
            "duration_sec": None,
            "policy_id": "lab-policy",
        }
        event_id = reopened.enqueue_event(event)
        if not event_id or len(reopened.pending_events()) != 1:
            raise RuntimeError("Validated event was not placed in the local queue")
        try:
            reopened.enqueue_event({**event, "full_url": "https://example.test/path"})
        except Exception:
            pass
        else:
            raise RuntimeError("The local queue accepted a field outside the event schema")
        print("SQLite event queue and exact event schema validation: PASS")

        channel = LocalControlChannel(
            reopened,
            auth_token=token,
            port=0,
            tray_start_grace=10,
            tray_timeout=2,
        )
        channel.start()
        try:
            base_url = f"http://127.0.0.1:{channel.port}"
            status, _ = request_json(f"{base_url}/v1/status", None)
            if status != 401:
                raise RuntimeError(f"Unauthenticated local request returned {status}, not 401")
            status, result = request_json(f"{base_url}/v1/status", token)
            if status != 200 or result.get("service") != "running":
                raise RuntimeError("Authenticated local status request failed")
            status, _ = request_json(f"{base_url}/v1/events", token, event)
            if status != 202:
                raise RuntimeError("Authenticated local event request was not accepted")
            status, _ = request_json(
                f"{base_url}/v1/events",
                token,
                {**event, "full_url": "https://example.test/path"},
            )
            if status != 400:
                raise RuntimeError("Invalid event payload was not rejected")
            if not channel.tray_present():
                raise RuntimeError("Authenticated status did not register tray heartbeat")
            time.sleep(2.1)
            if channel.tray_present():
                raise RuntimeError("Expired tray heartbeat was not detected")
            print("Loopback bearer auth, event validation and tray heartbeat expiry: PASS")
        finally:
            channel.stop()

    service_source = (Path(__file__).resolve().parents[1] / "app" / "windows_service.py").read_text(encoding="utf-8")
    if "channel.tray_present()" not in service_source:
        raise RuntimeError("Windows service is missing the visible-tray watchdog")
    print("Visible-tray watchdog source check: PASS")
    print("Local agent integration verification: PASS (ProgramData ACL and live service integration still require the lab session)")


if __name__ == "__main__":
    main()
