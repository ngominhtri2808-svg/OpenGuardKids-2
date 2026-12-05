"""Verify TASK-029 tray heartbeat watchdog logic without installing a service."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_channel import LOOPBACK_HOST, LocalControlChannel  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task029-") as temp:
        store = LocalStateStore(Path(temp) / "task029.sqlite3")
        token = "synthetic-task029-token"
        channel = LocalControlChannel(
            store,
            auth_token=token,
            port=0,
            tray_start_grace=90,
            tray_timeout=30,
        )
        started_at = channel.started_at
        if not channel.tray_present(now=started_at + 89.999):
            raise RuntimeError("Service did not remain present during the 90-second startup grace")
        if channel.tray_present(now=started_at + 90):
            raise RuntimeError("Service remained present after the 90-second no-tray grace")
        print("No-tray startup grace boundary (90 seconds): PASS")

        channel.start()
        try:
            url = f"http://{LOOPBACK_HOST}:{channel.port}/v1/status"
            request = Request(url, headers={"Authorization": f"Bearer {token}"})
            with urlopen(request, timeout=3) as response:
                if response.status != 200:
                    raise RuntimeError(f"Tray heartbeat status request returned {response.status}")
            heartbeat_at = channel.last_heartbeat
            if heartbeat_at is None or not channel.tray_present(now=heartbeat_at + 29.999):
                raise RuntimeError("Valid tray heartbeat was not honored during its timeout window")
            if channel.tray_present(now=heartbeat_at + 30):
                raise RuntimeError("Expired tray heartbeat was still treated as present")
            print("Tray heartbeat loss boundary (30 seconds): PASS")
        finally:
            channel.stop()

    service_source = (PROJECT_ROOT / "app" / "windows_service.py").read_text(encoding="utf-8")
    tray_source = (PROJECT_ROOT / "app" / "tray_agent.py").read_text(encoding="utf-8")
    if "if not channel.tray_present():" not in service_source or "                    break" not in service_source:
        raise RuntimeError("The Windows service does not stop its run loop when tray presence expires")
    if 'self.status_var.set("Không hiển thị được biểu tượng; agent đang dừng.")' not in tray_source:
        raise RuntimeError("The tray does not follow its visible fail-safe path when the icon is unavailable")
    if "self.ReportServiceStatus(win32service.SERVICE_STOPPED)" not in service_source:
        raise RuntimeError("The no-tray path is missing a normal service stop report")
    print("Service normal-stop and tray fail-visible source checks: PASS")
    print("TASK-029 watchdog verification: PASS (SCM service behavior still needs the later lab integration check)")


if __name__ == "__main__":
    main()
