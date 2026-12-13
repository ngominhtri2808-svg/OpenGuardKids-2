"""Lab-only operator for TASK-078 INT-06 (child data deletion) on a VM acceptance profile.

Runs on the host with the Windows account that owns the profile's DPAPI keys and uses
the server service layer on the synthetic lab database (no password typed anywhere).

    setup  --code-file PATH   create a synthetic child, signed quota policy and a one-time
                              pairing code; the code is written only to PATH (not printed)
    delete CHILD_ID           same service call the dashboard "Xóa dữ liệu trẻ" route makes
    status [CHILD_ID]         deletion tickets, server rows for the test child, and a
                              snapshot of every other child (must not change)
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path

import win32crypt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import (  # noqa: E402
    Child, ChildDeletionDevice, ChildDeletionRequest, Device, DeviceHeartbeat, Policy, RewardTask,
)
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.child_data_deletion import device_id_digest, request_child_data_deletion  # noqa: E402
from app.services.pairing_codes import CONSENT_STATEMENT_VERSION, issue_pairing_code  # noqa: E402
from app.services.policies import save_daily_quota_version  # noqa: E402

TEST_NAME = "INT-06 xoa thu (lab)"


def _config(profile: str) -> dict[str, str]:
    protected = ROOT / ".local-certs" / profile / "backend-keys.dpapi"
    description, plaintext = win32crypt.CryptUnprotectData(protected.read_bytes(), None, None, None, 1)
    if description != profile:
        raise SystemExit("protected keys belong to another lab profile")
    return json.loads(plaintext)


def _count(db, model, *where) -> int:
    return int(db.scalar(select(func.count()).select_from(model).where(*where)) or 0)


def _snapshot(db, exclude: str | None) -> dict[str, dict[str, int]]:
    result = {}
    for child in db.scalars(select(Child).order_by(Child.created_at)):
        if child.id == exclude:
            continue
        devices = [d.id for d in db.scalars(select(Device).where(Device.child_id == child.id))]
        result[child.id] = {
            "policies": _count(db, Policy, Policy.child_id == child.id),
            "reward_tasks": _count(db, RewardTask, RewardTask.child_id == child.id),
            "devices": len(devices),
            "active_devices": _count(db, Device, Device.child_id == child.id, Device.revoked_at.is_(None)),
            "heartbeats": _count(db, DeviceHeartbeat, DeviceHeartbeat.device_id.in_(devices)) if devices else 0,
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    setup = sub.add_parser("setup")
    setup.add_argument("--code-file", required=True, type=Path)
    setup.add_argument("--parent-of-device", required=True, help="device id of the main VM enrollment")
    delete = sub.add_parser("delete")
    delete.add_argument("child_id")
    status = sub.add_parser("status")
    status.add_argument("child_id", nargs="?")
    args = parser.parse_args()
    if not re.fullmatch(r"vm-acceptance-\d{8}-\d{6}", args.profile):
        parser.error("invalid acceptance profile name")

    config = _config(args.profile)
    cipher = DataCipher.from_environment(config)
    engine, sessions = create_store(ROOT / "data" / args.profile / "lab.sqlite3")
    try:
        with sessions() as db:
            if args.action == "setup":
                main_device = db.get(Device, args.parent_of_device)
                if main_device is None:
                    raise SystemExit("main device not found")
                parent_id = main_device.child.parent_id
                encrypted = cipher.encrypt_text(TEST_NAME, purpose="children.display_name")
                child = Child(
                    parent_id=parent_id,
                    display_name_ciphertext=encrypted.ciphertext,
                    display_name_nonce=encrypted.nonce,
                    display_name_key_id=encrypted.key_id,
                )
                db.add(child)
                db.flush()
                signer = Ed25519PrivateKey.from_private_bytes(
                    base64.b64decode(config["OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"])
                )
                policy = save_daily_quota_version(
                    db, parent_id=parent_id, child_id=child.id, weekday_minutes=120, weekend_minutes=120,
                    data_cipher=cipher, signing_key=signer, signing_key_id=config["OPENGUARD_POLICY_SIGNING_KEY_ID"],
                )
                issued = issue_pairing_code(
                    db, parent_id=parent_id, child_id=child.id,
                    consent_confirmed=True, consent_statement_version=CONSENT_STATEMENT_VERSION,
                )
                db.commit()
                args.code_file.write_text(issued.code, encoding="ascii")
                print(f"test child {child.id} policy v{policy.version} pairing_code_id {issued.record.id} "
                      f"expires {issued.record.expires_at.isoformat()} (code written to file)")
                print("other children:", json.dumps(_snapshot(db, child.id)))
            elif args.action == "delete":
                child = db.get(Child, args.child_id)
                if child is None:
                    raise SystemExit("child not found")
                progress = request_child_data_deletion(db, parent_id=child.parent_id, child_id=child.id)
                db.commit()
                print(f"deletion {progress.deletion_id} pending_devices={progress.pending_devices} "
                      f"completed={progress.completed}")
            else:
                for req in db.scalars(select(ChildDeletionRequest).order_by(ChildDeletionRequest.created_at)):
                    tickets = db.scalars(select(ChildDeletionDevice).where(ChildDeletionDevice.deletion_id == req.id)).all()
                    print(f"deletion {req.id} child={req.child_id} created={req.created_at} completed={req.completed_at} "
                          f"tickets={[(t.acknowledged_at.isoformat() if t.acknowledged_at else None) for t in tickets]}")
                if args.child_id:
                    child = db.get(Child, args.child_id)
                    devices = db.scalars(select(Device).where(Device.child_id == args.child_id)).all()
                    print(f"test child row={'present' if child else 'absent'}"
                          f"{' name_key=' + child.display_name_key_id if child else ''} "
                          f"devices={[(d.id, bool(d.revoked_at)) for d in devices]} "
                          f"policies={_count(db, Policy, Policy.child_id == args.child_id)}")
                    for device in devices:
                        print(f"  device {device.id} last_seen={device.last_seen_at} "
                              f"digest={device_id_digest(device.id).hex()[:12]}")
                print("other children:", json.dumps(_snapshot(db, args.child_id)))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
