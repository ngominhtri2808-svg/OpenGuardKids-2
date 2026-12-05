"""Visible Windows tray application with a demo countdown and login startup."""

from __future__ import annotations

import json
import queue
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.local_channel import DEFAULT_PORT, token_path  # noqa: E402
from app.block_explanations import format_block_explanation  # noqa: E402
from app.time_warnings import QuotaWarningTracker, warning_text  # noqa: E402


APP_NAME = "OpenGuard Kids Tray"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "OpenGuardKidsTray"


def set_login_startup(enabled: bool) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Login startup registration is Windows-only")
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            pythonw = Path(sys.executable).with_name("pythonw.exe")
            command = f'"{pythonw}" "{Path(__file__).resolve()}" --autostart'
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass


class TrayApplication:
    def __init__(self, *, demo_save_grace: bool = False) -> None:
        if sys.platform != "win32":
            raise RuntimeError("The tray application is Windows-only")
        import tkinter as tk
        import win32api
        import win32con
        import win32gui

        self.tk = tk
        self.win32api = win32api
        self.win32con = win32con
        self.win32gui = win32gui
        self._demo_save_grace = demo_save_grace
        self._demo_save_deadline = time.monotonic() + 60 if demo_save_grace else None
        self._demo_save_locked = False
        self._demo_save_close_deadline: float | None = None
        if demo_save_grace:
            self.token = ""
        else:
            try:
                self.token = token_path().read_text(encoding="ascii").strip()
            except OSError:
                # TASK-026 must be inspectable independently. The IPC token and
                # protected ProgramData store are provisioned by later tasks.
                self.token = ""
        self.root = tk.Tk()
        self.root.title("OpenGuard Kids — trạng thái agent")
        self.root.geometry("390x190")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        initial_status = (
            "Đang kết nối service cục bộ…"
            if self.token
            else "Chế độ demo độc lập • chưa kết nối service"
        )
        self.status_var = tk.StringVar(value=initial_status)
        self.timer_var = tk.StringVar(value="Thời gian còn lại (demo): 01:00:00")
        if demo_save_grace:
            self.status_var.set("Hạn mức demo đã hết • còn 60 giây để lưu bài")
            self.timer_var.set("Thời gian lưu bài còn lại: 00:01:00")
        tk.Label(self.root, text="OpenGuard Kids", font=("Segoe UI", 15, "bold")).pack(pady=(16, 6))
        tk.Label(self.root, textvariable=self.status_var, font=("Segoe UI", 10)).pack(pady=4)
        tk.Label(self.root, textvariable=self.timer_var, font=("Segoe UI", 13)).pack(pady=6)
        tk.Label(
            self.root,
            text="Bản học minh bạch • chỉ hiển thị trạng thái, chưa giám sát hay chặn.",
            wraplength=350,
            font=("Segoe UI", 8),
        ).pack(pady=(6, 10))
        self._closed = False
        self._block_notice_queue: queue.Queue[tuple[str, str, str, str]] = queue.Queue()
        self._icon_added = False
        # Keep the tray UI test independent from the channel and store tasks.
        # A live service policy replaces this local demo countdown when available.
        self._remaining_deadline: float | None = time.monotonic() + 3600
        self._quota_warning_tracker = QuotaWarningTracker()
        self._quota_warning_queue: list[int] = []
        self._next_quota_warning_at = 0.0
        self._next_poll = 0.0
        self._next_icon_check = 0.0
        self._setup_tray_icon()
        self._show_startup_notice()
        self.root.after(100, self._tick)

    def _setup_tray_icon(self) -> None:
        gui = self.win32gui
        con = self.win32con
        self._callback_message = con.WM_USER + 21
        self._class_name = f"OpenGuardKidsTray_{self.win32api.GetCurrentProcessId()}"
        window_class = gui.WNDCLASS()
        window_class.hInstance = self.win32api.GetModuleHandle(None)
        window_class.lpszClassName = self._class_name
        window_class.lpfnWndProc = self._window_proc
        gui.RegisterClass(window_class)
        self._hwnd = gui.CreateWindowEx(
            0,
            self._class_name,
            APP_NAME,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            window_class.hInstance,
            None,
        )
        self._icon = gui.LoadIcon(0, con.IDI_APPLICATION)
        self._nid = (
            self._hwnd,
            0,
            gui.NIF_MESSAGE | gui.NIF_ICON | gui.NIF_TIP,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — đang hiện diện",
        )
        added = gui.Shell_NotifyIcon(gui.NIM_ADD, self._nid)
        # Some pywin32 builds return None for Shell_NotifyIcon even when the
        # shell call succeeds; treat only an explicit false result as failure.
        if added is not None and not added:
            raise RuntimeError("Windows không tạo được biểu tượng khay; agent sẽ thoát an toàn")
        self._icon_added = True

    def _show_startup_notice(self) -> None:
        gui = self.win32gui
        nid = (
            self._hwnd,
            0,
            gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids",
            "Agent giao diện đã khởi động và sẽ hiển thị trạng thái tại khay hệ thống.",
            8000,
            "OpenGuard Kids — đã khởi động",
            gui.NIIF_INFO,
        )
        gui.Shell_NotifyIcon(gui.NIM_MODIFY, nid)

    def _show_quota_warning(self, minutes_remaining: int) -> None:
        gui = self.win32gui
        nid = (
            self._hwnd,
            0,
            gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — nhắc thời gian",
            warning_text(minutes_remaining),
            8000,
            "OpenGuard Kids",
            gui.NIIF_INFO,
        )
        shown = gui.Shell_NotifyIcon(gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Windows không nhận thông báo nhắc thời gian.")

    def _show_blocked_application_notice(self, application_name: str, explanation: str) -> None:
        """Show a plain-language explanation for an application block decision."""
        self.status_var.set(f"Ứng dụng bị chặn: {application_name[:48]}")
        nid = (
            self._hwnd,
            0,
            self.win32gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — ứng dụng bị chặn",
            explanation[:240],
            8000,
            "OpenGuard Kids",
            self.win32gui.NIIF_WARNING,
        )
        shown = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Không hiển thị được giải thích chặn trong Windows.")

    def enqueue_block_notice(self, kind: str, subject: str, reason: str, rule_set_by: str) -> None:
        """Queue a notice from a worker thread for the Windows UI thread."""
        self._block_notice_queue.put((kind, subject, reason, rule_set_by))

    def _show_blocked_domain_notice(self, domain: str, reason: str, rule_set_by: str) -> None:
        explanation = format_block_explanation("website", domain, reason, rule_set_by)
        self.status_var.set(f"Website bị chặn: {domain[:48]}")
        nid = (
            self._hwnd,
            0,
            self.win32gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — website bị chặn",
            explanation[:240],
            8000,
            "OpenGuard Kids",
            self.win32gui.NIIF_WARNING,
        )
        shown = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Không hiển thị được giải thích chặn trong Windows.")

    def _window_proc(self, hwnd: int, message: int, wparam: int, lparam: int) -> int:
        con = self.win32con
        gui = self.win32gui
        if message == self._callback_message:
            if lparam in (con.WM_LBUTTONUP, con.WM_LBUTTONDBLCLK):
                self.show_window()
            elif lparam == con.WM_RBUTTONUP:
                menu = gui.CreatePopupMenu()
                gui.AppendMenu(menu, con.MF_STRING, 1001, "Mở trạng thái")
                gui.AppendMenu(menu, con.MF_STRING, 1002, "Thoát agent")
                position = gui.GetCursorPos()
                gui.SetForegroundWindow(hwnd)
                gui.TrackPopupMenu(menu, con.TPM_LEFTALIGN, position[0], position[1], 0, hwnd, None)
                gui.PostMessage(hwnd, con.WM_NULL, 0, 0)
            return 0
        if message == con.WM_COMMAND:
            command = self.win32api.LOWORD(wparam)
            if command == 1001:
                self.show_window()
            elif command == 1002:
                self.close()
            return 0
        if message == con.WM_DESTROY:
            gui.PostQuitMessage(0)
            return 0
        return gui.DefWindowProc(hwnd, message, wparam, lparam)

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()

    def hide_window(self) -> None:
        self.root.withdraw()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._icon_added:
            self.win32gui.Shell_NotifyIcon(
                self.win32gui.NIM_DELETE,
                (self._hwnd, 0),
            )
            self._icon_added = False
        self.win32gui.DestroyWindow(self._hwnd)
        self.root.destroy()

    def _request(self, path: str) -> dict[str, object]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{DEFAULT_PORT}{path}",
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=1.5) as response:
            raw = json.loads(response.read(16_384))
        if not isinstance(raw, dict):
            raise ValueError("Invalid local service response")
        return raw

    def _format_remaining(self) -> str:
        if self._remaining_deadline is None:
            return "Thời gian còn lại: chưa có chính sách"
        seconds = max(0, int(self._remaining_deadline - time.monotonic()))
        hours, rest = divmod(seconds, 3600)
        minutes, seconds = divmod(rest, 60)
        return f"Thời gian còn lại: {hours:02d}:{minutes:02d}:{seconds:02d}"

    def _tick(self) -> None:
        if self._closed:
            return
        now = time.monotonic()
        try:
            self.win32gui.PumpWaitingMessages()
        except self.win32gui.error:
            self.close()
            return
        if now >= self._next_icon_check:
            self._next_icon_check = now + 5
            try:
                modified = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, self._nid)
                if modified is not None and not modified:
                    added = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_ADD, self._nid)
                    if added is not None and not added:
                        self.status_var.set("Không hiển thị được biểu tượng; agent đang dừng.")
                        self.close()
                        return
                    self._icon_added = True
            except self.win32gui.error:
                self.status_var.set("Không hiển thị được biểu tượng; agent đang dừng.")
                self.close()
                return
        try:
            kind, subject, reason, rule_set_by = self._block_notice_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            if kind == "website":
                self._show_blocked_domain_notice(subject, reason, rule_set_by)
            elif kind == "application":
                message = format_block_explanation(kind, subject, reason, rule_set_by)
                self._show_blocked_application_notice(subject, message)
        if self.token and now >= self._next_poll:
            self._next_poll = now + 2
            try:
                status = self._request("/v1/status")
                remaining = status.get("remaining_seconds")
                if isinstance(remaining, int) and not isinstance(remaining, bool) and remaining >= 0:
                    self._remaining_deadline = now + remaining
                    warnings_enabled = status.get("demo_mode") or status.get("enforcement_enabled")
                    warning_remaining = remaining if warnings_enabled else None
                    due_warnings = self._quota_warning_tracker.update(
                        warning_remaining,
                        policy_revision=status.get("policy_revision"),
                    )
                    if warnings_enabled:
                        self._quota_warning_queue.extend(due_warnings)
                    else:
                        self._quota_warning_queue.clear()
                policy_status = status.get("policy_status")
                if policy_status == "limited_fail_open":
                    self.status_var.set("Policy chưa xác minh quá 7 ngày • fail-open giới hạn")
                elif policy_status == "cached_valid":
                    if status.get("server_connectivity") == "offline":
                        self.status_var.set("Mất kết nối máy chủ • đang dùng policy cache")
                    else:
                        self.status_var.set("Đang dùng policy cache đã xác minh gần nhất")
                elif status.get("demo_mode"):
                    self.status_var.set("Service cục bộ đang chạy • demo")
                else:
                    self.status_var.set("Service cục bộ đang chạy")
            except (OSError, ValueError, json.JSONDecodeError, urllib.error.URLError):
                self.status_var.set("Service chưa kết nối; đang hiển thị timer demo.")
        if self._demo_save_grace:
            if not self._demo_save_locked and self._demo_save_deadline is not None:
                seconds_left = max(0, int(self._demo_save_deadline - now + 0.999))
                if seconds_left > 0:
                    self.timer_var.set(f"Thời gian lưu bài còn lại: 00:{seconds_left // 60:02d}:{seconds_left % 60:02d}")
                else:
                    self._demo_save_locked = True
                    self._demo_save_close_deadline = now + 10
                    self.status_var.set("Đã hết 60 giây • trạng thái khóa (demo)")
                    self.timer_var.set("Quyền truy cập thông thường: ĐÃ KHÓA (DEMO)")
            elif self._demo_save_close_deadline is not None and now >= self._demo_save_close_deadline:
                self.close()
                return
            self.root.after(100, self._tick)
            return
        if self._quota_warning_queue and now >= self._next_quota_warning_at:
            warning_minutes = self._quota_warning_queue.pop(0)
            try:
                self._show_quota_warning(warning_minutes)
            except (self.win32gui.error, OSError):
                self.status_var.set("Không gửi được thông báo nhắc thời gian.")
            self._next_quota_warning_at = now + 9
        self.timer_var.set(self._format_remaining())
        self.root.after(100, self._tick)

    def run(self) -> None:
        self.root.mainloop()
        if not self._closed:
            self.close()


