"""Verify authenticated WebSocket command delivery and ack lifecycle in-process."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.responses import Response

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import DEVICE_TOKEN_SIGNING_KEY_ENV  # noqa: E402
from app.database import create_store  # noqa: E402
from app.database_dependencies import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Child, Command, Device, Parent  # noqa: E402
from app.routes.commands import acknowledge_command_http  # noqa: E402
from app.schemas.commands import CommandAckRequest  # noqa: E402
from app.security.device_tokens import issue_device_tokens  # noqa: E402
from app.services.commands import pending_commands_for_device  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


class InProcessWebSocket:
    """Small ASGI WebSocket driver; it opens no network socket."""

    def __init__(self, asgi_app, *, token: str | None) -> None:
        self.asgi_app = asgi_app
        self.token = token
        self.incoming: asyncio.Queue[dict] = asyncio.Queue()
        self.outgoing: asyncio.Queue[dict] = asyncio.Queue()
        self.task: asyncio.Task | None = None

    async def _receive(self) -> dict:
        if not hasattr(self, "_connected"):
            self._connected = True
            return {"type": "websocket.connect"}
        return await self.incoming.get()

    async def _send(self, event: dict) -> None:
        await self.outgoing.put(event)

    def _scope(self) -> dict:
        headers = [(b"host", b"testserver")]
        if self.token is not None:
            headers.append((b"authorization", f"Bearer {self.token}".encode("ascii")))
        return {
            "type": "websocket",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "scheme": "ws",
            "path": "/commands/ws",
            "raw_path": b"/commands/ws",
            "query_string": b"",
            "root_path": "",
            "headers": headers,
            "client": ("127.0.0.1", 51234),
            "server": ("testserver", 80),
            "subprotocols": [],
            "state": {},
        }

    async def connect(self) -> dict:
        self.task = asyncio.create_task(self.asgi_app(self._scope(), self._receive, self._send))
        return await asyncio.wait_for(self.outgoing.get(), timeout=2)

    async def receive_json(self, *, timeout: float = 2) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("timed out waiting for WebSocket output")
            event = await asyncio.wait_for(self.outgoing.get(), timeout=remaining)
            if event["type"] == "websocket.send":
                if event.get("text") is not None:
                    return json.loads(event["text"])
                if event.get("bytes") is not None:
                    return json.loads(event["bytes"])
            if event["type"] == "websocket.close":
                return {"type": "closed", "code": event.get("code")}

    async def send_json(self, payload: dict) -> None:
        await self.incoming.put({"type": "websocket.receive", "text": json.dumps(payload)})

    async def disconnect(self) -> None:
        await self.incoming.put({"type": "websocket.disconnect", "code": 1000})
        if self.task is not None:
            await asyncio.wait_for(self.task, timeout=2)


async def verify_websocket_and_http_ack(sessions, token: str, device_id: str) -> None:
    missing_auth_socket = InProcessWebSocket(app, token=None)
    denied = await missing_auth_socket.connect()
    require(
        denied.get("type") == "websocket.close" and denied.get("code") == 1008,
        "WebSocket accepted a connection without a bearer token",
    )
    if missing_auth_socket.task is not None:
        await asyncio.wait_for(missing_auth_socket.task, timeout=2)
    print("WebSocket rejects a missing bearer token: PASS")

    socket = InProcessWebSocket(app, token=token)
    accepted = await socket.connect()
    require(accepted["type"] == "websocket.accept", "Authenticated WebSocket was not accepted")

    command_id = "task038-command-lock"
    next_command_id = "task038-command-next"
    invalid_command_id = "task038-command-unsafe"
    sent_at = time.monotonic()
    with sessions() as session:
        device = session.get(Device, device_id)
        session.add_all(
            [
                Command(
                    id=command_id,
                    child_id=device.child_id,
                    device_id=device.id,
                    command_type="lock",
                    payload={},
                    status="pending",
                    created_at=datetime.now(timezone.utc),
                    expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
                ),
                Command(
                    id=next_command_id,
                    child_id=device.child_id,
                    device_id=device.id,
                    command_type="add_time_15m",
                    payload={},
                    status="pending",
                    created_at=datetime.now(timezone.utc),
                    expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
                ),
                Command(
                    id=invalid_command_id,
                    child_id=device.child_id,
                    device_id=device.id,
                    command_type="unlock",
                    payload={"shell": "not-allowed"},
                    status="pending",
                    created_at=datetime.now(timezone.utc),
                    expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
                ),
            ]
        )
        session.commit()

    try:
        command_message = await socket.receive_json(timeout=5)
    except TimeoutError as exc:
        raise RuntimeError("Command delivery exceeded the five-second target") from exc
    delivery_latency = time.monotonic() - sent_at
    require(command_message.get("type") == "command", "WebSocket did not send a command frame")
    require(command_message.get("command_id") == command_id, "Wrong command was delivered")
    require(command_message.get("command_type") == "lock", "Wrong command type was delivered")
    require(command_message.get("payload") == {}, "Unexpected command payload was delivered")
    require(delivery_latency < 5, "Command delivery exceeded the five-second target")
    print("Queued emergency command delivered to the authenticated device in under five seconds: PASS")

    await socket.send_json({"command_id": command_id, "status": "received"})
    received_ack = await socket.receive_json(timeout=2)
    require(received_ack.get("type") == "acknowledged", "Received acknowledgement was not returned")
    require(received_ack.get("status") == "received", "Received acknowledgement state mismatch")
    await socket.send_json({"command_id": command_id, "status": "applied"})
    applied_ack = await socket.receive_json(timeout=2)
    require(applied_ack.get("status") == "applied", "Applied acknowledgement state mismatch")
    print("WebSocket received/applied acknowledgement lifecycle: PASS")
    next_frame = await socket.receive_json(timeout=2)
    require(next_frame.get("command_id") == next_command_id, "A queued command was lost")
    await socket.send_json({"command_id": next_command_id, "status": "received"})
    require((await socket.receive_json()).get("status") == "received", "Second delivery has no received ACK")
    await socket.disconnect()

    retried = InProcessWebSocket(app, token=token)
    require((await retried.connect()).get("type") == "websocket.accept", "Reconnect was rejected")
    require((await retried.receive_json()).get("command_id") == next_command_id, "Unfinished command was not redelivered")
    for status in ("received", "applied"):
        await retried.send_json({"command_id": next_command_id, "status": status})
        require((await retried.receive_json()).get("status") == status, "Reconnect command ACK mismatch")
    await retried.disconnect()
    print("Two queued commands are serialized; unfinished command is redelivered on reconnect: PASS")

    with sessions() as session:
        command = session.get(Command, command_id)
        unsafe_command = session.get(Command, invalid_command_id)
        require(command.status == "applied", "Applied status was not persisted")
        require(session.get(Command, next_command_id).status == "applied", "Reconnect result was not persisted")
        require(unsafe_command.status == "failed", "Unsafe payload was not quarantined")
        print("Command result is durable and unsafe payload is never delivered: PASS")

    http_command_id = "task038-command-http-ack"
    with sessions() as session:
        device = session.get(Device, device_id)
        session.add(
            Command(
                id=http_command_id,
                child_id=device.child_id,
                device_id=device.id,
                command_type="add_time_15m",
                payload={},
                status="pending",
                created_at=datetime.now(timezone.utc),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            )
        )
        session.commit()
        first_ack = acknowledge_command_http(
            http_command_id,
            payload=CommandAckRequest(status="received"),
            authorization=f"Bearer {token}",
            db=session,
        )
        require(isinstance(first_ack, Response) and first_ack.status_code == 204, "HTTP received ack failed")
        final_ack = acknowledge_command_http(
            http_command_id,
            payload=CommandAckRequest(status="applied"),
            authorization=f"Bearer {token}",
            db=session,
        )
        require(isinstance(final_ack, Response) and final_ack.status_code == 204, "HTTP applied ack failed")
    print("HTTP acknowledgement fallback returns 204 and persists command outcome: PASS")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task038-") as temp:
        engine, sessions = create_store(Path(temp) / "task038.sqlite3")
        signing_key = b"c" * 32
        previous_key = os.environ.get(DEVICE_TOKEN_SIGNING_KEY_ENV)
        os.environ[DEVICE_TOKEN_SIGNING_KEY_ENV] = base64.b64encode(signing_key).decode("ascii")
        previous_override = app.dependency_overrides.get(get_db)

        def override_get_db():
            session = sessions()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        try:
            with sessions() as session:
                parent = Parent(
                    id="task038-parent",
                    email_lookup_hash=hashlib.sha256(b"task038-parent").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"p" * 12,
                    email_key_id="task038-test",
                    password_hash="synthetic-password-hash",
                )
                child = Child(
                    id="task038-child",
                    parent_id=parent.id,
                    display_name_ciphertext=b"synthetic-name",
                    display_name_nonce=b"c" * 12,
                    display_name_key_id="task038-test",
                )
                device = Device(
                    id="task038-device",
                    child_id=child.id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"s" * 32,
                    enrolled_at=datetime.now(timezone.utc),
                )
                session.add_all([parent, child, device])
                session.flush()
                tokens = issue_device_tokens(session, device.id, signing_key)
                session.commit()

            asyncio.run(verify_websocket_and_http_ack(sessions, tokens.access_token, device.id))

            with sessions() as session:
                require(
                    pending_commands_for_device(session, device_id=device.id) == [],
                    "Completed commands appeared in the delivery queue",
                )
                session.rollback()
        finally:
            if previous_override is None:
                app.dependency_overrides.pop(get_db, None)
            else:
                app.dependency_overrides[get_db] = previous_override
            if previous_key is None:
                os.environ.pop(DEVICE_TOKEN_SIGNING_KEY_ENV, None)
            else:
                os.environ[DEVICE_TOKEN_SIGNING_KEY_ENV] = previous_key
            engine.dispose()

    print("TASK-038 command-channel verification: PASS (temporary database removed; token not printed)")


if __name__ == "__main__":
    main()
