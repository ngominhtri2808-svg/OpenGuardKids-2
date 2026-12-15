"""Windows service for the visible OpenGuard Kids agent."""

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
import win32security
import win32service
import win32serviceutil
import win32ts

from app.local_channel import LocalControlChannel
from app.local_store import data_directory
from app.agent_runtime import AgentRuntime, DeviceEnrollment, pair_device, set_dns_upstream
from app.dns_switch import AUTO_UPSTREAM, BACKUP_NAME, LOCK_NAME, DnsSwitch, restore_quickly
from app.services.retention import RETENTION_INTERVAL_SECONDS


SERVICE_NAME = "OpenGuardKidsLearningService"
SERVICE_CLASS = "app.windows_service.OpenGuardKidsService"
SERVICE_DISPLAY_NAME = "OpenGuard Kids Learning Service"
SERVICE_DESCRIPTION = (
    "Synchronizes OpenGuard Kids device policy and counts active time while the "
    "visible tray is present."
)
RECOVERY_RESET_SECONDS = 24 * 60 * 60
# Windows uses the local DNS filter while the child is signed in, so a crashed
# service leaves the machine without name lookup until it restarts. SCM repeats
# the last delay for later failures.
RECOVERY_ACTIONS = (
    (win32service.SC_ACTION_RESTART, 5_000),
    (win32service.SC_ACTION_RESTART, 30_000),
    (win32service.SC_ACTION_RESTART, 60_000),
)


def prepare_service_runtime() -> Path:
    """Keep the pywin32 host and its DLLs inside the installed runtime."""
    venv_root = Path(sys.exec_prefix).resolve()
    project_root = Path(__file__).resolve().parents[1]
    if venv_root == project_root / "runtime" and sys.prefix == sys.base_prefix:
        service_exe = venv_root / "pythonservice.exe"
        if not service_exe.is_file():
            raise FileNotFoundError("The packaged pywin32 service host is missing")
        return service_exe
    service_dir = Path(sys.prefix).resolve() / "Scripts"
    service_dir.mkdir(parents=True, exist_ok=True)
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


