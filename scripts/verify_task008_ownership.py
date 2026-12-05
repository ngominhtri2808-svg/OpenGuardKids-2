"""Verify parent -> children -> devices relations using synthetic records only."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, Parent  # noqa: E402
from app.repositories import (  # noqa: E402
    get_child_for_parent,
    list_children_for_parent,
    list_devices_for_parent,
)


def make_parent(number: int) -> Parent:
    return Parent(
        email_lookup_hash=bytes([number]) * 32,
        email_ciphertext=f"dummy-email-{number}".encode(),
        email_nonce=bytes([number]) * 12,
        email_key_id="test-key",
        password_hash="synthetic-not-a-real-password-hash",
    )


def make_child(parent: Parent, number: int) -> Child:
    return Child(
        parent=parent,
        display_name_ciphertext=f"dummy-child-{number}".encode(),
        display_name_nonce=bytes([number]) * 12,
        display_name_key_id="test-key",
    )


def make_device(child: Child, number: int) -> Device:
    return Device(
        child=child,
        fingerprint_minimal={"os_family": "Windows", "agent_version": "synthetic"},
        device_secret_hash=bytes([number]) * 32,
        refresh_token_hash=bytes([number + 10]) * 32,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="ogk-task008-") as temp_dir:
        engine, sessions = create_store(Path(temp_dir) / "task008-check.db")
        try:
            with sessions.begin() as session:
                parent_a = make_parent(1)
                parent_b = make_parent(2)
                child_a1 = make_child(parent_a, 1)
                child_a2 = make_child(parent_a, 2)
                child_b1 = make_child(parent_b, 3)
                session.add_all(
                    [
                        parent_a,
                        parent_b,
                        child_a1,
                        child_a2,
                        child_b1,
                        make_device(child_a1, 1),
                        make_device(child_a1, 2),
                        make_device(child_a2, 3),
                        make_device(child_b1, 4),
                        make_device(child_b1, 5),
                    ]
                )

            with sessions() as session:
                parent_a_id, parent_b_id = parent_a.id, parent_b.id
                child_a1_id, child_b1_id = child_a1.id, child_b1.id

                children_a = list_children_for_parent(session, parent_a_id)
                children_b = list_children_for_parent(session, parent_b_id)
                if len(children_a) != 2 or len(children_b) != 1:
                    raise RuntimeError("Parent/child counts do not match the synthetic fixture")
                if any(child.parent_id != parent_a_id for child in children_a):
                    raise RuntimeError("Parent A query returned a child owned by another parent")
                if any(child.parent_id != parent_b_id for child in children_b):
                    raise RuntimeError("Parent B query returned a child owned by another parent")

                devices_a = list_devices_for_parent(session, parent_a_id)
                devices_b = list_devices_for_parent(session, parent_b_id)
                if len(devices_a) != 3 or len(devices_b) != 2:
                    raise RuntimeError("Parent/device counts do not match the synthetic fixture")
                if any(device.child.parent_id != parent_a_id for device in devices_a):
                    raise RuntimeError("Parent A query returned a device outside its ownership")
                if any(device.child.parent_id != parent_b_id for device in devices_b):
                    raise RuntimeError("Parent B query returned a device outside its ownership")

                if get_child_for_parent(session, parent_a_id, child_b1_id) is not None:
                    raise RuntimeError("Cross-parent child lookup should return no result")
                if get_child_for_parent(session, parent_a_id, child_a1_id) is None:
                    raise RuntimeError("Owner could not retrieve their own child")

                print("Parent/child relation: PASS (2 parents; A has 2 children, B has 1)")
                print("Parent/device ownership: PASS (A sees 3 devices; B sees 2)")
                print("Cross-parent lookup: PASS (foreign child ID returned no result)")

            try:
                with sessions.begin() as session:
                    orphan = Child(
                        parent_id="missing-parent-id",
                        display_name_ciphertext=b"synthetic",
                        display_name_nonce=b"x" * 12,
                        display_name_key_id="test-key",
                    )
                    session.add(orphan)
                    session.flush()
            except IntegrityError:
                print("Foreign-key integrity: PASS (orphan child rejected)")
            else:
                raise RuntimeError("Database accepted a child without a parent")

            with sessions() as session:
                parent_count = len(session.scalars(select(Parent.id)).all())
                child_count = len(session.scalars(select(Child.id)).all())
                device_count = len(session.scalars(select(Device.id)).all())
            if (parent_count, child_count, device_count) != (2, 3, 5):
                raise RuntimeError("Unexpected records remained after the rejected orphan insert")

            print("Fixture isolation: PASS (2 parents, 3 children, 5 devices; synthetic only)")
            print("Database: temporary synthetic file; removed automatically")
            print("TASK-008 ownership verification: PASS")
            return 0
        finally:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
