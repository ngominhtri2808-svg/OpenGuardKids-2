"""Verify that tray icon clicks cannot crash the tray or stop its heartbeat loop.

Uses the real Tk window and icon window of the tray with the shell icon stubbed, so
nothing appears in the notification area. No service, token or child data is used.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def run() -> None:
    import win32con
    import win32gui

    from app import tray_agent

    win32gui.Shell_NotifyIcon = lambda *_args: None
    menu_threads: list[int] = []

    def open_menu(*_args):  # A menu that the child leaves open for three seconds.
        menu_threads.append(threading.get_ident())
        time.sleep(3)

    win32gui.TrackPopupMenu = open_menu
    win32gui.GetCursorPos = lambda: (0, 0)
    win32gui.SetForegroundWindow = lambda *_args: None
    tray_agent.token_path = lambda: PROJECT_ROOT / "no-such-token"

    tray = tray_agent.TrayApplication()
    tray.root.withdraw()
    opened = [0]
    tray.show_window = lambda: opened.__setitem__(0, opened[0] + 1)
    ticks: list[float] = []
    original_tick = tray._tick

    def counted_tick() -> None:
        ticks.append(time.monotonic())
        original_tick()

    tray._tick = counted_tick
    message = tray._callback_message
    clicks = 400
    gaps: list[float] = []

    def poke() -> None:
        time.sleep(0.5)
        for _ in range(clicks):
            win32gui.PostMessage(tray._hwnd, message, 0, win32con.WM_LBUTTONUP)
            time.sleep(0.01)
        deadline = time.monotonic() + 60
        while opened[0] < clicks and time.monotonic() < deadline:
            time.sleep(0.1)
        start = time.monotonic()
        win32gui.PostMessage(tray._hwnd, message, 0, win32con.WM_RBUTTONUP)
        time.sleep(3.5)
        during = [t for t in ticks if start <= t <= start + 3]
        gaps.extend(b - a for a, b in zip(during, during[1:]))
        win32gui.PostMessage(tray._hwnd, win32con.WM_COMMAND, 1002, 0)  # "Tắt OpenGuard"

    threading.Thread(target=poke, daemon=True).start()
    main_thread = threading.get_ident()
    tray.run()
    check(opened[0] == clicks, f"handled {opened[0]} of {clicks} clicks")
    print(f"{clicks} icon clicks handled without a crash: PASS")
    check(menu_threads and menu_threads[0] != main_thread, "the icon menu runs on the Tk thread")
    check(len(gaps) > 10 and max(gaps) < 1, f"heartbeat loop paused while the menu was open: {max(gaps, default=99):.1f}s")
    print("Heartbeat loop keeps running while the icon menu is open: PASS")
    check(tray._closed and not tray._icon_thread.is_alive(), "the icon window did not close")
    print("Exit command closes the icon window and the tray cleanly: PASS")


def run_icon_loss() -> None:
    """A busy taskbar must not end the tray; a taskbar that stays away must, without hanging."""
    import win32gui

    from app import tray_agent

    tray_agent.token_path = lambda: PROJECT_ROOT / "no-such-token"
    tray_agent.ICON_RETRY_SECONDS = 3
    working = [True]

    def shell(operation, *_args):
        if not working[0]:
            raise win32gui.error(0, "Shell_NotifyIcon", "synthetic busy taskbar")

    win32gui.Shell_NotifyIcon = shell
    threading.Timer(1.5, lambda: working.__setitem__(0, True)).start()
    working[0] = False  # As at sign-in, before the taskbar is ready.
    tray = tray_agent.TrayApplication()
    tray.root.withdraw()

    def spin(seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end and not tray._closed:
            tray.root.update()
            time.sleep(0.02)

    def lose_icon() -> None:
        working[0] = False
        tray._next_icon_check = 0.0

    lose_icon()
    spin(1.5)
    check(not tray._closed and tray._icon_missing_since is not None, "a short taskbar failure ended the tray")
    working[0] = True
    spin(1.5)
    check(not tray._closed and tray._icon_missing_since is None, "the icon was not restored")
    lose_icon()
    spin(8)
    check(tray._closed and not tray._icon_thread.is_alive(), "the tray kept running without an icon")
    print("Short taskbar failures are retried; a lasting one closes the tray completely: PASS")


def main() -> None:
    if "--child" in sys.argv:
        run()
        return
    if "--icon-loss" in sys.argv:
        run_icon_loss()
        return
    python = sys.executable
    if importlib.util.find_spec("tkinter") is None:
        python = str(PROJECT_ROOT / ".venv" / "Scripts" / "python.exe")
    loss = subprocess.run([python, "-X", "utf8", __file__, "--icon-loss"], cwd=PROJECT_ROOT, capture_output=True,
                          encoding="utf-8", errors="replace", timeout=60)
    print((loss.stdout + loss.stderr).strip())
    if loss.returncode != 0:
        raise SystemExit(f"icon loss check exited with {loss.returncode}")
    for _ in range(2):
        result = subprocess.run([python, "-X", "utf8", "-X", "faulthandler", __file__, "--child"], cwd=PROJECT_ROOT,
                                capture_output=True, encoding="utf-8", errors="replace", timeout=150)
        if result.returncode != 0:
            print(result.stdout + result.stderr)
            raise SystemExit(f"tray exited with {result.returncode}")
    print(result.stdout.strip())
    print("Tray icon thread verification: PASS (run twice)")


if __name__ == "__main__":
    main()
