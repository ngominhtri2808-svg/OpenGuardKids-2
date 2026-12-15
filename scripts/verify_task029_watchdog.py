"""Verify TASK-029 tray heartbeat watchdog logic without installing a service."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.local_channel import LOOPBACK_HOST, LocalControlChannel  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402


def verify_service_timeout(store: LocalStateStore) -> None:
    from app import local_channel, windows_service

    service = object.__new__(windows_service.OpenGuardKidsService)
    service.stop_event = object()
    service.ReportServiceStatus = Mock()
    channel = None
    now = 0.0
    deadlines = iter((8, 29.999, 30))
    clock = SimpleNamespace(monotonic=lambda: now)
    enrollment = Mock()
    enrollment.path.is_file.return_value = True
    runtime = Mock()
    runtime.thread.is_alive.return_value = True

    def make_channel(**options):
        nonlocal channel
        channel = LocalControlChannel(store, auth_token="synthetic-service-test", port=0, **options)
        return channel

    def miss_heartbeat(_handle, _timeout):
        nonlocal now
        assert channel is not None
        channel.last_heartbeat = channel.started_at
        now = next(deadlines)
        return windows_service.win32event.WAIT_TIMEOUT

    log = Mock()
    with (
        patch.object(windows_service, "LocalControlChannel", side_effect=make_channel),
        patch.object(windows_service, "DeviceEnrollment", return_value=enrollment),
        patch.object(windows_service, "AgentRuntime", return_value=runtime) as runtime_factory,
        patch.object(windows_service, "restore_lab_dns"),
        patch.object(windows_service, "child_signed_in", return_value=True),
        patch.object(windows_service, "servicemanager", log),
        patch.object(windows_service.win32event, "WaitForSingleObject", side_effect=miss_heartbeat),
        patch.object(local_channel, "time", clock),
        patch.object(windows_service, "time", clock),
    ):
        service.SvcDoRun()
    assert channel is not None and channel.tray_active_timeout == 8 and channel.tray_timeout == 30
    assert now == 30
    assert runtime_factory.call_args.kwargs["tray_present"] == channel.tray_active
    runtime.start.assert_called_once_with()
    runtime.close.assert_called_once_with()
    assert service.ReportServiceStatus.call_args.args == (windows_service.win32service.SERVICE_STOPPED,)
    assert not service.ReportServiceStatus.call_args.kwargs
    assert any("visible tray heartbeat is unavailable" in call.args[0] for call in log.LogInfoMsg.call_args_list)
    print("Windows service shuts down normally after the tray deadline: PASS")


def verify_wait_before_sign_in(store: LocalStateStore) -> None:
    """Boot → nobody signed in → child signs in, tray runs → signs out → signs in without a tray."""
    from app import local_channel, windows_service

    service = object.__new__(windows_service.OpenGuardKidsService)
    service.stop_event = object()
    service.ReportServiceStatus = Mock()
    enrollment = Mock()
    enrollment.path.is_file.return_value = True
    runtime = Mock()
    runtime.thread.is_alive.return_value = True
    runtime.state = {"dns_upstream": "auto"}
    now = 0.0
    channel = None
    # (clock, child signed in, tray heartbeat at this moment)
    steps = iter((
        (3600, False, False), (3601, True, False), (3640, True, True), (3645, True, False),
        (3660, False, False), (9000, False, False), (9001, True, False), (9089.9, True, False),
        (9090, True, False),
    ))
    signed_in = False

    def make_channel(**options):
        nonlocal channel
        channel = LocalControlChannel(store, auth_token="synthetic-boot-test", port=0, **options)
        return channel

    def step(_handle, _timeout):
        nonlocal now, signed_in
        now, signed_in, heartbeat = next(steps)
        if heartbeat:
            channel.last_heartbeat = now
        if not signed_in or not heartbeat:
            assert not channel.tray_active() or now == 3645
        return windows_service.win32event.WAIT_TIMEOUT

    clock = SimpleNamespace(monotonic=lambda: now)
    with (
        patch.object(windows_service, "LocalControlChannel", side_effect=make_channel),
        patch.object(windows_service, "DeviceEnrollment", return_value=enrollment),
        patch.object(windows_service, "AgentRuntime", return_value=runtime),
        patch.object(windows_service, "restore_lab_dns") as restore,
        patch.object(windows_service, "DnsSwitch") as dns_switch,
        patch.object(windows_service, "child_signed_in", side_effect=lambda: signed_in),
        patch.object(windows_service, "servicemanager", Mock()),
        patch.object(windows_service.win32event, "WaitForSingleObject", side_effect=step),
        patch.object(local_channel, "time", clock),
        patch.object(windows_service, "time", clock),
    ):
        service.SvcDoRun()
    # Last sign-out reset was at 9000: the 90-second grace ends exactly at 9090.
    assert now == 9090 and next(steps, None) is None
    # Windows DNS follows the signed-in child with a visible tray, and is restored at stop.
    asked = [call.kwargs["filtering"] for call in dns_switch.return_value.update.call_args_list]
    assert asked == [False, True, True, False, False], asked
    assert runtime.web_filter is None, "a signed-out child must not raise a warning"
    restore.assert_called_once_with()
    assert service.ReportServiceStatus.call_args.args == (windows_service.win32service.SERVICE_STOPPED,)
    print("Service waits inactive until the child signs in, then keeps the 90-second no-tray deadline: PASS")

    with tempfile.TemporaryDirectory(prefix="ogk-sid-") as temp:
        root = Path(temp)
        with patch.object(windows_service, "data_directory", return_value=root):
            assert windows_service.child_signed_in(), "missing account file must keep the deadline"
            token = windows_service.win32security.OpenProcessToken(
                windows_service.win32api.GetCurrentProcess(), windows_service.win32con.TOKEN_QUERY)
            sid = windows_service.win32security.GetTokenInformation(
                token, windows_service.win32security.TokenUser)[0]
            (root / "child-account.sid").write_text(
                windows_service.win32security.ConvertSidToStringSid(sid), encoding="ascii")
            assert windows_service.child_signed_in(), "current signed-in account was not found"
            (root / "child-account.sid").write_text("S-1-5-18", encoding="ascii")
            assert not windows_service.child_signed_in(), "account without a session reported as signed in"
    print("Child session lookup: current account found, other account absent, failure keeps the deadline: PASS")

    child = ("child", "pc")
    parent = ("parent", "pc")
    for accounts, expected in (([], False), ([child], True), ([child, parent], False), ([child, child], False)):
        with patch.object(windows_service, "_windows_accounts", return_value=(child, accounts)):
            assert windows_service.child_is_only_session() == expected
    with patch.object(windows_service, "_windows_accounts", side_effect=OSError):
        assert not windows_service.child_is_only_session()
    for standalone, alone, expected in ((True, True, "on"), (True, False, "other_account"), (False, False, "on")):
        service = object.__new__(windows_service.OpenGuardKidsService)
        service.stop_event, service.ReportServiceStatus = object(), Mock()
        runtime = Mock(state={"dns_upstream": "auto"})
        runtime.thread.is_alive.return_value = True
        waits = iter((windows_service.win32event.WAIT_TIMEOUT, 0))
        with (
            patch.object(windows_service, "LocalControlChannel") as channel,
            patch.object(windows_service, "DeviceEnrollment"),
            patch.object(windows_service, "AgentRuntime", return_value=runtime),
            patch.object(windows_service, "restore_lab_dns"),
            patch.object(windows_service, "DnsSwitch") as dns_switch,
            patch.object(windows_service, "is_standalone_install", return_value=standalone),
            patch.object(windows_service, "child_is_only_session", return_value=alone),
            patch.object(windows_service, "servicemanager", Mock()),
            patch.object(windows_service.win32event, "WaitForSingleObject", side_effect=lambda *_: next(waits)),
        ):
            channel.return_value.port = 0
            channel.return_value.store.purge_expired_data.return_value = {}
            dns_switch.return_value.state = "on"
            service.SvcDoRun()
        assert runtime.web_filter == expected, (standalone, alone, runtime.web_filter)
    print("Service reports the filter as off while another account is signed in: PASS")
    print("Standalone IPv4 DNS requires a single identified child session: PASS")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-task029-") as temp:
        store = LocalStateStore(Path(temp) / "task029.sqlite3")
        token = "synthetic-task029-token"
        channel = LocalControlChannel(
            store,
            auth_token=token,
            port=0,
            tray_active_timeout=8,
            managed=True,
        )
        # Whole seconds keep the exact 90-second boundary free of float rounding.
        started_at = channel.started_at = float(int(channel.started_at))
        if not channel.tray_present(now=started_at + 89.999):
            raise RuntimeError("Service did not remain present during the 90-second startup grace")
        if channel.tray_present(now=started_at + 90):
            raise RuntimeError("Service remained present after the 90-second no-tray grace")
        if channel.tray_active(now=started_at + 1):
            raise RuntimeError("Service treated startup grace as permission to process policy")
        print("No-tray startup grace boundary (90 seconds): PASS")

        channel.start()
        try:
            origin = f"http://{LOOPBACK_HOST}:{channel.port}"
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            request = Request(origin + "/v1/activity", data=json.dumps({
                "idle_seconds": 0, "workstation_locked": False,
            }).encode(), headers=headers)
            with urlopen(request, timeout=3) as response:
                if response.status != 200:
                    raise RuntimeError(f"Tray activity request returned {response.status}")
            if channel.last_heartbeat is not None:
                channel.last_heartbeat = float(int(channel.last_heartbeat))
            heartbeat_at = channel.last_heartbeat
            if heartbeat_at is None or not channel.tray_present(now=heartbeat_at + 29.999):
                raise RuntimeError("Valid tray heartbeat was not honored during its timeout window")
            if not channel.tray_active(now=heartbeat_at + 7.999) or channel.tray_active(now=heartbeat_at + 8):
                raise RuntimeError("Managed policy activity did not stop at the 8-second boundary")
            if channel.tray_present(now=heartbeat_at + 30):
                raise RuntimeError("Expired tray heartbeat was still treated as present")
            with urlopen(Request(origin + "/v1/status", headers=headers), timeout=3):
                if channel.last_heartbeat != heartbeat_at:
                    raise RuntimeError("Status read renewed watchdog presence")
            print("Managed tray heartbeat loss boundaries (8 seconds to suspend, 30 seconds to stop): PASS")
        finally:
            channel.stop()
        if sys.platform == "win32":
            verify_service_timeout(store)
            verify_wait_before_sign_in(store)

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
