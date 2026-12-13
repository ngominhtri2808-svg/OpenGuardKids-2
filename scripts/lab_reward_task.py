"""Lab-only parent operator for TASK-081 reward tasks on a VM acceptance profile.

Runs on the host with the same Windows account that owns the profile's DPAPI keys.
It uses the server service layer (same rules as the parent portal routes) on the
synthetic lab database, so no password is typed into any form.

    python scripts/lab_reward_task.py --profile vm-acceptance-... status
    python scripts/lab_reward_task.py --profile vm-acceptance-... create --title "..." --minutes 15
    python scripts/lab_reward_task.py --profile vm-acceptance-... approve TASK_ID
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import win32crypt
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, Device, DeviceHeartbeat, RewardTask  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.reward_tasks import create_reward_task, decide_reward_task, task_view  # noqa: E402


def _config(profile: str) -> dict[str, str]:
    protected = ROOT / ".local-certs" / profile / "backend-keys.dpapi"
    description, plaintext = win32crypt.CryptUnprotectData(protected.read_bytes(), None, None, None, 1)
    if description != profile:
        raise SystemExit("protected keys belong to another lab profile")
    return json.loads(plaintext)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status")
    create = sub.add_parser("create")
    create.add_argument("--title", required=True)
    create.add_argument("--minutes", type=int, default=15)
    approve = sub.add_parser("approve")
    approve.add_argument("task_id")
    reject = sub.add_parser("reject")
    reject.add_argument("task_id")
    args = parser.parse_args()
    if not re.fullmatch(r"vm-acceptance-\d{8}-\d{6}", args.profile):
        parser.error("invalid acceptance profile name")

    cipher = DataCipher.from_environment(_config(args.profile))
    engine, sessions = create_store(ROOT / "data" / args.profile / "lab.sqlite3")
    try:
        with sessions() as db:
            devices = db.scalars(select(Device).where(Device.revoked_at.is_(None))).all()
            if not devices:
                raise SystemExit("no active lab device")
            # Use the device that reported most recently (the VM agent under test).
            device = max(devices, key=lambda item: (item.last_seen_at is not None, item.last_seen_at or item.enrolled_at))
            print(f"device {device.id} child {device.child_id} last_seen={device.last_seen_at} active_devices={len(devices)}")
            child = db.get(Child, device.child_id)
            if args.action == "create":
                task = create_reward_task(
                    db, parent_id=child.parent_id, child_id=child.id,
                    title=args.title, reward_minutes=args.minutes, cipher=cipher,
                )
                db.commit()
                print("created", json.dumps(task_view(task, cipher), default=str, ensure_ascii=False))
            elif args.action in {"approve", "reject"}:
                decision = "approved" if args.action == "approve" else "rejected"
                task = decide_reward_task(
                    db, task_id=args.task_id, parent_id=child.parent_id, child_id=child.id, decision=decision,
                )
                db.commit()
                print(decision, json.dumps(task_view(task, cipher), default=str, ensure_ascii=False))
            heartbeat = db.get(DeviceHeartbeat, device.id)
            if heartbeat is not None:
                print(
                    f"heartbeat status={heartbeat.agent_status} used={heartbeat.quota_used_seconds}s "
                    f"policy_v={heartbeat.reported_policy_version} at={heartbeat.received_at.isoformat()}"
                )
            for task in db.scalars(
                select(RewardTask).where(RewardTask.child_id == child.id).order_by(RewardTask.created_at.desc()).limit(5)
            ):
                view = task_view(task, cipher)
                print(f"task {view['id']} status={view['status']} minutes={view['reward_minutes']} title={view['title']!r}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
