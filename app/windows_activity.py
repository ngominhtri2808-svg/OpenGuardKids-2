"""Minimal Windows activity signals for the user-session tray process."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class _SessionState(ctypes.Structure):
    # Prefix of WTSINFOEX_LEVEL1_W. Only read the state and lock flag.
    _fields_ = [("session_id", wintypes.ULONG), ("state", ctypes.c_int), ("flags", wintypes.LONG)]


class _SessionInfoData(ctypes.Union):
    _fields_ = [("session", _SessionState), ("alignment", ctypes.c_longlong)]


class _SessionInfo(ctypes.Structure):
    _fields_ = [("level", wintypes.DWORD), ("data", _SessionInfoData)]


def _session_is_unlocked() -> bool:
    wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
    query = wts.WTSQuerySessionInformationW
    query.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD),
    ]
    query.restype = wintypes.BOOL
    wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
    wts.WTSFreeMemory.restype = None
    buffer = ctypes.c_void_p()
    size = wintypes.DWORD()
    # Local server, calling session, WTSSessionInfoEx.
    if not query(None, 0xFFFFFFFF, 25, ctypes.byref(buffer), ctypes.byref(size)):
        return False
    try:
        if not buffer.value or size.value < ctypes.sizeof(_SessionInfo):
            return False
        info = ctypes.cast(buffer, ctypes.POINTER(_SessionInfo)).contents
        return info.level == 1 and info.data.session.state == 0 and info.data.session.flags == 1
    finally:
        if buffer.value:
            wts.WTSFreeMemory(buffer)


class WindowsActivitySource:
    """Read last-input age and whether the current input desktop is locked.

    Run this in the interactive user's session. Any desktop-query failure is
    treated as locked so uncertain state never adds usage time.
    """

    DESKTOP_READOBJECTS = 0x0001
    UOI_NAME = 2

    def request_console_lock(self, expected_sid: str) -> bool:
        """Request a lock only from the configured child's active console."""
        if sys.platform != "win32" or not expected_sid:
            return False
        import pywintypes
        import win32api
        import win32con
        import win32security

        try:
            token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
            try:
                sid, _ = win32security.GetTokenInformation(token, win32security.TokenUser)
                if win32security.ConvertSidToStringSid(sid) != expected_sid:
                    return False
            finally:
                token.Close()
        except pywintypes.error:
            return False
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        kernel.ProcessIdToSessionId.restype = wintypes.BOOL
        kernel.WTSGetActiveConsoleSessionId.restype = wintypes.DWORD
        session = wintypes.DWORD()
        if not kernel.ProcessIdToSessionId(kernel.GetCurrentProcessId(), ctypes.byref(session)):
            return False
        if session.value == 0 or session.value != kernel.WTSGetActiveConsoleSessionId():
            return False
        if not _session_is_unlocked():
            return False
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.LockWorkStation.argtypes = []
        user32.LockWorkStation.restype = wintypes.BOOL
        return bool(user32.LockWorkStation())

    def sample(self) -> dict[str, float | bool]:
        if sys.platform != "win32":
            raise RuntimeError("WindowsActivitySource is Windows-only")

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        info = _LastInputInfo()
        info.cbSize = ctypes.sizeof(_LastInputInfo)
        user32.GetLastInputInfo.argtypes = [ctypes.POINTER(_LastInputInfo)]
        user32.GetLastInputInfo.restype = wintypes.BOOL
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())

        kernel32.GetTickCount64.restype = ctypes.c_ulonglong
        tick_count = int(kernel32.GetTickCount64())
        idle_milliseconds = ((tick_count & 0xFFFFFFFF) - int(info.dwTime)) & 0xFFFFFFFF
        idle_seconds = idle_milliseconds / 1000.0

        # A disconnected session may still expose its default desktop via
        # OpenInputDesktop. Require an active, unlocked WTS session as well.
        if not _session_is_unlocked():
            return {"workstation_locked": True, "idle_seconds": idle_seconds}

        user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        user32.OpenInputDesktop.restype = wintypes.HANDLE
        user32.GetUserObjectInformationW.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        user32.GetUserObjectInformationW.restype = wintypes.BOOL
        user32.CloseDesktop.argtypes = [wintypes.HANDLE]
        user32.CloseDesktop.restype = wintypes.BOOL

        desktop = user32.OpenInputDesktop(0, False, self.DESKTOP_READOBJECTS)
        workstation_locked = True
        if desktop:
            try:
                name = ctypes.create_unicode_buffer(256)
                needed = wintypes.DWORD()
                read_ok = user32.GetUserObjectInformationW(
                    desktop,
                    self.UOI_NAME,
                    ctypes.cast(name, wintypes.LPVOID),
                    ctypes.sizeof(name),
                    ctypes.byref(needed),
                )
                if read_ok:
                    workstation_locked = name.value.casefold() != "default"
            finally:
                user32.CloseDesktop(desktop)

        return {"workstation_locked": workstation_locked, "idle_seconds": idle_seconds}

    def foreground_process_id(self) -> int | None:
        """Return an ephemeral process ID without inspecting window title or content."""
        import pywintypes
        import win32gui
        import win32process

        try:
            window = win32gui.GetForegroundWindow()
            if window:
                _, pid = win32process.GetWindowThreadProcessId(window)
                if win32gui.GetClassName(window) == "ApplicationFrameWindow":
                    # Store apps draw inside a shared frame; use the process of the app itself.
                    owners: list[int] = []

                    def note(child: int, _extra: object) -> bool:
                        owners.append(win32process.GetWindowThreadProcessId(child)[1])
                        return True

                    win32gui.EnumChildWindows(window, note, None)
                    pid = next((owner for owner in owners if owner != pid), pid)
                return pid or None
        except pywintypes.error:
            pass
        return None
