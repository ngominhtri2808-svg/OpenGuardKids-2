"""Check F3-01 event payload validation with synthetic examples only."""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from pydantic import ValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.schemas.events import UsageEventPayload  # noqa: E402
from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent, UsageEvent  # noqa: E402
from app.services.event_ingestion import persist_usage_event  # noqa: E402


EXPECTED_FIELDS = {
    "ts",
    "device_id",
    "child_id",
    "type",
    "subject",
    "duration_sec",
    "policy_id",
}


def sample(**changes: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "device_id": "device-demo-01",
        "child_id": "child-demo-01",
        "type": "domain_query",
        "subject": "example.com",
        "duration_sec": 0,
        "policy_id": "policy-demo-01",
    }
    payload.update(changes)
    return payload


def must_reject(label: str, payload: dict[str, object]) -> None:
    try:
        UsageEventPayload.model_validate(payload)
    except ValidationError:
        print(f"{label}: PASS (rejected)")
    else:
        raise RuntimeError(f"{label}: expected invalid payload to be rejected")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="ogk-task009-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task009-check.db")
        try:
            with sessions.begin() as session:
                parent = Parent(
                    email_lookup_hash=b"p" * 32,
                    email_ciphertext=b"synthetic-parent-ciphertext",
                    email_nonce=b"p" * 12,
                    email_key_id="test-key",
                    password_hash="synthetic-not-a-real-password-hash",
                )
                child = Child(
                    parent=parent,
                    display_name_ciphertext=b"synthetic-child-ciphertext",
                    display_name_nonce=b"c" * 12,
                    display_name_key_id="test-key",
                )
                device = Device(
                    child=child,
                    fingerprint_minimal={"os_family": "Windows", "agent_version": "synthetic"},
                    device_secret_hash=b"d" * 32,
                    refresh_token_hash=b"r" * 32,
                )
                session.add_all([parent, child, device])
                session.flush()

                valid_payload = sample(
                    device_id=device.id,
                    child_id=child.id,
                    policy_id=None,
                )
                validated = UsageEventPayload.model_validate(valid_payload)
                if set(validated.model_dump()) != EXPECTED_FIELDS:
                    raise RuntimeError("Validated event does not contain exactly seven fields")

                def synthetic_encoder(_subject: str) -> tuple[bytes, bytes, str]:
                    return b"synthetic-ciphertext", b"n" * 12, "test-key"

                persist_usage_event(
                    session,
                    valid_payload,
                    encode_subject=synthetic_encoder,
                )

            print("Seven-field domain event: PASS (persisted one synthetic row)")

            with sessions() as session:
                rows_before = len(session.scalars(select(UsageEvent.id)).all())
            must_reject(
                "Extra URL field",
                {**valid_payload, "url": "https://example.com/page?q=private"},
            )
            must_reject(
                "Full URL in subject",
                {**valid_payload, "subject": "https://example.com/path?q=x"},
            )
            must_reject(
                "Subdomain instead of canonical domain",
                {**valid_payload, "subject": "news.example.com"},
            )
            must_reject(
                "Subdomain under .edu.vn",
                {**valid_payload, "subject": "portal.school.edu.vn"},
            )
            must_reject("Unapproved event type", {**valid_payload, "type": "screenshot"})
            must_reject("Naive timestamp", {**valid_payload, "ts": "2026-12-03T12:00:00"})
            must_reject("Negative duration", {**valid_payload, "duration_sec": -1})
            must_reject("Float duration", {**valid_payload, "duration_sec": 1.5})

            # Also exercise the persistence boundary: malformed data must fail
            # before an event row is added to the open transaction.
            with sessions.begin() as session:
                try:
                    persist_usage_event(
                        session,
                        {**valid_payload, "url": "https://example.com/private"},
                        encode_subject=synthetic_encoder,
                    )
                except ValidationError:
                    pass
                else:
                    raise RuntimeError("Persistence boundary accepted an extra field")
                pending_rows = len(session.scalars(select(UsageEvent.id)).all())
                if pending_rows != rows_before:
                    raise RuntimeError("Invalid event changed the database row count")

            with sessions() as session:
                rows_after = len(session.scalars(select(UsageEvent.id)).all())
            if rows_after != rows_before:
                raise RuntimeError("Invalid event was persisted")
            print("Invalid payload persistence: PASS (row count unchanged)")

            app_event = UsageEventPayload.model_validate(
                {**valid_payload, "type": "app_start", "subject": "Microsoft Edge"}
            )
            if app_event.subject != "Microsoft Edge":
                raise RuntimeError("Application subject was changed unexpectedly")
            print("Application-name subject: PASS")

            vietnamese_domain = UsageEventPayload.model_validate(
                {**valid_payload, "subject": "school.edu.vn"}
            )
            if vietnamese_domain.subject != "school.edu.vn":
                raise RuntimeError("Canonical .edu.vn domain was changed unexpectedly")
            print("Multi-label public-suffix domain: PASS")
            print("Temporary database: removed automatically")
            print("TASK-009 event schema verification: PASS")
            return 0
        finally:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
