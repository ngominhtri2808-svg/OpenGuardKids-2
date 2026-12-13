"""Lab-only parent operator for the dashboard actions added on 12/12/2026.

Runs on the host with the Windows account that owns the profile's DPAPI keys and
calls the real parent route functions (same validation, audit and command queue
as the dashboard buttons) against the synthetic lab database. No password,
session token or pairing code is typed or printed.

    python scripts/lab_parent_ui.py --profile vm-acceptance-... status
    python scripts/lab_parent_ui.py --profile vm-acceptance-... domains
    python scripts/lab_parent_ui.py --profile vm-acceptance-... lock | unlock
    python scripts/lab_parent_ui.py --profile vm-acceptance-... rename "Máy học của bé"
    python scripts/lab_parent_ui.py --profile vm-acceptance-... schedule-preset after-school --backup FILE
    python scripts/lab_parent_ui.py --profile vm-acceptance-... schedule-restore FILE
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import win32crypt
from sqlalchemy import select
from starlette.requests import Request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.database import create_store  # noqa: E402
from app.models import Child, ChildExitCode, Command, Device, DeviceHeartbeat, Policy  # noqa: E402
from app.routes import exit_codes as exit_routes  # noqa: E402
from app.routes import parent_policies as routes  # noqa: E402
from app.schemas.schedule import WeeklySchedule  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.parent_overview import device_names  # noqa: E402
from app.security.data_cipher import EncryptedValue  # noqa: E402
from app.services.usage_reports import build_top_domains_report  # noqa: E402
from app.services.policies import decode_policy_payload  # noqa: E402

ORIGIN_HOST = "172.30.80.1:18444"


def _config(profile: str) -> dict[str, str]:
    protected = ROOT / ".local-certs" / profile / "backend-keys.dpapi"
    description, plaintext = win32crypt.CryptUnprotectData(protected.read_bytes(), None, None, None, 1)
    if description != profile:
        raise SystemExit("protected keys belong to another lab profile")
    return json.loads(plaintext)


def _request(method: str, path: str) -> Request:
    return Request({
        "type": "http", "method": method, "scheme": "https", "path": path, "query_string": b"",
        "server": ("172.30.80.1", 18444), "client": ("172.30.80.1", 50000), "root_path": "",
        "headers": [(b"host", ORIGIN_HOST.encode()), (b"origin", f"https://{ORIGIN_HOST}".encode())],
    })


def _preset(name: str) -> list[list[bool]]:
    ranges = {"after-school": (17, 21), "daytime": (8, 21), "all": (0, 24), "none": (0, 0)}
    start, end = ranges[name]
    return [[start * 2 <= slot < end * 2 for slot in range(48)] for _ in range(7)]


def _current_days(db, cipher: DataCipher, child_id: str) -> list[list[bool]] | None:
    latest = db.scalar(select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1))
    if latest is None:
        return None
    payload = decode_policy_payload(latest, data_cipher=cipher)
    schedule = payload.get("weekly_schedule")
    return schedule.get("days") if isinstance(schedule, dict) else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status")
    sub.add_parser("lock")
    sub.add_parser("unlock")
    sub.add_parser("domains")
    set_code = sub.add_parser("exit-code-set")
    set_code.add_argument("code_file", type=Path, help="file holding a synthetic test code; never printed")
    sub.add_parser("exit-code-remove")
    rename = sub.add_parser("rename")
    rename.add_argument("name")
    preset = sub.add_parser("schedule-preset")
    preset.add_argument("preset", choices=["after-school", "daytime", "all", "none"])
    preset.add_argument("--backup", type=Path, required=True)
    restore = sub.add_parser("schedule-restore")
    restore.add_argument("backup", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"vm-acceptance-\d{8}-\d{6}", args.profile):
        parser.error("invalid acceptance profile name")

    os.environ.update(_config(args.profile))
    cipher = DataCipher.from_environment()
    engine, sessions = create_store(ROOT / "data" / args.profile / "lab.sqlite3")
    try:
        with sessions() as db:
            devices = db.scalars(select(Device).where(Device.revoked_at.is_(None))).all()
            if not devices:
                raise SystemExit("no active lab device")
            device = max(devices, key=lambda item: (item.last_seen_at is not None, item.last_seen_at or item.enrolled_at))
            child = db.get(Child, device.child_id)
            parent = SimpleNamespace(parent_id=child.parent_id)
            base = f"/parent/children/{child.id}"
            if args.action in {"lock", "unlock"}:
                result = routes.set_manual_lock(child.id, args.action, _request("POST", f"{base}/manual-lock/{args.action}"), parent, db)
                print(args.action, json.dumps(result, ensure_ascii=False))
            elif args.action == "domains":
                report = build_top_domains_report(db, child.id, decode_subject=lambda c, n, k: cipher.decrypt_text(
                    EncryptedValue(c, n, k), purpose="usage_events.subject"))
                print("domains", json.dumps(report["domains"], ensure_ascii=False, default=str), "total", report["total_queries"])
            elif args.action == "exit-code-set":
                code = args.code_file.read_text(encoding="ascii").strip()
                print("exit code", json.dumps(exit_routes.set_exit_code(child.id, {"code": code}, _request("PUT", f"{base}/exit-code"), parent, db)))
            elif args.action == "exit-code-remove":
                print("exit code", json.dumps(exit_routes.remove_exit_code(child.id, _request("DELETE", f"{base}/exit-code"), parent, db)))
            elif args.action == "rename":
                result = routes.rename_device(device.id, {"name": args.name}, _request("PUT", f"/parent/devices/{device.id}/name"), parent, db)
                print("renamed", json.dumps(result, ensure_ascii=False))
            elif args.action == "schedule-preset":
                current = _current_days(db, cipher, child.id)
                args.backup.write_text(json.dumps({"child_id": child.id, "days": current}), encoding="utf-8")
                result = routes.put_child_schedule(child.id, WeeklySchedule(days=_preset(args.preset)), _request("PUT", f"{base}/schedule"), parent, db)
                print("schedule", args.preset, "version", result.policy_version, "backup", args.backup.name)
            elif args.action == "schedule-restore":
                saved = json.loads(args.backup.read_text(encoding="utf-8"))
                if saved["child_id"] != child.id:
                    raise SystemExit("backup belongs to another child")
                days = saved["days"] or [[True] * 48 for _ in range(7)]
                result = routes.put_child_schedule(child.id, WeeklySchedule(days=days), _request("PUT", f"{base}/schedule"), parent, db)
                print("schedule restored, version", result.policy_version)

        with sessions() as db:
            device = db.get(Device, device.id)
            name = device_names(db, cipher, [device]).get(device.id)
            print(f"device {device.id[:8]} name={name!r} child={child.id[:8]} active_devices={len(devices)}")
            print("exit_code_set", db.get(ChildExitCode, child.id) is not None)
            print("manual_lock", json.dumps(routes._manual_lock_state(db, child.id), ensure_ascii=False))
            for command in db.scalars(
                select(Command).where(Command.device_id == device.id, Command.command_type.in_(("lock", "unlock")))
                .order_by(Command.created_at.desc()).limit(3)
            ):
                print(f"command {command.command_type} status={command.status} created={command.created_at.isoformat()}")
            heartbeat = db.get(DeviceHeartbeat, device.id)
            if heartbeat is not None:
                print(f"heartbeat status={heartbeat.agent_status} used={heartbeat.quota_used_seconds}s "
                      f"policy_v={heartbeat.reported_policy_version} at={heartbeat.received_at.isoformat()}")
            latest = db.scalar(select(Policy).where(Policy.child_id == child.id).order_by(Policy.version.desc()).limit(1))
            if latest is not None:
                days = _current_days(db, cipher, child.id)
                allowed = sum(sum(day) for day in days) / 2 if days else None
                print(f"policy version={latest.version} schedule_allowed_hours_per_week={allowed}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