def run_lab_dns(mode: str, interface_index: int | None = None) -> None:
    """Run the DNS script for the installed runtime."""
    if mode == "Restore" and restore_quickly(data_directory()):
        return
    script = Path(os.environ["ProgramFiles"]) / "OpenGuardKids" / "lab_dns.ps1"
    powershell = Path(win32api.GetSystemDirectory()) / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    command = [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-File", str(script), "-Mode", mode]
    if is_standalone_install():
        command.append("-Standalone")
    if interface_index is not None:
        command += ["-ExpectedGuestName", win32api.GetComputerName(), "-InterfaceIndex", str(interface_index)]
    subprocess.run(
        command, check=True, timeout=30, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )


def restore_lab_dns() -> None:
    root = data_directory()
    if not any((root / name).is_file() for name in (BACKUP_NAME, LOCK_NAME)):
        return
    try:
        run_lab_dns("Restore")
    except (OSError, subprocess.SubprocessError) as exc:
        servicemanager.LogErrorMsg(f"Lab IPv4 DNS restore requires attention ({type(exc).__name__})")


def is_standalone_install() -> bool:
    root = Path(os.environ["ProgramFiles"]) / "OpenGuardKids"
    return Path(sys.executable).resolve().parent == root / "runtime"


def _windows_accounts() -> tuple[tuple[str, str], list[tuple[str, str]]]:
    text = (data_directory() / "child-account.sid").read_text(encoding="utf-8-sig").strip()
    name, domain, _kind = win32security.LookupAccountSid(None, win32security.ConvertStringSidToSid(text))
    wanted = (name.casefold(), domain.casefold())
    server = win32ts.WTS_CURRENT_SERVER_HANDLE
    accounts = []
    for session in win32ts.WTSEnumerateSessions(server):
        session_id = session["SessionId"]
        user = win32ts.WTSQuerySessionInformation(server, session_id, win32ts.WTSUserName) or ""
        if user:
            user_domain = win32ts.WTSQuerySessionInformation(server, session_id, win32ts.WTSDomainName) or ""
            accounts.append((user.casefold(), user_domain.casefold()))
    return wanted, accounts


def child_signed_in() -> bool:
    """A lookup failure still starts the no-tray deadline."""
    try:
        wanted, accounts = _windows_accounts()
        return wanted in accounts
    except (OSError, ValueError, pywintypes.error):
        return True


def child_is_only_session() -> bool:
    """System-wide IPv4 DNS is used only when the child's session is alone."""
    try:
        wanted, accounts = _windows_accounts()
        return accounts == [wanted]
    except (OSError, ValueError, pywintypes.error):
        return False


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

    def SvcShutdown(self):
        """Windows allows only a few seconds here, so give the DNS back before the normal cleanup."""
        self.SvcStop()
        restore_quickly(data_directory())

    def SvcDoRun(self):
        try:
            self._serve()
        except Exception:
            # Also covers a start that fails before the normal cleanup is in place.
            if (data_directory() / BACKUP_NAME).is_file():
                restore_lab_dns()
            raise

    def _serve(self):
        pid = os.getpid()
        process_name = Path(sys.executable).name
        channel = LocalControlChannel(managed=True, tray_active_timeout=8)
        store = channel.store
        enrollment = DeviceEnrollment(data_directory())
        runtime = None
        if enrollment.path.is_file():
            runtime = AgentRuntime(
                store, enrollment, tray_present=channel.tray_active, log=servicemanager.LogInfoMsg,
            )
            channel.activity_handler = runtime.observe_activity
            channel.request_handler = runtime.tray_request
        else:
            channel.activity_handler = lambda _idle, _locked, _foreground: {"device_status": "unpaired"}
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
        if runtime is not None:
            runtime.start()
        dns_switch = None
        if runtime is not None and runtime.dns_server is not None and runtime.state.get("dns_upstream") == AUTO_UPSTREAM:
            dns_switch = DnsSwitch(
                data_directory(), use_upstream=runtime.dns_server.use_upstream,
                run_script=run_lab_dns, log=servicemanager.LogInfoMsg,
            )
            dns_switch.start()
        elif runtime is None or runtime.dns_server is None:
            # Nothing answers on loopback, so never leave Windows pointing there.
            restore_lab_dns()
        servicemanager.LogInfoMsg(
            f"{SERVICE_DISPLAY_NAME} started (pid={pid}, process={process_name}, "
            f"channel=127.0.0.1:{channel.port})"
        )
        self.ReportServiceStatus(win32service.SERVICE_RUNNING)
        service_failed = False
        standalone = is_standalone_install()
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
                # The service starts with Windows, before anyone signs in. Until the
                # child signs in it only waits: no counting and no blocking. Once
                # the child is signed in, the no-tray deadline applies (F5-15).
                if not channel.tray_active() and not child_signed_in():
                    channel.wait_for_tray()
                    if dns_switch is not None:
                        dns_switch.update(filtering=False)
                        runtime.web_filter = None
                elif not channel.tray_present():
                    servicemanager.LogInfoMsg(
                        f"{SERVICE_DISPLAY_NAME} stopping because the visible tray heartbeat is unavailable"
                    )
                    break
                elif dns_switch is not None and channel.tray_active():
                    alone = not standalone or child_is_only_session()
                    dns_switch.update(filtering=alone)
                    runtime.web_filter = dns_switch.state if alone else "other_account"
                if runtime is not None and not runtime.thread.is_alive():
                    if runtime.stop_event.is_set():
                        break
                    raise RuntimeError("Device synchronization worker stopped unexpectedly")
        except Exception as exc:
            service_failed = True
            servicemanager.LogErrorMsg(f"{SERVICE_DISPLAY_NAME} stopped unexpectedly: {type(exc).__name__}")
            raise
        finally:
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING, waitHint=35_000)
            channel.stop()
            restore_lab_dns()
            if runtime is not None:
                runtime.close()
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
    if len(sys.argv) > 1 and sys.argv[1].lower() == "pair":
        if len(sys.argv) not in {4, 5}:
            raise SystemExit("Usage: python -m app.windows_service pair HTTPS_ORIGIN CERTIFICATE_SHA256 [auto|off|DNS_UPSTREAM_IPV4]")
        pair_device(*sys.argv[2:])
        print("Device paired. Start the service after opening the tray in the lab account.")
        return
    if len(sys.argv) > 1 and sys.argv[1].lower() == "set-dns-upstream":
        if len(sys.argv) != 3:
            raise SystemExit("Usage: python -m app.windows_service set-dns-upstream auto|off|default|DNS_UPSTREAM_IPV4")
        value = set_dns_upstream(sys.argv[2])
        print(f"DNS upstream set to {value}. Restart the service to apply.")
        return
    if len(sys.argv) > 1 and sys.argv[1].lower() == "install":
        if len(sys.argv) > 2:
            raise SystemExit("Install takes no options; it always uses LocalSystem and Automatic startup")
        service_exe = prepare_service_runtime()
        win32serviceutil.InstallService(
            SERVICE_CLASS,
            SERVICE_NAME,
            SERVICE_DISPLAY_NAME,
            startType=win32service.SERVICE_AUTO_START,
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
                SERVICE_CLASS,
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
                "actions= restart/5000/restart/30000/restart/60000"
            )
            raise SystemExit(1) from exc
        print(f"Installed {SERVICE_DISPLAY_NAME} as LocalSystem with Automatic startup.")
        print("It starts with Windows. To use it now, open the tray and run the 'start' command.")
        return
    if len(sys.argv) > 1 and sys.argv[1].lower() == "update":
        service_exe = prepare_service_runtime()
        scm = win32service.OpenSCManager(None, None, win32service.SC_MANAGER_CONNECT)
        try:
            service = win32service.OpenService(
                scm,
                SERVICE_NAME,
                win32service.SERVICE_CHANGE_CONFIG | win32service.SERVICE_QUERY_CONFIG
                | win32service.SERVICE_QUERY_STATUS,
            )
            try:
                if win32service.QueryServiceStatus(service)[1] != win32service.SERVICE_STOPPED:
                    raise RuntimeError("Stop the OpenGuard Kids service before updating it.")
                command_line = f'"{service_exe}"'
                win32service.ChangeServiceConfig(
                    service,
                    win32service.SERVICE_NO_CHANGE,
                    win32service.SERVICE_AUTO_START,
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
                        SERVICE_CLASS,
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
        print(f"Updated {SERVICE_DISPLAY_NAME} runtime path, Automatic startup, Python module registration, and recovery settings.")
        return
    win32serviceutil.HandleCommandLine(OpenGuardKidsService)


if __name__ == "__main__":
    main()
