"""Verify signed policy download, freshness checks, and safe local application."""

from __future__ import annotations

import base64
import hashlib
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import (  # noqa: E402
    DEVICE_TOKEN_SIGNING_KEY_ENV,
    POLICY_SIGNING_KEY_ID_ENV,
    POLICY_SIGNING_PRIVATE_KEY_ENV,
)
from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import Child, Device, Parent, Policy  # noqa: E402
from app.policy_sync import (  # noqa: E402
    PolicySyncError,
    apply_downloaded_policy,
    synchronize_policy_once,
)
from app.routes.policies import download_policy  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.security.device_tokens import issue_device_tokens  # noqa: E402
from app.services.policies import save_policy_version  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def must_raise_policy_sync_error(label: str, callback) -> None:
    try:
        callback()
    except PolicySyncError:
        print(f"{label}: PASS")
    else:
        raise RuntimeError(f"{label} was accepted")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task037-") as temp:
        root = Path(temp)
        engine, sessions = create_store(root / "server.sqlite3")
        local_store = LocalStateStore(root / "agent" / "agent-state.sqlite3")
        local_store.initialize_demo_policy()

        device_key = b"d" * 32
        data_key = b"p" * 32
        data_key_id = "task037-encryption"
        signing_key_id = "task037-signing"
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        raw_private_key = private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption(),
        )
        test_environment = {
            DEVICE_TOKEN_SIGNING_KEY_ENV: base64.b64encode(device_key).decode("ascii"),
            "OPENGUARD_DATA_KEY_B64": base64.b64encode(data_key).decode("ascii"),
            "OPENGUARD_DATA_KEY_ID": data_key_id,
            POLICY_SIGNING_PRIVATE_KEY_ENV: base64.b64encode(raw_private_key).decode("ascii"),
            POLICY_SIGNING_KEY_ID_ENV: signing_key_id,
        }
        previous_environment = {name: os.environ.get(name) for name in test_environment}
        os.environ.update(test_environment)

        parent_id = "task037-parent"
        child_id = "task037-child"
        device_id = "task037-device"
        now = datetime.now(timezone.utc).replace(microsecond=0)
        payload = {
            "mode": "remote-demo",
            "remaining_seconds": 2700,
            "daily_minutes": 45,
        }
        try:
            with sessions() as session:
                parent = Parent(
                    id=parent_id,
                    email_lookup_hash=hashlib.sha256(b"task037-parent").digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"p" * 12,
                    email_key_id=data_key_id,
                    password_hash="synthetic-password-hash",
                )
                child = Child(
                    id=child_id,
                    parent_id=parent_id,
                    display_name_ciphertext=b"synthetic-name",
                    display_name_nonce=b"c" * 12,
                    display_name_key_id=data_key_id,
                )
                device = Device(
                    id=device_id,
                    child_id=child_id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"s" * 32,
                    enrolled_at=now,
                )
                session.add_all([parent, child, device])
                session.flush()
                cipher = DataCipher(data_key, data_key_id)
                policy = save_policy_version(
                    session,
                    parent_id=parent_id,
                    child_id=child_id,
                    payload=payload,
                    data_cipher=cipher,
                    signing_key=private_key,
                    signing_key_id=signing_key_id,
                    now=now,
                    expires_at=now + timedelta(hours=1),
                )
                tokens = issue_device_tokens(session, device_id, device_key, now=now)
                session.commit()

                credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=tokens.access_token)
                request_versions: list[int | None] = []
                last_response = None

                def fetch_policy(known_version: int | None):
                    nonlocal last_response
                    request_versions.append(known_version)
                    result = download_policy(
                        known_version=known_version,
                        credentials=credentials,
                        db=session,
                    )
                    if isinstance(result, Response):
                        if result.status_code == 304:
                            return None
                        raise RuntimeError(f"Unexpected HTTP status {result.status_code}")
                    last_response = result
                    return result

                applied_version = synchronize_policy_once(
                    fetch_policy,
                    expected_device_id=device_id,
                    expected_child_id=child_id,
                    trusted_public_keys={signing_key_id: public_key},
                    store=local_store,
                    now=now + timedelta(seconds=1),
                )
                response = last_response
                require(response is not None, "Server did not return a changed policy")
                require(response.policy_version == 1, "Wrong policy version returned")
                require(response.payload == payload, "Returned policy content did not match")
                require(response.device_id == device_id and response.child_id == child_id, "Policy scope mismatch")
                print("Authenticated GET /policy returns the newest signed policy for its device: PASS")
                cached = local_store.latest_policy()
                require(applied_version == 1, "Wrong version applied")
                require(cached is not None and cached["source"] == "remote", "Remote policy did not take precedence")
                require(cached["revision"] == 1 and cached["payload"] == payload, "Remote policy cache mismatch")
                require(request_versions == [None], "Initial fetch should not claim an existing remote version")
                print("Agent verifies signature and applies policy over the demo cache: PASS")

                unchanged_version = synchronize_policy_once(
                    fetch_policy,
                    expected_device_id=device_id,
                    expected_child_id=child_id,
                    trusted_public_keys={signing_key_id: public_key},
                    store=local_store,
                    now=now + timedelta(seconds=2),
                )
                require(unchanged_version == 1, "Unchanged policy cache version changed")
                require(request_versions[-1] == 1, "Agent did not send its known version")
                print("Known current version returns HTTP 304: PASS")

                updated_payload = {
                    **payload,
                    "daily_minutes": 30,
                    "remaining_seconds": 1800,
                }
                updated_policy = save_policy_version(
                    session,
                    parent_id=parent_id,
                    child_id=child_id,
                    payload=updated_payload,
                    data_cipher=cipher,
                    signing_key=private_key,
                    signing_key_id=signing_key_id,
                    now=now,
                    expires_at=now + timedelta(hours=2),
                )
                session.commit()
                update_started = time.monotonic()
                updated_version = synchronize_policy_once(
                    fetch_policy,
                    expected_device_id=device_id,
                    expected_child_id=child_id,
                    trusted_public_keys={signing_key_id: public_key},
                    store=local_store,
                    now=now + timedelta(seconds=6),
                )
                update_elapsed = time.monotonic() - update_started
                response = last_response
                require(updated_version == 2, "New server policy version was not applied")
                require(response is not None and response.policy_version == 2, "Server did not return version 2")
                require(local_store.latest_policy()["payload"] == updated_payload, "New policy was not made effective")
                require(request_versions[-1] == 1, "Agent did not request an update from version 1")
                require(update_elapsed < 60, "In-process policy update exceeded 60 seconds")
                print("Changed server policy is verified and cached within 60 seconds: PASS")

                try:
                    download_policy(known_version=3, credentials=credentials, db=session)
                except HTTPException as exc:
                    require(exc.status_code == 409, "Ahead-of-server version did not return 409")
                else:
                    raise RuntimeError("Server accepted a client version ahead of its latest policy")
                print("Client version ahead of server is rejected (HTTP 409): PASS")

                tampered_content = response.model_copy(
                    update={
                        "payload": {**response.payload, "daily_minutes": 10},
                        "policy_version": response.policy_version + 1,
                    }
                )
                must_raise_policy_sync_error(
                    "Agent rejects modified policy content without replacing its cache",
                    lambda: apply_downloaded_policy(
                        tampered_content,
                        expected_device_id=device_id,
                        expected_child_id=child_id,
                        trusted_public_keys={signing_key_id: public_key},
                        store=local_store,
                        now=now + timedelta(seconds=1),
                    ),
                )
                require(
                    local_store.latest_policy()["payload"] == updated_payload,
                    "Tampering replaced cached policy",
                )

                must_raise_policy_sync_error(
                    "Agent rejects a policy scoped to another device",
                    lambda: apply_downloaded_policy(
                        response,
                        expected_device_id="other-device",
                        expected_child_id=child_id,
                        trusted_public_keys={signing_key_id: public_key},
                        store=local_store,
                        now=now + timedelta(seconds=1),
                    ),
                )
                must_raise_policy_sync_error(
                    "Agent rejects an expired policy",
                    lambda: apply_downloaded_policy(
                        response.model_copy(update={"expires_at": now - timedelta(seconds=1)}),
                        expected_device_id=device_id,
                        expected_child_id=child_id,
                        trusted_public_keys={signing_key_id: public_key},
                        store=local_store,
                        now=now,
                    ),
                )

                updated_policy.signature = b"x" * 64
                session.commit()
                try:
                    download_policy(known_version=None, credentials=credentials, db=session)
                except HTTPException as exc:
                    require(exc.status_code == 503, "Corrupt stored policy did not fail closed")
                else:
                    raise RuntimeError("Server returned policy with a bad stored signature")
                print("Server refuses to deliver a policy with a corrupt stored signature: PASS")

                try:
                    download_policy(known_version=None, credentials=None, db=session)
                except HTTPException as exc:
                    require(exc.status_code == 401, "Missing bearer token did not return 401")
                else:
                    raise RuntimeError("Policy endpoint accepted a missing bearer token")
                print("Missing bearer token rejected (HTTP 401): PASS")
        finally:
            for name, previous in previous_environment.items():
                if previous is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = previous
            engine.dispose()

    print("TASK-037 policy-download verification: PASS (temporary databases removed; secrets not printed)")


if __name__ == "__main__":
    main()
