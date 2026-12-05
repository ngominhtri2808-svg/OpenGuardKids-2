"""Verify the TASK-027 authenticated loopback channel in isolation."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_channel import LOOPBACK_HOST, MAX_REQUEST_BYTES, LocalControlChannel
from app.local_store import LocalStateStore


def request(
    url: str,
    token: str | None,
    *,
    payload: dict[str, object] | None = None,
    raw_body: bytes | None = None,
) -> tuple[int, dict[str, object] | bytes]:
    headers = {"Accept": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    else:
        data = raw_body
    req = Request(url, data=data, headers=headers)
    try:
        with urlopen(req, timeout=3) as response:
            body = response.read()
            return response.status, json.loads(body) if body else b""
    except HTTPError as exc:
        body = exc.read()
        try:
            result: dict[str, object] | bytes = json.loads(body)
        except json.JSONDecodeError:
            result = body
        return exc.code, result


def expect_status(actual: int, expected: int, scenario: str) -> None:
    if actual != expected:
        raise RuntimeError(f"{scenario}: expected HTTP {expected}, received {actual}")
    print(f"{scenario}: PASS (HTTP {actual})")


def main() -> None:
    try:
        LocalControlChannel(host="0.0.0.0", auth_token="synthetic-token")
    except ValueError:
        print("Reject non-loopback bind configuration: PASS")
    else:
        raise RuntimeError("Channel accepted a non-loopback bind address")

    with tempfile.TemporaryDirectory(prefix="ogk-task027-") as temp:
        store = LocalStateStore(Path(temp) / "task027.sqlite3")
        store.initialize_demo_policy()
        token = "synthetic-task027-token"
        channel = LocalControlChannel(store, auth_token=token, port=0)
        channel.start()
        try:
            bound_host, bound_port = channel._httpd.server_address[:2]
            if bound_host != LOOPBACK_HOST or bound_port == 0:
                # Port zero requests an ephemeral test port while preserving
                # the loopback interface.
                raise RuntimeError(f"Unexpected local bind address: {bound_host}:{bound_port}")
            base = f"http://{LOOPBACK_HOST}:{bound_port}"

            status, _ = request(f"{base}/v1/status", None)
            expect_status(status, 401, "Missing bearer token")
            status, _ = request(f"{base}/v1/status", "wrong-synthetic-token")
            expect_status(status, 401, "Incorrect bearer token")

            status, result = request(f"{base}/v1/status", token)
            expect_status(status, 200, "Authorized status request")
            if not isinstance(result, dict) or result.get("service") != "running":
                raise RuntimeError("Status response did not identify the local service")

            status, result = request(f"{base}/v1/policy", token)
            expect_status(status, 200, "Authorized policy request")
            if not isinstance(result, dict) or result.get("revision") != 1:
                raise RuntimeError("Policy response did not return the initialized demo policy")

            event = {
                "ts": "2026-12-03T00:00:00Z",
                "device_id": "lab-device",
                "child_id": "lab-child",
                "type": "app_start",
                "subject": "Example App",
                "duration_sec": None,
                "policy_id": "lab-policy",
            }
            status, result = request(f"{base}/v1/events", token, payload=event)
            expect_status(status, 202, "Valid event request")
            if not isinstance(result, dict) or result.get("queued") is not True:
                raise RuntimeError("Valid event was not acknowledged as queued")

            status, _ = request(
                f"{base}/v1/events",
                token,
                payload={**event, "full_url": "https://example.invalid/path"},
            )
            expect_status(status, 400, "Event outside the approved schema")

            oversized_body = b'{"data":"' + b"x" * MAX_REQUEST_BYTES + b'"}'
            status, _ = request(
                f"{base}/v1/events",
                token,
                raw_body=oversized_body,
            )
            expect_status(status, 413, "Oversized request body")
        finally:
            channel.stop()

    print("TASK-027 isolated local-channel verification: PASS")


if __name__ == "__main__":
    main()
