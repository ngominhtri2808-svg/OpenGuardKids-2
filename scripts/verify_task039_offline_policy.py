"""Verify cached-policy use during outages and refresh after server recovery."""

from __future__ import annotations

import base64
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from app.local_store import LocalStateStore  # noqa: E402
from app.offline_policy import MAX_OFFLINE_SECONDS, offline_policy_status  # noqa: E402
from app.policy_sync import synchronize_policy_once  # noqa: E402
from app.schemas.policies import PolicyDownloadResponse  # noqa: E402
from app.security.policy_integrity import sign_policy  # noqa: E402


DEVICE_ID = "task039-device"
CHILD_ID = "task039-child"
KEY_ID = "task039-key"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def signed_response(
    *,
    private_key: Ed25519PrivateKey,
    version: int,
    issued_at: datetime,
    payload: dict[str, object],
) -> PolicyDownloadResponse:
    policy_id = f"task039-policy-{version}"
    expires_at = issued_at + timedelta(days=30)
    signature = sign_policy(
        policy_id=policy_id,
        child_id=CHILD_ID,
        version=version,
        issued_at=issued_at,
        expires_at=expires_at,
        payload=payload,
        key_id=KEY_ID,
        private_key=private_key,
    )
    return PolicyDownloadResponse.model_validate(
        {
            "policy_id": policy_id,
            "child_id": CHILD_ID,
            "device_id": DEVICE_ID,
            "policy_version": version,
            "issued_at": issued_at,
            "expires_at": expires_at,
            "payload": payload,
            "integrity": {
                "key_id": KEY_ID,
                "algorithm": "Ed25519",
                "signature": base64.b64encode(signature).decode("ascii"),
            },
        }
    )


def main() -> None:
    base_time = datetime.now(timezone.utc).replace(microsecond=0)
    private_key = Ed25519PrivateKey.generate()
    public_keys = {KEY_ID: private_key.public_key()}

    with tempfile.TemporaryDirectory(prefix="ogk-task039-") as temp:
        legacy_path = Path(temp) / "legacy-agent-state.sqlite3"
        legacy = sqlite3.connect(legacy_path)
        legacy.execute(
            """CREATE TABLE remote_policy (
                   singleton INTEGER PRIMARY KEY,
                   server_version INTEGER NOT NULL,
                   policy_id TEXT NOT NULL,
                   child_id TEXT NOT NULL,
                   payload_json TEXT NOT NULL,
                   updated_at TEXT NOT NULL
               )"""
        )
        legacy.execute(
            "INSERT INTO remote_policy VALUES(1, 1, 'legacy-policy', 'legacy-child', '{}', ?)",
            (base_time.isoformat(),),
        )
        legacy.commit()
        legacy.close()
        migrated_store = LocalStateStore(legacy_path)
        migrated_policy = migrated_store.latest_remote_policy()
        require(
            migrated_policy is not None and migrated_policy["verified_at"] == base_time.isoformat(),
            "Existing policy cache did not preserve data and seed its verification time",
        )
        print("Existing policy cache migrates without losing data: PASS")

        store = LocalStateStore(Path(temp) / "agent-state.sqlite3")
        store.initialize_demo_policy()
        initial_payload = {"mode": "remote-demo", "remaining_seconds": 7200, "daily_minutes": 60}
        first_response = signed_response(
            private_key=private_key,
            version=1,
            issued_at=base_time,
            payload=initial_payload,
        )

        def first_fetch(known_version: int | None):
            require(known_version is None, "Initial policy request included a cached server version")
            return first_response

        version = synchronize_policy_once(
            first_fetch,
            expected_device_id=DEVICE_ID,
            expected_child_id=CHILD_ID,
            trusted_public_keys=public_keys,
            store=store,
            now=base_time,
        )
        require(version == 1, "Initial verified policy was not applied")
        print("Verified remote policy replaces demo cache: PASS")

        outage_time = base_time + timedelta(seconds=90)

        def network_failure(_known_version: int | None):
            raise ConnectionError("simulated offline network")

        try:
            synchronize_policy_once(
                network_failure,
                expected_device_id=DEVICE_ID,
                expected_child_id=CHILD_ID,
                trusted_public_keys=public_keys,
                store=store,
                now=outage_time,
            )
        except ConnectionError:
            pass
        else:
            raise RuntimeError("Simulated network failure was swallowed")

        cached = store.latest_policy()
        snapshot = offline_policy_status(store, now=outage_time)
        require(cached is not None and cached["revision"] == 1, "Network failure replaced the cached policy")
        require(snapshot["policy_status"] == "cached_valid", "Fresh cached policy was not retained offline")
        require(snapshot["enforcement_enabled"] is True, "Cached policy was not kept active before expiry")
        require(snapshot["server_connectivity"] == "offline", "Network failure was not reflected in local status")
        require(snapshot["remaining_seconds"] == 7110, "Countdown did not continue while offline")
        print("Network loss retains verified cached policy and continues countdown: PASS")

        unchanged_check = base_time + timedelta(days=1)

        def not_modified(known_version: int | None):
            require(known_version == 1, "Cached policy version was not sent for revalidation")
            return None

        refreshed = synchronize_policy_once(
            not_modified,
            expected_device_id=DEVICE_ID,
            expected_child_id=CHILD_ID,
            trusted_public_keys=public_keys,
            store=store,
            now=unchanged_check,
        )
        require(refreshed == 1, "Unchanged policy version unexpectedly changed")
        require(
            store.server_connectivity()["connectivity"] == "online",
            "Successful 304 revalidation did not clear offline status",
        )
        before_limit = offline_policy_status(
            store,
            now=unchanged_check + timedelta(seconds=MAX_OFFLINE_SECONDS - 1),
        )
        require(before_limit["policy_status"] == "cached_valid", "Policy expired before the seven-day boundary")
        at_limit = offline_policy_status(
            store,
            now=unchanged_check + timedelta(seconds=MAX_OFFLINE_SECONDS),
        )
        require(at_limit["policy_status"] == "limited_fail_open", "Seven-day boundary did not fail open")
        require(at_limit["enforcement_enabled"] is False, "Hard enforcement remained enabled after seven days")
        require(at_limit["safety_exceptions_preserved"] is True, "Safety exceptions were not preserved")
        print("Seven-day boundary applies limited fail-open and preserves safety exceptions: PASS")

        recovered_time = unchanged_check + timedelta(days=2)
        replacement_payload = {"mode": "remote-demo", "remaining_seconds": 5400, "daily_minutes": 45}
        second_response = signed_response(
            private_key=private_key,
            version=2,
            issued_at=recovered_time,
            payload=replacement_payload,
        )

        def recovered_fetch(known_version: int | None):
            require(known_version == 1, "Recovery request did not use the current cached version")
            return second_response

        recovered = synchronize_policy_once(
            recovered_fetch,
            expected_device_id=DEVICE_ID,
            expected_child_id=CHILD_ID,
            trusted_public_keys=public_keys,
            store=store,
            now=recovered_time,
        )
        latest = store.latest_policy()
        require(recovered == 2, "New server policy was not applied after connectivity returned")
        require(latest is not None and latest["payload"] == replacement_payload, "New verified policy did not replace cache")
        print("Connectivity recovery applies the newer signed policy: PASS")

    print("TASK-039 offline-policy verification: PASS (temporary database removed; signing key not printed)")


if __name__ == "__main__":
    main()
