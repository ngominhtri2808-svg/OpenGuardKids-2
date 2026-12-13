"""Drive the managed service through the D1 boundaries with a simulated clock."""

from __future__ import annotations

import argparse
import base64
import json
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent_runtime import AgentRuntime, DeviceEnrollment
from app.daily_quota import record_daily_usage
from app.dns_filter import decide_domain
from app.local_store import LocalStateStore
from app.safety_exceptions import should_block_access
from app.time_warnings import QuotaWarningTracker


def open_runtime(directory: Path, payload: dict, verified_at: datetime) -> AgentRuntime:
    directory.mkdir()
    enrollment = DeviceEnrollment(directory)
    enrollment.write({
        "base_url": "https://localhost", "certificate_pin": "0" * 64,
        "child_id": "synthetic-child", "device_id": "synthetic-device",
    })
    signer = Ed25519PrivateKey.generate()
    enrollment.trust_file.write_text(json.dumps({
        "key_id": "synthetic", "public_key_b64": base64.b64encode(signer.public_key().public_bytes_raw()).decode(),
    }))
    store = LocalStateStore(directory / "agent.sqlite3")
    store.save_remote_policy(
        1, policy_id="synthetic-policy", child_id="synthetic-child",
        payload=payload, verified_at=verified_at,
    )
    store.mark_server_connectivity("offline")
    return AgentRuntime(store, enrollment, tray_present=lambda: True, log=lambda _: None)


class SimulatedDatetime(datetime):
    wall: datetime

    @classmethod
    def now(cls, tz=None):
        return cls.wall.replace(tzinfo=None) if tz is None else cls.wall.astimezone(tz)


def verify_hour(root: Path, start: datetime) -> None:
    runtime = open_runtime(root / "hour", {"daily_quota": {"weekday_minutes": 50, "weekend_minutes": 50}}, start)
    tracker = QuotaWarningTracker()
    warnings = []
    clock = SimpleNamespace(monotonic=lambda: second)
    with patch("app.agent_runtime.datetime", SimulatedDatetime), patch("app.agent_runtime.time", clock):
        for second in range(3601):
            SimulatedDatetime.wall = start + timedelta(seconds=second)
            locked = 900 <= second < 1200
            idle = second - 1200 if 1200 <= second < 1800 else 0
            snapshot = runtime.observe_activity(idle, locked)
            warnings.extend(tracker.update(snapshot["remaining_seconds"], policy_revision=1))
        counted = runtime.quota_used_seconds
        assert abs(counted - 3000) <= 30
        assert warnings == [10, 5, 1]
        reopening = LocalStateStore(runtime.store.database_path)
        assert reopening.daily_quota_usage(start.date().isoformat())["used_seconds"] == counted
        second = 3601
        SimulatedDatetime.wall = start + timedelta(seconds=second, hours=-3)
        runtime.observe_activity(0, False)
        assert runtime.quota_used_seconds >= counted
        assert len(reopening.clock_rollback_events()) == 1
    print(f"D1 service simulation: {counted}/3000 seconds, warnings 10/5/1, persistence and rollback PASS")


def verify_quota_and_schedule(root: Path, start: datetime) -> None:
    schedule = [[True] * 48 for _ in range(7)]
    schedule[start.weekday()][start.hour * 2 + 1] = False
    runtime = open_runtime(root / "quota", {
        "daily_quota": {"weekday_minutes": 3, "weekend_minutes": 3},
        "weekly_schedule": {"days": schedule},
        "domain_filter_policy": {"blocked_domains": ["school.example", "rescue.example", "other.example"]},
        "safety_exception_policy": {
            "school_portal_domains": ["school.example"],
            "rescue_service_domains": ["rescue.example"],
        },
    }, start)
    clock = SimpleNamespace(monotonic=lambda: second)
    with patch("app.agent_runtime.datetime", SimulatedDatetime), patch("app.agent_runtime.time", clock):
        for second in range(241):
            SimulatedDatetime.wall = start + timedelta(seconds=second)
            result = runtime.observe_activity(0, False)
            if second == 180:
                assert result["grace_seconds"] == 60 and not result["quota_lock_due"]
            elif second == 239:
                assert result["grace_seconds"] == 1 and not result["quota_lock_due"]
        assert result["quota_lock_due"] and not result["schedule_lock_due"]
        second = 1800
        SimulatedDatetime.wall = start + timedelta(seconds=second)
        result = runtime.observe_activity(0, False)
        assert result["schedule_lock_due"] and result["quota_lock_due"]
        domain_policy, safety, _ = runtime._dns_policies()
        for domain in ("school.example", "rescue.example"):
            assert decide_domain(domain, domain_policy, safety_policy=safety)["reason"] == "safety_exception"
        assert decide_domain("other.example", domain_policy, safety_policy=safety)["action"] == "block"
        assert not should_block_access("helpline_111", "111", globally_locked=True, safety_policy=safety)
        assert not should_block_access("os_emergency_call", globally_locked=True, safety_policy=safety)
    print("D1 service simulation: three-minute quota, 60-second grace and weekly slot boundary PASS")
    print("D1 safety rules with expired quota and closed schedule: school, rescue, 111 and emergency calls PASS")


def verify_real_grace(root: Path) -> None:
    quota = {"weekday_minutes": 3, "weekend_minutes": 3}
    policy = {
        "daily_quota": quota,
        "application_policy": {"rules": [
            {"app_id": "game", "process_name": "game.exe", "sha256": "1" * 64,
             "action": "allow", "group_id": "games"},
            {"app_id": "study", "process_name": "study.exe", "sha256": "2" * 64,
             "action": "allow", "group_id": "study"},
        ]},
    }
    wall = datetime.now().astimezone()
    if (wall + timedelta(minutes=2)).date() != wall.date():
        raise RuntimeError("Start the real-time grace check outside the two minutes before midnight")
    runtime = open_runtime(root / "real-grace", policy, wall)

    def application_actions() -> dict[str, str]:
        with patch("app.agent_runtime.enforce_applications") as scan:
            runtime._scan_apps("synthetic-sid")
        actions = scan.call_args.args[0].rules
        return {rule.app_id: rule.action for rule in actions}

    record_daily_usage(runtime.store, quota, local_day=wall.date(), additional_seconds=180)
    start = time.monotonic()
    snapshot = runtime.observe_activity(0, False)
    assert snapshot["grace_seconds"] == 60 and not snapshot["quota_lock_due"]
    assert application_actions() == {"game": "allow", "study": "allow"}
    for second in range(1, 63):
        time.sleep(max(0, start + second - time.monotonic()))
        snapshot = runtime.observe_activity(0, False)
        elapsed = time.monotonic() - start
        if snapshot["quota_lock_due"]:
            assert 59.5 <= elapsed <= 62.5 and snapshot["grace_seconds"] == 0
            assert application_actions() == {"game": "block", "study": "allow"}
            print(f"TASK-047 real-time Agent runtime grace: {elapsed:.2f}s; game blocked, study allowed (policy): PASS")
            return
    raise RuntimeError("Agent runtime did not activate the configured app limit after grace")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--real-grace", action="store_true", help="observe grace with real elapsed time and synthetic activity")
    args = parser.parse_args()
    baseline = datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)
    with tempfile.TemporaryDirectory(prefix="ogk-task077-managed-") as directory:
        root = Path(directory)
        if args.real_grace:
            verify_real_grace(root)
        else:
            verify_hour(root, baseline)
            verify_quota_and_schedule(root, baseline)
