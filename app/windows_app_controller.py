"""Observe and stop applications of the signed-in child account.

Only processes owned by the chosen account in the console session are considered.
The agent's own files and the Windows shell are never reported or stopped, so a
broad rule cannot take away the desktop, sign-out, or the visible tray.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import psutil

from app.application_identity import ExecutableHashes, identify_executable
from app.schemas.applications import ApplicationPolicy


HASHES = ExecutableHashes()
# A virtual environment starts the tray through the base interpreter, so protect both.
_AGENT_ROOTS = tuple({Path(__file__).resolve().parents[1], Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve()})
# Shell, sign-in, input and accessibility processes that Windows runs for the user.
WINDOWS_SHELL = frozenset({
    "applicationframehost.exe", "atbroker.exe", "audiodg.exe", "backgroundtaskhost.exe", "conhost.exe",
    "consent.exe", "credentialuibroker.exe", "csrss.exe", "ctfmon.exe", "dllhost.exe", "dwm.exe",
    "explorer.exe", "fontdrvhost.exe", "lockapp.exe", "logonui.exe", "lsass.exe", "magnify.exe",
    "narrator.exe", "openwith.exe", "osk.exe", "rundll32.exe", "runtimebroker.exe", "searchapp.exe",
    "searchhost.exe", "services.exe", "shellexperiencehost.exe", "sihost.exe", "smartscreen.exe",
    "startmenuexperiencehost.exe", "svchost.exe", "systemsettings.exe", "tabtip.exe", "taskhostw.exe",
    "taskmgr.exe", "textinputhost.exe", "useroobebroker.exe", "userinit.exe", "voiceaccess.exe",
    "werfault.exe", "wininit.exe", "winlogon.exe", "wudfhost.exe",
})


def is_protected(executable: Path) -> bool:
    """True for the agent and for shell files in the Windows directory, not for look-alikes elsewhere."""
    if any(executable.is_relative_to(root) for root in _AGENT_ROOTS):
        return True
    windows = Path(os.environ.get("SystemRoot", r"C:\Windows")).resolve()
    return executable.name.casefold() in WINDOWS_SHELL and executable.is_relative_to(windows)


@contextmanager
def _child_process(pid: int, child_sid: str, *, terminate: bool = False) -> Iterator[tuple[Path, object] | None]:
    import win32api
    import win32con
    import win32security
    import win32ts

    session = win32ts.WTSGetActiveConsoleSessionId()
    if session in {0, 0xFFFFFFFF} or win32ts.ProcessIdToSessionId(pid) != session:
        yield None
        return
    access = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
    if terminate:
        access |= win32con.PROCESS_TERMINATE
    process = win32api.OpenProcess(access, False, pid)
    try:
        token = win32security.OpenProcessToken(process, win32con.TOKEN_QUERY)
        try:
            sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
        finally:
            token.Close()
        if win32security.ConvertSidToStringSid(sid) != child_sid:
            yield None
            return
        executable = Path(psutil.Process(pid).exe()).resolve()
        yield None if is_protected(executable) else (executable, process)
    finally:
        process.Close()


def foreground_application(pid: int, child_sid: str) -> Path | None:
    """Resolve the executable behind the child's foreground window, or None for the shell."""
    import pywintypes

    try:
        with _child_process(pid, child_sid) as match:
            return match[0] if match is not None else None
    except (pywintypes.error, psutil.Error, OSError, ValueError):
        return None


def enforce_applications(
    policy: ApplicationPolicy,
    *,
    child_sid: str,
    handle_block: Callable[[dict, int, Callable[[int], None]], None],
) -> None:
    """Pass each blocked application of the child to ``handle_block``.

    The scan also fills ``HASHES``, which lets the one-second activity sample
    recognise a renamed foreground application without reading its file again.
    """
    import pywintypes
    import win32api

    if not policy.rules:
        return
    for pid in psutil.pids():
        try:
            with _child_process(pid, child_sid, terminate=True) as match:
                if match is None:
                    continue
                executable, process = match
                identity = identify_executable(executable, policy, digest=HASHES.sha256(executable))
                if identity["recognized"] and identity["action"] == "block":
                    handle_block(identity, pid, lambda _pid: win32api.TerminateProcess(process, 1))
        except (pywintypes.error, psutil.Error, OSError, ValueError):
            # Process disappearance and access denial are normal during enumeration.
            continue
