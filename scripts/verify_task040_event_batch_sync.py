"""Verify durable outbox retry and server-side event-batch idempotency."""

from __future__ import annotations

import base64
import hashlib
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import DEVICE_TOKEN_SIGNING_KEY_ENV  # noqa: E402
from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.event_sync import EventSyncError, synchronize_pending_events  # noqa: E402
from app.models import Child, Device, EventBatchKey, Parent, UsageEvent  # noqa: E402
from app.routes.events import post_event_batch  # noqa: E402
from app.schemas.event_batches import EventBatchRequest  # noqa: E402
from app.security.data_cipher import DataCipher, EncryptedValue  # noqa: E402
from app.security.device_tokens import issue_device_tokens  # noqa: E402


DATA_KEY_ENV = "OPENGUARD_DATA_KEY_B64"
DATA_KEY_ID_ENV = "OPENGUARD_DATA_KEY_ID"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sample_events(device_id: str, child_id: str) -> list[dict[str, object]]:
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return [
        {
            "ts": timestamp,
            "device_id": device_id,
            "child_id": child_id,
            "type": "app_start",
            "subject": "Math App",
            "duration_sec": None,
            "policy_id": None,
        },
        {
            "ts": timestamp,
            "device_id": device_id,
            "child_id": child_id,
            "type": "app_stop",
            "subject": "Math App",
            "duration_sec": 75,
            "policy_id": None,
        },
    ]


def main() -> None:
    device_id = "task040-device"
    child_id = "task040-child"
    parent_id = "task040-parent"
    signing_key = b"t" * 32
    data_key = b"e" * 32
    key_id = "task040-test-key"
    environment_values = {
        DEVICE_TOKEN_SIGNING_KEY_ENV: base64.b64encode(signing_key).decode("ascii"),
        DATA_KEY_ENV: base64.b64encode(data_key).decode("ascii"),
        DATA_KEY_ID_ENV: key_id,
    }
    previous_environment = {name: os.environ.get(name) for name in environment_values}

    with tempfile.TemporaryDirectory(prefix="ogk-task040-") as temp:
        root = Path(temp)
        engine, sessions = create_store(root / "server.sqlite3")
        local_store = LocalStateStore(root / "agent-state.sqlite3")
        try:
            os.environ.update(environment_values)
            with sessions() as session:
                parent = Parent(
                    id=parent_id,
                    email_lookup_hash=hashlib.sha256(parent_id.encode("ascii")).digest(),
                    email_ciphertext=b"synthetic-email",
                    email_nonce=b"p" * 12,
                    email_key_id=key_id,
                    password_hash="synthetic-password-hash",
                )
                child = Child(
                    id=child_id,
                    parent_id=parent_id,
                    display_name_ciphertext=b"synthetic-name",
                    display_name_nonce=b"c" * 12,
                    display_name_key_id=key_id,
                )
                device = Device(
                    id=device_id,
                    child_id=child_id,
                    fingerprint_minimal={"platform": "windows", "agent_version": "test"},
                    device_secret_hash=b"s" * 32,
                    enrolled_at=datetime.now(timezone.utc),
                )
                session.add_all([parent, child, device])
                session.flush()
                tokens = issue_device_tokens(session, device_id, signing_key)
                session.commit()

            for event in sample_events(device_id, child_id):
                local_store.enqueue_event(event)
            original_batch = local_store.pending_events()
            authorization = HTTPAuthorizationCredentials(
                scheme="Bearer",
                credentials=tokens.access_token,
            )
            attempts = 0
            submitted_keys: list[str] = []

            def send_batch(events: list[dict[str, object]], idempotency_key: str):
                nonlocal attempts
                attempts += 1
                submitted_keys.append(idempotency_key)
                payload = EventBatchRequest(events=events)
                with sessions() as session:
                    response = post_event_batch(
                        payload=payload,
                        idempotency_key=idempotency_key,
                        credentials=authorization,
                        db=session,
                    )
                # Model the server committing successfully while its response is lost.
                if attempts == 1:
                    raise ConnectionError("simulated lost acknowledgement")
                return response

            try:
                synchronize_pending_events(local_store, send_batch)
            except ConnectionError:
                pass
            else:
                raise RuntimeError("Lost server acknowledgement was not simulated")

            queued_after_lost_ack = local_store.pending_events()
            require(len(queued_after_lost_ack) == 2, "Local outbox deleted events before acknowledgement")
            try:
                synchronize_pending_events(
                    local_store,
                    lambda _events, _key: {"accepted": 1, "duplicates": 0, "rejected": []},
                )
            except EventSyncError:
                pass
            else:
                raise RuntimeError("Partial acknowledgement incorrectly drained the local outbox")
            require(len(local_store.pending_events()) == 2, "Partial acknowledgement removed queued events")
            with sessions() as session:
                accepted_after_first = session.scalar(select(func.count()).select_from(UsageEvent))
                require(accepted_after_first == 2, "Server did not accept the first event batch")
            print("Lost acknowledgement leaves the local batch queued for retry: PASS")

            result = synchronize_pending_events(local_store, send_batch)
            require(result.submitted == 2 and result.accepted == 0 and result.duplicates == 2,
                    "Retry was not acknowledged as an exact duplicate batch")
            require(result.removed_from_outbox == 2, "Acknowledged retry did not drain the local outbox")
            require(len(submitted_keys) == 2 and submitted_keys[0] == submitted_keys[1],
                    "Retry did not reuse a stable idempotency key")
            require(local_store.pending_events() == [], "Local outbox was not empty after acknowledged retry")
            print("Exact retry reuses its idempotency key and safely drains the local outbox: PASS")

            with sessions() as session:
                event_count = session.scalar(select(func.count()).select_from(UsageEvent))
                duration_total = session.scalar(select(func.sum(UsageEvent.duration_sec)))
                key_count = session.scalar(select(func.count()).select_from(EventBatchKey))
                subject = session.scalar(select(UsageEvent).order_by(UsageEvent.id).limit(1))
                require(event_count == 2, "Exact retry duplicated persisted event rows")
                require(duration_total == 75, "Exact retry duplicated event duration")
                require(key_count == 1, "Idempotency record was not stored exactly once")
                require(subject.subject_ciphertext != b"Math App", "Event subject was not encrypted at rest")
                require(
                    DataCipher(data_key, key_id).decrypt_text(
                        EncryptedValue(
                            subject.subject_ciphertext,
                            subject.subject_nonce,
                            subject.subject_key_id,
                        ),
                        purpose="usage_events.subject",
                    ) == "Math App",
                    "Event subject could not be decrypted",
                )

            changed_events = [item["payload"] for item in original_batch]
            changed_events[0] = {**changed_events[0], "subject": "Different App"}
            conflict = False
            with sessions() as session:
                try:
                    post_event_batch(
                        payload=EventBatchRequest(events=changed_events),
                        idempotency_key=submitted_keys[0],
                        credentials=authorization,
                        db=session,
                    )
                except HTTPException as exc:
                    conflict = exc.status_code == 409
            require(conflict, "Changed batch body was accepted under an existing idempotency key")
            with sessions() as session:
                require(
                    session.scalar(select(func.count()).select_from(UsageEvent)) == 2,
                    "Conflicting retry changed persisted event rows",
                )
            print("Reusing a key for a changed payload is rejected without duplicate writes: PASS")
        finally:
            engine.dispose()
            for name, previous in previous_environment.items():
                if previous is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = previous

    print("TASK-040 event-batch verification: PASS (temporary databases removed; tokens not printed)")


if __name__ == "__main__":
    main()