def main() -> None:
    args = set(sys.argv[1:])
    if "--enable-startup" in args:
        set_login_startup(True)
        print("Tray startup registered for the current user.")
        return
    if "--disable-startup" in args:
        set_login_startup(False)
        print("Tray startup removed for the current user.")
        return
    if "--demo-time-warnings" in args:
        application = TrayApplication()
        # Isolate the UI demonstration from service polling and policy state.
        application.token = ""
        warning_minutes = (10, 5, 1)

        def show_next_warning(index: int = 0) -> None:
            if index >= len(warning_minutes):
                application.root.after(1000, application.close)
                return
            minutes = warning_minutes[index]
            application.status_var.set(f"Thông báo nhắc {minutes} phút (demo)")
            application._show_quota_warning(minutes)
            application.root.after(9000, lambda: show_next_warning(index + 1))

        application.root.after(1000, show_next_warning)
        application.run()
        return
    if "--demo-save-grace" in args:
        TrayApplication(demo_save_grace=True).run()
        return
    if "--demo-blocked-app" in args:
        application = TrayApplication()
        application.token = ""
        application.root.after(
            1000,
            lambda: application._show_blocked_application_notice(
                "game-demo",
                format_block_explanation(
                    "application",
                    "game-demo",
                    "Ứng dụng nằm trong danh sách chặn thử.",
                    "Phụ huynh",
                ),
            ),
        )
        application.root.after(10000, application.close)
        application.run()
        return
    if "--demo-blocked-domain" in args:
        application = TrayApplication()
        application.token = ""
        application.root.after(
            1000,
            lambda: application._show_blocked_domain_notice(
                "blocked-demo.example",
                "Miền thử nằm trong danh sách chặn do phụ huynh cấu hình.",
                "Phụ huynh",
            ),
        )
        application.root.after(10000, application.close)
        application.run()
        return
    TrayApplication().run()


if __name__ == "__main__":
    main()
