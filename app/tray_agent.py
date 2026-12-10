"""Visible Windows tray application with a demo countdown and login startup."""

from __future__ import annotations

import json
import getpass
import os
import queue
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.local_channel import DEFAULT_PORT, token_path  # noqa: E402
from app.block_explanations import format_block_explanation  # noqa: E402
from app.schemas.events import is_second_level_domain  # noqa: E402
from app.time_warnings import QuotaWarningTracker, warning_text  # noqa: E402


APP_NAME = "OpenGuard Kids Tray"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "OpenGuardKidsTray"


def _open_tray_api(request: urllib.request.Request, *, timeout: float = 10):
    """Open the lab API with normal TLS verification and optional lab CA trust."""
    if urlsplit(request.full_url).scheme != "https":
        return urllib.request.urlopen(request, timeout=timeout)
    ca_file = os.environ.get("OPENGUARD_LAB_AGENT_CA_FILE", "").strip()
    context = ssl.create_default_context(cafile=ca_file or None)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return urllib.request.urlopen(request, timeout=timeout, context=context)


def enroll_for_extra_time_requests(base_url: str) -> tuple[str, str, str, str]:
    """Enroll this visible lab client; keep its device bearer only in memory."""
    base_url = base_url.rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise RuntimeError("OPENGUARD_LAB_AGENT_API_URL phải là URL http(s) hợp lệ")
    if parsed.scheme == "http" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("HTTP chỉ được dùng với API loopback; API từ xa cần HTTPS")
    code = getpass.getpass("Mã ghép đôi (không hiện khi nhập): ").strip()
    if not code:
        raise RuntimeError("Cần mã ghép đôi để liên kết thiết bị lab")
    request = urllib.request.Request(
        f"{base_url}/enroll",
        data=json.dumps(
            {"code": code, "device_fingerprint": {"platform": "windows", "agent_version": "0.1.0-lab"}}
        ).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with _open_tray_api(request, timeout=10) as response:
            enrolled = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Ghép thiết bị thất bại (HTTP {exc.code})") from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise RuntimeError(f"Không kết nối được API để ghép thiết bị ({reason})") from exc
    except (TimeoutError, OSError) as exc:
        raise RuntimeError(f"Không kết nối được API để ghép thiết bị ({exc})") from exc
    values = (
        enrolled.get("access_token"),
        enrolled.get("refresh_token"),
        enrolled.get("device_id"),
        enrolled.get("child_id"),
    )
    if not all(isinstance(value, str) and value for value in values):
        raise RuntimeError("API enrollment thiếu thông tin thiết bị")
    return values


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
    def __init__(
        self,
        *,
        demo_save_grace: bool = False,
        request_api_url: str | None = None,
        request_access_token: str | None = None,
        request_refresh_token: str | None = None,
        request_device_id: str | None = None,
        request_child_id: str | None = None,
        request_extra_time: bool = False,
        report_false_blocks: bool = False,
    ) -> None:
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
        self._request_api_url = request_api_url.rstrip("/") if request_api_url else None
        self._request_access_token = request_access_token
        self._request_refresh_token = request_refresh_token
        self._request_device_id = request_device_id
        self._request_child_id = request_child_id
        self._report_false_blocks = report_false_blocks
        self._request_result_queue: queue.Queue[tuple[bool, str]] = queue.Queue()
        self._false_block_result_queue: queue.Queue[tuple[bool, str]] = queue.Queue()
        self._parent_response_queue: queue.Queue[list[dict[str, object]]] = queue.Queue()
        self._parent_response_poll_active = False
        self._next_parent_response_poll = 0.0
        self._parent_response_ids_shown: set[str] = set()
        self._credential_refresh_queue: queue.Queue[tuple[str | None, str | None]] = queue.Queue()
        self._credential_refresh_active = False
        self._next_credential_refresh = time.monotonic() + 600
        self._request_pending: tuple[dict[str, object], str] | None = None
        self._request_active = False
        self._false_block_active = False
        self._current_blocked_domain: str | None = None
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
        self.root.geometry("410x325" if request_extra_time or report_false_blocks else "410x255")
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
        self.request_status_var = tk.StringVar(value="Thiết bị lab đã ghép; gửi yêu cầu tới phụ huynh.")
        self.request_button = None
        if request_extra_time and self._request_access_token:
            self.request_button = tk.Button(
                self.root,
                text="Xin thêm 15 phút",
                command=self._send_extra_time_request,
                state=tk.NORMAL,
            )
            self.request_button.pack(pady=(5, 2))
            tk.Label(self.root, textvariable=self.request_status_var, font=("Segoe UI", 9), wraplength=370).pack(pady=2)
        self.false_block_status_var = tk.StringVar(value="")
        self.false_block_button = None
        if self._report_false_blocks and self._request_access_token:
            self.false_block_button = tk.Button(
                self.root,
                text="Báo chặn nhầm website này",
                command=self._send_false_block_report,
                state=tk.DISABLED,
            )
            self.false_block_button.pack(pady=(5, 2))
            tk.Label(self.root, textvariable=self.false_block_status_var, font=("Segoe UI", 9), wraplength=370).pack(pady=2)
        self.parent_response_status_var = tk.StringVar(value="")
        if self._request_access_token:
            tk.Label(
                self.root,
                textvariable=self.parent_response_status_var,
                font=("Segoe UI", 9),
                wraplength=370,
            ).pack(pady=2)
        tk.Label(
            self.root,
            text="Bản học minh bạch • chỉ hiển thị trạng thái, chưa giám sát hay chặn.",
            wraplength=350,
            font=("Segoe UI", 8),
        ).pack(pady=(5, 8))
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

    def _send_extra_time_request(self) -> None:
        if not all((self._request_api_url, self._request_access_token, self._request_device_id, self._request_child_id)):
            self.request_status_var.set("Thiết bị chưa được ghép; chưa gửi yêu cầu nào.")
            return
        if self._request_active:
            return
        if self._request_pending is None:
            event = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "device_id": self._request_device_id,
                "child_id": self._request_child_id,
                "type": "unlock_request",
                "subject": "extra_time",
                "duration_sec": 900,
                "policy_id": None,
            }
            self._request_pending = (event, f"ogk-request-{uuid4().hex}")
        event, idempotency_key = self._request_pending
        self._request_active = True
        self.request_button.configure(state=self.tk.DISABLED)
        self.request_status_var.set("Đang gửi yêu cầu 15 phút…")

        def submit() -> None:
            try:
                request = urllib.request.Request(
                    f"{self._request_api_url}/events",
                    data=json.dumps({"events": [event]}).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {self._request_access_token}",
                        "Idempotency-Key": idempotency_key,
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    result = json.loads(response.read().decode("utf-8"))
                if result.get("accepted", 0) + result.get("duplicates", 0) != 1:
                    raise ValueError("API không xác nhận đã lưu yêu cầu")
                self._request_result_queue.put((True, "Đã gửi yêu cầu 15 phút tới phụ huynh; chưa được phê duyệt."))
            except urllib.error.HTTPError as exc:
                self._request_result_queue.put((False, f"API từ chối yêu cầu (HTTP {exc.code}); có thể thử lại."))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
                self._request_result_queue.put((False, "Chưa nhận được xác nhận từ API; bấm thử lại để gửi cùng yêu cầu."))

        threading.Thread(target=submit, name="OpenGuardExtraTimeRequest", daemon=True).start()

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
        # DNS filtering passes the matched canonical rule, not the full URL or query.
        self._current_blocked_domain = domain
        if self.false_block_button is not None:
            self.false_block_button.configure(state=self.tk.NORMAL)
            self.false_block_status_var.set(f"Miền để báo cáo: {domain}")
        explanation = format_block_explanation("website", domain, reason, rule_set_by)
        notice_text = (
            explanation[:165] + " Bấm thông báo hoặc biểu tượng khay để báo chặn nhầm."
            if self.false_block_button is not None
            else explanation[:240]
        )
        self.status_var.set(f"Website bị chặn: {domain[:48]}")
        nid = (
            self._hwnd,
            0,
            self.win32gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — website bị chặn",
            notice_text[:240],
            8000,
            "OpenGuard Kids",
            self.win32gui.NIIF_WARNING,
        )
        shown = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Không hiển thị được giải thích chặn trong Windows.")

    def _send_false_block_report(self) -> None:
        domain = self._current_blocked_domain
        if not all((self._request_api_url, self._request_access_token, domain)):
            self.false_block_status_var.set("Chưa có kết nối thiết bị lab hoặc miền bị chặn.")
            return
        if not is_second_level_domain(domain):
            self.false_block_status_var.set("Miền báo cáo không hợp lệ; chưa gửi dữ liệu.")
            return
        if self._false_block_active:
            return
        self._false_block_active = True
        self.false_block_button.configure(state=self.tk.DISABLED)
        self.false_block_status_var.set("Đang gửi yêu cầu xem lại cho phụ huynh…")

        def submit() -> None:
            try:
                request = urllib.request.Request(
                    f"{self._request_api_url}/reports/false-block",
                    data=json.dumps({"domain": domain}).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {self._request_access_token}",
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    result = json.loads(response.read().decode("utf-8"))
                if not isinstance(result.get("report_id"), str) or result.get("status") != "pending":
                    raise ValueError("API không xác nhận đã lưu báo cáo")
                self._false_block_result_queue.put((True, f"Đã gửi báo cáo miền {domain} tới phụ huynh."))
            except urllib.error.HTTPError as exc:
                self._false_block_result_queue.put((False, f"API từ chối báo cáo (HTTP {exc.code}); có thể thử lại."))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
                self._false_block_result_queue.put((False, "Chưa nhận được xác nhận từ API; bấm thử lại để gửi."))

        threading.Thread(target=submit, name="OpenGuardFalseBlockReport", daemon=True).start()

    def _poll_parent_responses(self) -> None:
        if not all((self._request_api_url, self._request_access_token)):
            self._parent_response_queue.put([])
            return

        def poll() -> None:
            try:
                request = urllib.request.Request(
                    f"{self._request_api_url}/requests/responses",
                    headers={
                        "Authorization": f"Bearer {self._request_access_token}",
                        "Accept": "application/json",
                    },
                )
                with urllib.request.urlopen(request, timeout=4) as response:
                    result = json.loads(response.read().decode("utf-8"))
                responses = result.get("responses", []) if isinstance(result, dict) else []
                self._parent_response_queue.put(
                    [item for item in responses if isinstance(item, dict)]
                    if isinstance(responses, list)
                    else []
                )
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
                self._parent_response_queue.put([])

        threading.Thread(target=poll, name="OpenGuardParentResponsePoll", daemon=True).start()

    def _refresh_lab_credentials(self) -> None:
        def refresh() -> None:
            try:
                request = urllib.request.Request(
                    f"{self._request_api_url}/device/refresh",
                    data=json.dumps({"refresh_token": self._request_refresh_token}).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    result = json.loads(response.read().decode("utf-8"))
                access_token = result.get("access_token")
                refresh_token = result.get("refresh_token")
                if not isinstance(access_token, str) or not isinstance(refresh_token, str):
                    raise ValueError("API không trả credential mới hợp lệ")
                self._credential_refresh_queue.put((access_token, refresh_token))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
                self._credential_refresh_queue.put((None, None))

        threading.Thread(target=refresh, name="OpenGuardDeviceTokenRefresh", daemon=True).start()

    def _acknowledge_parent_response(self, decision_id: str) -> None:
        def acknowledge() -> None:
            try:
                request = urllib.request.Request(
                    f"{self._request_api_url}/requests/responses/{decision_id}/ack",
                    headers={"Authorization": f"Bearer {self._request_access_token}"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=4):
                    pass
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                # The unacknowledged response will be returned on the next poll.
                return

        threading.Thread(target=acknowledge, name="OpenGuardParentResponseAck", daemon=True).start()

    def _display_parent_response(self, item: dict[str, object]) -> None:
        decision_id = item.get("decision_id")
        message = item.get("message")
        if not isinstance(decision_id, str) or not isinstance(message, str):
            return
        if decision_id in self._parent_response_ids_shown:
            self._acknowledge_parent_response(decision_id)
            return
        self.parent_response_status_var.set(message)
        nid = (
            self._hwnd,
            0,
            self.win32gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — phản hồi phụ huynh",
            message[:240],
            8000,
            "OpenGuard Kids",
            self.win32gui.NIIF_INFO,
        )
        try:
            shown = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, nid)
        except (self.win32gui.error, OSError):
            shown = False
        if shown is not False:
            self._parent_response_ids_shown.add(decision_id)
            self._acknowledge_parent_response(decision_id)

    def _window_proc(self, hwnd: int, message: int, wparam: int, lparam: int) -> int:
        con = self.win32con
        gui = self.win32gui
        if message == self._callback_message:
            balloon_click = getattr(con, "NIN_BALLOONUSERCLICK", con.WM_USER + 5)
            if lparam in (con.WM_LBUTTONUP, con.WM_LBUTTONDBLCLK, balloon_click):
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
        if self._request_access_token and now >= self._next_parent_response_poll:
            self._next_parent_response_poll = now + 3
            if not self._parent_response_poll_active:
                self._parent_response_poll_active = True
                self._poll_parent_responses()
        if (
            self._request_access_token
            and self._request_refresh_token
            and now >= self._next_credential_refresh
            and not self._credential_refresh_active
        ):
            self._credential_refresh_active = True
            self._next_credential_refresh = now + 30
            self._refresh_lab_credentials()
        try:
            access_token, refresh_token = self._credential_refresh_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._credential_refresh_active = False
            if access_token and refresh_token:
                self._request_access_token = access_token
                self._request_refresh_token = refresh_token
                self._next_credential_refresh = time.monotonic() + 600
                self._next_parent_response_poll = 0.0
            else:
                self.parent_response_status_var.set("Không làm mới được kết nối agent; sẽ thử lại.")
        try:
            parent_responses = self._parent_response_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._parent_response_poll_active = False
            for response in parent_responses:
                self._display_parent_response(response)
        try:
            request_ok, request_message = self._request_result_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._request_active = False
            self.request_status_var.set(request_message)
            if request_ok:
                self._request_pending = None
            if self.request_button is not None:
                self.request_button.configure(state=self.tk.NORMAL)
        try:
            report_ok, report_message = self._false_block_result_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._false_block_active = False
            self.false_block_status_var.set(report_message)
            if self.false_block_button is not None:
                self.false_block_button.configure(state=self.tk.DISABLED if report_ok else self.tk.NORMAL)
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
    if "--request-extra-time" in args or "--report-false-block" in args:
        api_url = os.environ.get("OPENGUARD_LAB_AGENT_API_URL", "").strip()
        if not api_url:
            raise SystemExit("Hãy đặt OPENGUARD_LAB_AGENT_API_URL trước khi chạy lab client.")
        try:
            access_token, refresh_token, device_id, child_id = enroll_for_extra_time_requests(api_url)
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from exc
        print(f"Thiết bị lab đã ghép: {device_id}. Credential chỉ giữ trong bộ nhớ, không in/lưu ra đĩa.")
        application = TrayApplication(
            request_api_url=api_url,
            request_access_token=access_token,
            request_refresh_token=refresh_token,
            request_device_id=device_id,
            request_child_id=child_id,
            request_extra_time="--request-extra-time" in args,
            report_false_blocks="--report-false-block" in args,
        )
        if "--demo-blocked-domain" in args:
            application.root.after(
                1000,
                lambda: application._show_blocked_domain_notice(
                    "blocked-demo.example",
                    "Miền thử nằm trong danh sách chặn do phụ huynh cấu hình.",
                    "Phụ huynh",
                ),
            )
        application.run()
        return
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
