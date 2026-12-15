"""Verify the 60-second heartbeat contract using isolated synthetic data."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import DEVICE_TOKEN_SIGNING_KEY_ENV  # noqa: E402
from app.database import create_store  # noqa: E402
from app.heartbeat_client import (  # noqa: E402
    HEARTBEAT_INTERVAL_SECONDS,
    heartbeat_delay,
    run_heartbeat_loop,
)
from app.models import Child, Command, Device, DeviceHeartbeat, DeviceWebFilter, Parent, Policy  # noqa: E402
from app.routes.heartbeat import post_heartbeat  # noqa: E402
from app.schemas.heartbeat import HeartbeatRequest  # noqa: E402
from app.security.device_tokens import issue_device_tokens  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def rejected_request(payload: dict[str, object]) -> bool:
    try:
        HeartbeatRequest.model_validate(payload)
    except ValidationError:
        return True
    return False


def main() -> None:
    require(HEARTBEAT_INTERVAL_SECONDS == 60, "Heartbeat interval is not exactly 60 seconds")
    require(heartbeat_delay(next_deadline=60.0, now=0.0) == 60.0, "Initial interval is not 60 seconds")
    require(heartbeat_delay(next_deadline=60.0, now=10.5) == 49.5, "Heartbeat deadline drifted")
    require(heartbeat_delay(next_deadline=60.0, now=61.0) == 0.0, "Missed deadline was not handled")

    sent_count = 0
    stop_event = asyncio.Event()

    async def send_once() -> None:
        nonlocal sent_count
        sent_count += 1
        stop_event.set()

    clock_values = iter((0.0, 0.25))
    asyncio.run(
        run_heartbeat_loop(
            send_once,
            stop_event,
            interval_seconds=HEARTBEAT_INTERVAL_SECONDS,
            monotonic=lambda: next(clock_values),
        )
    )
    require(sent_count == 1, "Heartbeat loop did not send immediately and stop cleanly")
    print("60-second monotonic cadence and immediate first heartbeat: PASS")

    base_payload = {
        "agent_status": "running",
        "quota_used_seconds": 120,
        "policy_version": 1,
    }
    require(rejected_request({**base_payload, "agent_status": "unknown"}), "Unknown status was accepted")
    require(rejected_request({**base_payload, "quota_used_seconds": -1}), "Negative quota was accepted")
    require(rejected_request({**base_payload, "policy_version": -1}), "Negative version was accepted")
    require(rejected_request({**base_payload, "device_id": "client-chosen"}), "Extra device ID was accepted")
    print("Heartbeat schema validates status/quota/version and rejects extra fields: PASS")

    with tempfile.TemporaryDirectory(prefix="ogk-task036-") as temp:
        engine, sessions = create_store(Path(temp) / "task036.sqlite3")
        signing_key = b"t" * 32
        old_value = os.environ.get(DEVICE_TOKEN_SIGNING_KEY_ENV)
        os.environ[DEVICE_TOKEN_SIGNING_KEY_ENV] = base64.b64encode(signing_key).decode("ascii")
        try:
            with sessions() as session:
                now = datetime.now(timezone.utc).replace(microsecond=0)
                parent = Parent(
                    id="task036-parent",
                    email_lookup_hash=hashlib.sha256(b"task036-parent").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"p" * 12,
                    email_key_id="task036-test",
                    password_hash="synthetic-password-hash",
                )
                child = Child(
                    id="task036-child",
                    parent_id=parent.id,
                    display_name_ciphertext=b"synthetic-name",
                    display_name_nonce=b"c" * 12,
                    display_name_key_id="task036-test",
                )
                device = Device(
                    id="task036-device",
                    child_id=child.id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"d" * 32,
                    enrolled_at=now,
                )
                other_device = Device(
                    id="task036-other-device",
                    child_id=child.id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "other-test"},
                    device_secret_hash=b"o" * 32,
                    enrolled_at=now,
                )
                session.add_all([parent, child, device, other_device])
                session.flush()
                session.add_all(
                    [
                        Policy(
                            id=f"task036-policy-{version}",
                            child_id=child.id,
                            version=version,
                            payload_ciphertext=b"synthetic-ciphertext",
                            payload_nonce=b"n" * 12,
                            payload_key_id="task036-test",
                            signature_algorithm="Ed25519",
                            signature_key_id="task036-test",
                            signature=b"synthetic-signature",
                            issued_at=now,
                        )
                        for version in (1, 2)
                    ]
                )
                pending_id = "task036-command-pending"
                expired_id = "task036-command-expired"
                session.add_all(
                    [
                        Command(
                            id=pending_id,
                            child_id=child.id,
                            device_id=device.id,
                            command_type="lock",
                            payload={"reason": "synthetic"},
                            status="pending",
                            created_at=now - timedelta(seconds=5),
                            expires_at=now + timedelta(minutes=5),
                        ),
                        Command(
                            id=expired_id,
                            child_id=child.id,
                            device_id=device.id,
                            command_type="unlock",
                            payload={},
                            status="pending",
                            created_at=now - timedelta(minutes=5),
                            expires_at=now - timedelta(seconds=1),
                        ),
                        Command(
                            id="task036-command-other-device",
                            child_id=child.id,
                            device_id=other_device.id,
                            command_type="add_time_15m",
                            payload={},
                            status="pending",
                            created_at=now - timedelta(seconds=2),
                            expires_at=now + timedelta(minutes=5),
                        ),
                    ]
                )
                tokens = issue_device_tokens(session, device.id, signing_key, now=now)
                session.commit()

                try:
                    post_heartbeat(HeartbeatRequest.model_validate(base_payload), None, session)
                except HTTPException as exc:
                    require(exc.status_code == 401, "Missing bearer token did not return 401")
                else:
                    raise RuntimeError("Heartbeat accepted without bearer token")
                print("Missing bearer token rejected (HTTP 401): PASS")

                invalid_credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid-token")
                try:
                    post_heartbeat(
                        HeartbeatRequest.model_validate(base_payload),
                        invalid_credentials,
                        session,
                    )
                except HTTPException as exc:
                    require(exc.status_code == 401, "Invalid bearer token did not return 401")
                else:
                    raise RuntimeError("Heartbeat accepted an invalid bearer token")
                print("Invalid bearer token rejected (HTTP 401): PASS")

                credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=tokens.access_token)
                response = post_heartbeat(
                    HeartbeatRequest.model_validate(base_payload),
                    credentials,
                    session,
                )
                state = session.get(DeviceHeartbeat, device.id)
                require(state is not None, "Heartbeat state was not persisted")
                require(state.agent_status == "running", "Agent status was not saved")
                require(state.quota_used_seconds == 120, "Quota usage was not saved")
                require(state.reported_policy_version == 1, "Reported policy version was not saved")
                require(device.last_seen_at == response.accepted_at, "Device last-seen timestamp was not updated")
                require(response.current_policy_version == 2, "Server did not return current policy version")
                require(response.policy_update_available, "Policy update was not indicated")
                require(len(response.pending_commands) == 1, "Pending/expired command filtering failed")
                require(response.pending_commands[0].command_id == pending_id, "Wrong pending command was returned")
                print("Authenticated heartbeat status/quota persistence and policy version response: PASS")
                print("Only unexpired commands for the authenticated device are returned: PASS")

                next_payload = HeartbeatRequest(
                    agent_status="degraded",
                    quota_used_seconds=180,
                    policy_version=2,
                )
                second_response = post_heartbeat(next_payload, credentials, session)
                state = session.get(DeviceHeartbeat, device.id)
                require(state.agent_status == "degraded", "Latest heartbeat status did not replace prior status")
                require(state.quota_used_seconds == 180, "Latest quota usage did not replace prior value")
                require(not second_response.policy_update_available, "Current reported policy was marked stale")
                require(len(second_response.pending_commands) == 1, "Unacknowledged command was not redelivered")
                for reported in ("other_account", "on", None):
                    post_heartbeat(next_payload.model_copy(update={"web_filter": reported}), credentials, session)
                    stored = session.get(DeviceWebFilter, device.id)
                    require((stored.state if stored else None) == reported, "Web filter state was not kept up to date")
                require(rejected_request({**base_payload, "web_filter": "MAY\\Phu huynh"}), "Free text accepted as filter state")
                print("Web filter state: latest value only, cleared for agents that report none, no free text: PASS")
                print("Subsequent heartbeat refreshes latest state and repeats unacknowledged command: PASS")
        finally:
            if old_value is None:
                os.environ.pop(DEVICE_TOKEN_SIGNING_KEY_ENV, None)
            else:
                os.environ[DEVICE_TOKEN_SIGNING_KEY_ENV] = old_value
            engine.dispose()

    print("TASK-036 heartbeat verification: PASS (temporary database removed; token not printed)")


if __name__ == "__main__":
    main()
