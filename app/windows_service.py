"""Visible, manually started Windows service shell for the lab prototype.

This service only reports its lifecycle and waits for stop. It does not monitor
users, enforce policies, read browser data, or perform hidden activity.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pywintypes
import servicemanager
import win32api
import win32con
import win32event
import win32service
import win32serviceutil

from app.local_channel import LocalControlChannel
from app.local_store import LocalStateStore
from app.services.retention import RETENTION_INTERVAL_SECONDS


SERVICE_NAME = "OpenGuardKidsLearningService"
SERVICE_DISPLAY_NAME = "OpenGuard Kids Learning Service"
SERVICE_DESCRIPTION = (
    "Visible learning prototype service. Provides loopback status to the tray app and "
    "stops if tray presence is lost; it does not monitor or enforce device policies."
)
RECOVERY_RESET_SECONDS = 24 * 60 * 60
RECOVERY_ACTIONS = (
    (win32service.SC_ACTION_RESTART, 60_000),
    (win32service.SC_ACTION_RESTART, 5 * 60_000),
    (win32service.SC_ACTION_RESTART, 15 * 60_000),
)


def prepare_service_runtime() -> Path:
    """Keep pywin32 service host and helper DLL inside the project venv."""
    venv_root = Path(sys.exec_prefix).resolve()
    service_dir = Path(sys.prefix).resolve() / "Scripts"
    service_dir.mkdir(parents=True, exist_ok=True)
    project_root = Path(__file__).resolve().parents[1]
    site_packages = service_dir.parent / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    (site_packages / "openguardkids.pth").write_text(f"{project_root}\n", encoding="utf-8")
    service_exe = service_dir / "pythonservice.exe"
    if not service_exe.exists():
        candidates = (
            venv_root / "pythonservice.exe",
            Path(win32service.__file__).resolve().with_name("pythonservice.exe"),
        )
        package_exe = next((candidate for candidate in candidates if candidate.is_file()), None)
        if package_exe is None:
            raise FileNotFoundError("pywin32 pythonservice.exe was not found")
        shutil.copy2(package_exe, service_exe)

    helper_source = Path(pywintypes.__file__).resolve()
    helper_target = service_dir / helper_source.name
    if not helper_target.exists() or helper_source.stat().st_mtime > helper_target.stat().st_mtime:
        shutil.copy2(helper_source, helper_target)

    python_dll_name = f"python{sys.version_info.major}{sys.version_info.minor}.dll"
    python_dll_source = Path(sys.base_prefix) / python_dll_name
    if not python_dll_source.is_file():
        raise FileNotFoundError(f"Python runtime DLL was not found: {python_dll_source}")
    for dll_name in (python_dll_name, "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        source = Path(sys.base_prefix) / dll_name
        if not source.is_file():
            continue
        target = service_dir / dll_name
        if not target.exists() or source.stat().st_mtime > target.stat().st_mtime:
            shutil.copy2(source, target)

    return service_exe


def configure_service_recovery() -> None:
    """Configure finite restarts and enable actions for service failures."""
    delays = "/".join(f"restart/{delay_ms}" for _action, delay_ms in RECOVERY_ACTIONS)
    result = subprocess.run(
        [
            "sc.exe",
            "failure",
            SERVICE_NAME,
            "reset=",
            str(RECOVERY_RESET_SECONDS),
            "actions=",
            delays,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        details = (result.stdout + result.stderr).strip()
        raise RuntimeError(f"SCM restart actions configuration failed: {details}")

    scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_CONNECT)
    try:
        service = win32service.OpenService(
            scm,
            SERVICE_NAME,
            win32service.SERVICE_CHANGE_CONFIG,
        )
        try:
            # Native SERVICE_CONFIG_FAILURE_ACTIONS_FLAG (level 4). Some
            # pywin32 versions do not export the constant, so use its stable
            # Windows API value explicitly.
            win32service.ChangeServiceConfig2(service, 4, True)
        finally:
            win32service.CloseServiceHandle(service)
    finally:
        win32service.CloseServiceHandle(scm)


class OpenGuardKidsService(win32serviceutil.ServiceFramework):
    _svc_name_ = SERVICE_NAME
    _svc_display_name_ = SERVICE_DISPLAY_NAME
    _svc_description_ = SERVICE_DESCRIPTION

    def __init__(self, args):
        super().__init__(args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.stop_event)

    def SvcDoRun(self):
        pid = os.getpid()
        process_name = Path(sys.executable).name
        channel = LocalControlChannel()
        store = channel.store
        store.initialize_demo_policy()
        try:
            local_retention_counts = store.purge_expired_data()
            servicemanager.LogInfoMsg(
                f"Local 90-day retention completed; removed={sum(local_retention_counts.values())}"
            )
        except Exception as exc:
            servicemanager.LogErrorMsg(
                f"Local 90-day retention failed at startup: {type(exc).__name__}"
            )
        channel.start()
        servicemanager.LogInfoMsg(
            f"{SERVICE_DISPLAY_NAME} started (pid={pid}, process={process_name}, "
            f"channel=127.0.0.1:{channel.port})"
        )
        self.ReportServiceStatus(win32service.SERVICE_RUNNING)
        service_failed = False
        next_retention_run = time.monotonic() + RETENTION_INTERVAL_SECONDS
        try:
            while win32event.WaitForSingleObject(self.stop_event, 1_000) == win32event.WAIT_TIMEOUT:
                if os.getpid() != pid:
                    raise RuntimeError("Service process identity changed unexpectedly")
                if time.monotonic() >= next_retention_run:
                    try:
                        local_retention_counts = store.purge_expired_data()
                        servicemanager.LogInfoMsg(
                            f"Local 90-day retention completed; removed={sum(local_retention_counts.values())}"
                        )
                        next_retention_run = time.monotonic() + RETENTION_INTERVAL_SECONDS
                    except Exception as exc:
                        servicemanager.LogErrorMsg(
                            f"Local 90-day retention failed: {type(exc).__name__}"
                        )
                        next_retention_run = time.monotonic() + 60 * 60
                if not channel.tray_present():
                    servicemanager.LogInfoMsg(
                        f"{SERVICE_DISPLAY_NAME} stopping because the visible tray heartbeat is unavailable"
                    )
                    break
        except Exception as exc:
            service_failed = True
            servicemanager.LogErrorMsg(f"{SERVICE_DISPLAY_NAME} stopped unexpectedly: {type(exc).__name__}")
            raise
        finally:
            channel.stop()
            if service_failed:
                self.ReportServiceStatus(
                    win32service.SERVICE_STOPPED,
                    win32ExitCode=1,
                    svcExitCode=1,
                )
            else:
                self.ReportServiceStatus(win32service.SERVICE_STOPPED)
            servicemanager.LogInfoMsg(f"{SERVICE_DISPLAY_NAME} stopped")


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("The Windows service can only be managed on Windows")
    if len(sys.argv) > 1 and sys.argv[1].lower() == "install":
        if len(sys.argv) > 2:
            raise SystemExit("Install takes no options; it always uses LocalSystem and Manual startup")
        service_exe = prepare_service_runtime()
        win32serviceutil.InstallService(
            win32serviceutil.GetServiceClassString(OpenGuardKidsService),
            SERVICE_NAME,
            SERVICE_DISPLAY_NAME,
            startType=win32service.SERVICE_DEMAND_START,
            errorControl=win32service.SERVICE_ERROR_NORMAL,
            userName=None,  # pywin32 default: LocalSystem
            exeName=str(service_exe),
            description=SERVICE_DESCRIPTION,
        )
        python_class_key = win32api.RegCreateKey(
            win32con.HKEY_LOCAL_MACHINE,
            f"System\\CurrentControlSet\\Services\\{SERVICE_NAME}\\PythonClass",
        )
        try:
            win32api.RegSetValue(
                python_class_key,
                None,
                win32con.REG_SZ,
                win32serviceutil.GetServiceClassString(OpenGuardKidsService),
            )
        finally:
            win32api.RegCloseKey(python_class_key)
        parameters_key = win32api.RegCreateKey(
            win32con.HKEY_LOCAL_MACHINE,
            f"System\\CurrentControlSet\\Services\\{SERVICE_NAME}\\Parameters",
        )
        try:
            win32api.RegSetValueEx(
                parameters_key,
                "AppDirectory",
                0,
                win32con.REG_SZ,
                str(Path(__file__).resolve().parents[1]),
            )
        finally:
            win32api.RegCloseKey(parameters_key)
        try:
            configure_service_recovery()
        except Exception as exc:
            print(f"Service was installed, but SCM recovery was not configured: {exc}")
            print(
                "Retry in Administrator PowerShell: "
                f"sc.exe failure {SERVICE_NAME} reset= 86400 "
                "actions= restart/60000/restart/300000/restart/900000"
            )
            raise SystemExit(1) from exc
        print(f"Installed {SERVICE_DISPLAY_NAME} as LocalSystem with Manual startup.")
        print("The service is not started automatically; use the explicit 'start' command.")
        return
    if len(sys.argv) > 1 and sys.argv[1].lower() == "update":
        service_exe = prepare_service_runtime()
        service_class = win32serviceutil.GetServiceClassString(OpenGuardKidsService)
        scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_CONNECT)
        try:
            service = win32service.OpenService(
                scm,
                SERVICE_NAME,
                win32service.SERVICE_CHANGE_CONFIG | win32service.SERVICE_QUERY_CONFIG,
            )
            try:
                command_line = f'"{service_exe}"'
                win32service.ChangeServiceConfig(
                    service,
                    win32service.SERVICE_NO_CHANGE,
                    win32service.SERVICE_NO_CHANGE,
                    win32service.SERVICE_NO_CHANGE,
                    command_line,
                    None,
                    0,
                    None,
                    None,
                    None,
                    None,
                )
                win32service.ChangeServiceConfig2(
                    service,
                    win32service.SERVICE_CONFIG_DESCRIPTION,
                    SERVICE_DESCRIPTION,
                )
                python_class_key = win32api.RegCreateKey(
                    win32con.HKEY_LOCAL_MACHINE,
                    f"System\\CurrentControlSet\\Services\\{SERVICE_NAME}\\PythonClass",
                )
                try:
                    win32api.RegSetValue(
                        python_class_key,
                        None,
                        win32con.REG_SZ,
                        service_class,
                    )
                finally:
                    win32api.RegCloseKey(python_class_key)
                parameters_key = win32api.RegCreateKey(
                    win32con.HKEY_LOCAL_MACHINE,
                    f"System\\CurrentControlSet\\Services\\{SERVICE_NAME}\\Parameters",
                )
                try:
                    win32api.RegSetValueEx(
                        parameters_key,
                        "AppDirectory",
                        0,
                        win32con.REG_SZ,
                        str(Path(__file__).resolve().parents[1]),
                    )
                finally:
                    win32api.RegCloseKey(parameters_key)
            finally:
                win32service.CloseServiceHandle(service)
        finally:
            win32service.CloseServiceHandle(scm)
        configure_service_recovery()
        print(f"Updated {SERVICE_DISPLAY_NAME} runtime path, Python module registration, and recovery settings.")
        return
    win32serviceutil.HandleCommandLine(OpenGuardKidsService)


if __name__ == "__main__":
    main()
