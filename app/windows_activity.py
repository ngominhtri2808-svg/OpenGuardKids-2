"""Minimal Windows activity signals for the user-session tray process."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class WindowsActivitySource:
    """Read last-input age and whether the current input desktop is locked.

    Run this in the interactive user's session. Any desktop-query failure is
    treated as locked so uncertain state never adds usage time.
    """

    DESKTOP_READOBJECTS = 0x0001
    UOI_NAME = 2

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
