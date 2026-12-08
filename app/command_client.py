"""Authenticated, non-enforcing lab consumer for the command WebSocket."""

from __future__ import annotations

import json
import ssl
import threading
import time
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

from websockets.sync.client import connect

from app.local_store import LocalStateStore


def _websocket_url(base_url: str) -> tuple[str, ssl.SSLContext | None]:
    parts = urlsplit(base_url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ValueError("command API URL must be HTTP(S) with a hostname")
    scheme = "wss" if parts.scheme == "https" else "ws"
    context = None
    if scheme == "wss":
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        # The lab CA is added by the caller through OPENGUARD_LAB_AGENT_CA_FILE.
    if parts.path and parts.path != "/":
        raise ValueError("command API URL must not include a path")
    return urlunsplit((scheme, parts.netloc, "/commands/ws", "", "")), context


def _wait_for_ack(socket, *, command_id: str, expected_status: str) -> None:
    response = json.loads(socket.recv(timeout=5))
    if (
        not isinstance(response, dict)
        or response.get("type") != "acknowledged"
        or response.get("command_id") != command_id
        or response.get("status") != expected_status
    ):
        raise ValueError("command acknowledgement did not match the submitted state")


def _apply_lab_command(
    command: dict[str, object], *, child_id: str, store: LocalStateStore
) -> tuple[str, str]:
    command_id = command.get("command_id")
    command_type = command.get("command_type")
    payload = command.get("payload")
    if not isinstance(command_id, str) or not command_id or not isinstance(payload, dict):
        return "failed", "malformed command"
    if payload:
        return "failed", "non-empty command payload is not supported"
    if command_type == "add_time_15m":
        local_day = datetime.now().astimezone().date().isoformat()
        try:
            store.apply_reward_grant(
                task_id=f"command:{command_id}",
                child_id=child_id,
                local_day=local_day,
                reward_minutes=15,
            )
        except ValueError as exc:
            return "failed", str(exc)
        return "applied", "15 minutes recorded once in the lab quota cache; tray timer is not connected"
    if command_type in {"lock", "unlock"}:
        return "failed", f"{command_type} is not enforced by the lab agent"
    return "failed", "unknown command type"


def run_command_channel(
    *,
    base_url: str,
    token: str,
    child_id: str,
    store: LocalStateStore,
    stop_event: threading.Event,
    ca_file: str | None = None,
) -> None:
    """Reconnect to the device WebSocket and report honest lab command outcomes."""
    uri, context = _websocket_url(base_url)
    if context is not None and ca_file:
        context.load_verify_locations(cafile=ca_file)
    print("Authenticated command channel starting; no Windows lock actions are enabled.")
    while not stop_event.is_set():
        try:
            with connect(
                uri,
                additional_headers={"Authorization": f"Bearer {token}"},
                ssl=context,
                # `None` explicitly disables environment proxy discovery in
                # websockets 16/17; `False` is not a valid proxy value there.
                proxy=None,
                open_timeout=10,
                ping_interval=20,
                ping_timeout=20,
                close_timeout=3,
                max_size=64 * 1024,
            ) as socket:
                print("Authenticated command WebSocket connected.")
                while not stop_event.is_set():
                    try:
                        raw = socket.recv(timeout=1)
                    except TimeoutError:
                        continue
                    command = json.loads(raw)
                    if not isinstance(command, dict) or command.get("type") != "command":
                        print("Command channel ignored an invalid server frame.")
                        continue
                    command_id = command.get("command_id")
                    if not isinstance(command_id, str) or not command_id:
                        print("Command channel ignored a frame without command ID.")
                        continue
                    socket.send(json.dumps({"command_id": command_id, "status": "received"}))
                    _wait_for_ack(socket, command_id=command_id, expected_status="received")
                    final_status, detail = _apply_lab_command(
                        command, child_id=child_id, store=store
                    )
                    socket.send(json.dumps({"command_id": command_id, "status": final_status}))
                    _wait_for_ack(socket, command_id=command_id, expected_status=final_status)
                    print(
                        f"Command {command.get('command_type')} received and {final_status}; {detail}."
                    )
        except TimeoutError:
            continue
        except Exception as exc:
            if stop_event.is_set():
                return
            print(f"Command channel disconnected ({type(exc).__name__}); retrying shortly.")
            stop_event.wait(3)
