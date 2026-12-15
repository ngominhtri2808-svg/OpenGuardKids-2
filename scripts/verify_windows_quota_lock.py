"""Verify the quota-to-Win32 handoff with a fake lock API, never locking the host."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.daily_quota import record_daily_usage
from app.tray_agent import TrayApplication
from scripts.verify_protection_pause import SimulatedDatetime
from scripts.verify_task077_managed import open_runtime


def main():
    start = datetime.now().astimezone().replace(hour=12, minute=0, second=0, microsecond=0)
    quota = {"weekday_minutes": 1, "weekend_minutes": 1}
    sid = "S-1-5-21-1-2-3-1001"
    with TemporaryDirectory() as path:
        root = Path(path)
        for enabled in (False, True):
            payload = {"daily_quota": quota, "lock_windows_on_quota": enabled}
            runtime = open_runtime(root / str(enabled), payload, start)
            runtime.child_account_sid = sid
            record_daily_usage(runtime.store, quota, local_day=start.date(), additional_seconds=119)
            t = 0
            with patch("app.agent_runtime.datetime", SimulatedDatetime), patch(
                "app.agent_runtime.time", SimpleNamespace(monotonic=lambda: t),
            ):
                SimulatedDatetime.wall = start.astimezone(timezone.utc)
                before = runtime.observe_activity(0, False)
                assert before["grace_seconds"] == 1 and not before["quota_lock_due"]
                t = 1
                SimulatedDatetime.wall += timedelta(seconds=1)
                after = runtime.observe_activity(0, False)
                assert after["quota_lock_due"] and after["grace_seconds"] == 0
                assert after.get("windows_quota_lock_sid") == (sid if enabled else None)
                if enabled:
                    timestamp = int(start.timestamp())
                    runtime.store.save_remote_policy(
                        2, policy_id="pause", child_id="synthetic-child", verified_at=start,
                        payload=payload | {"time_limit_pause": {"starts_at": timestamp, "ends_at": timestamp + 300}},
                    )
                    assert not runtime.observe_activity(0, False)["quota_lock_due"]
        print("PASS: opt-in, last second of grace, exhausted quota and timed pause.")

    tray = TrayApplication.__new__(TrayApplication)
    tray._managed_requests = True
    tray._activity = SimpleNamespace(request_console_lock=Mock(side_effect=[False, True, True]))
    request_lock = tray._activity.request_console_lock
    status = {"quota_lock_due": True, "windows_quota_lock_sid": sid}
    tray._apply_windows_quota_lock({}, locked=False, now=0)
    tray._apply_windows_quota_lock(status, locked=True, now=1)
    request_lock.assert_not_called()
    tray._apply_windows_quota_lock(status, locked=False, now=2)
    tray._apply_windows_quota_lock(status, locked=False, now=3)
    request_lock.assert_called_once_with(sid)
    tray._apply_windows_quota_lock(status, locked=False, now=4)
    tray._apply_windows_quota_lock(status, locked=True, now=5)
    tray._apply_windows_quota_lock(status, locked=False, now=60)
    assert request_lock.call_count == 2
    tray._apply_windows_quota_lock({"quota_lock_due": False}, locked=False, now=61)
    tray._apply_windows_quota_lock(status, locked=False, now=62)
    assert request_lock.call_count == 3
    print("PASS: retry throttle, observed lock, no relock loop and new exhaustion cycle.")


if __name__ == "__main__":
    main()
