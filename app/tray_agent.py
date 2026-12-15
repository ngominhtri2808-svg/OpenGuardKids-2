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
from app.dns_filter import REVIEW_RULE_SET_BY  # noqa: E402
from app.schemas.events import is_second_level_domain  # noqa: E402
from app.time_warnings import QuotaWarningTracker, warning_text  # noqa: E402
from app.windows_activity import WindowsActivitySource  # noqa: E402


APP_NAME = "OpenGuard Kids Tray"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "OpenGuardKidsTray"


class _LocalRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _LocalRedirectHandler())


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



BLOCK_WINDOW_REPEAT_SECONDS = 30 * 60
# Explorer may be busy or restarting. Shorter than the service's 30-second limit without a tray.
ICON_RETRY_SECONDS = 15
ICON_TIP = "OpenGuard Kids — đang hiện diện"
SAVED_PAGE_TEXT = "Nếu trang vẫn hiện ra, đó là bản cũ trình duyệt đã lưu trước khi bị chặn và sẽ tự hết hạn."
WEB_FILTER_TEXT = {
    "other_account": "Lọc web đang tắt vì còn tài khoản khác đăng nhập trên máy này.",
    "unavailable": "Lọc web chưa chạy được trên máy này. Em nhờ bố mẹ kiểm tra nhé.",
}

# Native equivalents of the child web tokens (static/css/tokens.css).
_CHILD_THEME = {
    "bg": "#061525",
    "card": "#0d2238",
    "ink": "#f1f5f9",
    "muted": "#a9bdd2",
    "line": "#254861",
    "primary": "#00d4ff",
    "primary_strong": "#67e8ff",
    "primary_soft": "#0a3953",
    "on_primary": "#031627",
    "disabled": "#25445e",
    "sun": "#ffcc77",
}
# Sizes ending in "p" are points, so Tk scales them with the display like it scales fonts.
_SECONDARY_BUTTON = {
    "bg": _CHILD_THEME["card"], "fg": _CHILD_THEME["primary_strong"],
    "activebackground": _CHILD_THEME["primary_soft"], "activeforeground": _CHILD_THEME["primary_strong"],
    "disabledforeground": _CHILD_THEME["muted"], "highlightthickness": 2,
    "highlightbackground": _CHILD_THEME["line"], "padx": "6p", "pady": "5p",
}
_LINK_BUTTON = {
    "bg": _CHILD_THEME["bg"], "fg": _CHILD_THEME["primary"], "activebackground": _CHILD_THEME["bg"],
    "activeforeground": _CHILD_THEME["ink"], "font": ("Segoe UI", 9, "underline"), "pady": "2p",
}
ICON_FILE = ROOT / "app" / "openguard.ico"
# The installer registers the name and icon Windows shows for this ID (install_agent.ps1).
APP_USER_MODEL_ID = "OpenGuardKids.Tray"


def set_app_identity() -> None:
    """Show OpenGuard, not Python, on the taskbar and in Windows notifications."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_USER_MODEL_ID))
    except (AttributeError, ImportError, OSError):
        pass


def enable_dpi_awareness() -> None:
    """Draw sharp text on 125–200 % displays instead of letting Windows stretch the window."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, ImportError, OSError):
        pass


def _apply_child_theme(root) -> None:
    """Set default widget colours before any widget is created."""
    c = _CHILD_THEME
    root.configure(bg=c["bg"])
    try:
        root.iconbitmap(default=str(ICON_FILE))
    except Exception:
        pass  # A missing icon must never stop the tray.
    for pattern, value in (
        ("*Background", c["bg"]),
        ("*Foreground", c["ink"]),
        ("*Font", ("Segoe UI", 10)),
        ("*Button.Background", c["primary"]),
        ("*Button.Foreground", c["on_primary"]),
        ("*Button.activeBackground", c["primary_strong"]),
        ("*Button.activeForeground", c["on_primary"]),
        ("*Button.disabledForeground", c["muted"]),
        ("*Button.relief", "flat"),
        ("*Button.borderWidth", 0),
        # The ring shows which button the keyboard is on.
        ("*Button.highlightThickness", 2),
        ("*Button.highlightBackground", c["bg"]),
        ("*Button.highlightColor", c["primary"]),
        ("*Button.padX", "12p"),
        ("*Button.padY", "4p"),
        ("*Button.cursor", "hand2"),
        ("*Button.Font", ("Segoe UI", 10, "bold")),
        ("*Entry.Background", c["card"]),
        ("*Entry.insertBackground", c["ink"]),
        ("*Entry.relief", "flat"),
        ("*Entry.highlightThickness", 2),
        ("*Entry.highlightBackground", c["muted"]),
        ("*Entry.highlightColor", c["primary"]),
    ):
        root.option_add(pattern, value)
    root.bind_class("Button", "<Return>", lambda event: event.widget.invoke())


def split_timer_text(text: str) -> tuple[str, str]:
    """Split "caption: 00:10:00" or "caption: 30 giây" so the figure can be shown large."""
    caption, separator, value = text.partition(": ")
    if separator and value[:1].isdigit():
        return caption, value
    return text, ""


def remaining_fraction(status: dict[str, object] | None) -> float | None:
    """Share of today's time still left, or None when there is no running limit to draw."""
    if not status or status.get("parent_lock") or status.get("schedule_lock_due"):
        return None
    limit, remaining = status.get("limit_seconds"), status.get("remaining_seconds")
    if type(limit) is not int or type(remaining) is not int or limit <= 0:
        return None
    return min(1.0, max(0.0, remaining / limit))


def child_report_app_name(name: str) -> str:
    """Display familiar app names while keeping unknown program names recognizable."""
    friendly = {
        "calc.exe": "Máy tính",
        "calculatorapp.exe": "Máy tính",
        "chrome.exe": "Google Chrome",
        "msedge.exe": "Microsoft Edge",
        "mspaint.exe": "Paint",
        "notepad.exe": "Notepad",
        "powerpnt.exe": "PowerPoint",
        "winword.exe": "Microsoft Word",
    }
    return friendly.get(name.casefold(), name.removesuffix(".exe"))


_ACTIVITY_ICONS = ("apps", "globe", "book", "chrome", "word", "edge", "youtube", "wiki")
_ACTIVITY_ICON_FILE = Path(__file__).with_name("activity-icons.png")


def child_activity_icon(value: str, *, website: bool = False) -> str:
    key = value.strip().casefold()
    if website:
        if key in {"youtu.be", "youtube.com"} or key.endswith(".youtube.com"):
            return "youtube"
        if key == "wikipedia.org" or key.endswith(".wikipedia.org"):
            return "wiki"
        return "globe"
    return {
        "chrome.exe": "chrome", "google chrome": "chrome", "winword.exe": "word", "microsoft word": "word",
        "msedge.exe": "edge", "microsoft edge": "edge", "notepad.exe": "book", "notepad": "book",
    }.get(key, "apps")


def child_request_title(item: dict[str, object]) -> str:
    """Name the site or task; an extra-time request already says everything in its kind."""
    subject = item.get("subject")
    return f"{item['kind']}: {subject}" if subject and item["kind"] in {"Báo chặn nhầm", "Nhiệm vụ"} else str(item["kind"])


def child_report_sections(report: dict[str, object], *, friendly_app_names: bool = False) -> tuple[str, ...]:
    """Format the five read-only activity sections from the server report."""
    status = {"approved": "bố mẹ đồng ý", "rejected": "bố mẹ chưa đồng ý"}

    def section(title: str, rows: list[str], empty: str) -> str:
        return "\n".join([title, *(f"  • {row}" for row in rows or [empty])])

    changes = [
        f"{item['created_at']} — {item['change']}\n    Trước: {item['before']}\n    Sau: {item['after']}"
        for item in report["changes"]
    ]
    return (
        section(f"Ứng dụng em dùng nhiều · từ {report['since']}",
                [f"{child_report_app_name(item['name']) if friendly_app_names else item['name']} — {item['duration']}"
                 for item in report["apps"]], "Chưa ghi nhận ứng dụng nào."),
        section(f"Trang web em mở nhiều · từ {report['since']}",
                [f"{item['name']} — em đã mở {item['count']} lần" for item in report["domains"]],
                "Chưa ghi nhận trang web nào."),
        section(f"Máy đã tạm chặn {report['blocked_apps']} lần mở ứng dụng và {report['blocked_domains']} lần mở trang web",
                [f"{item['subject']}\n    {item['occurred_at']}" for item in report["blocks"]],
                "Chưa có ứng dụng hay trang web nào bị tạm chặn."),
        section("Bố mẹ trả lời em",
                [f"{child_request_title(item)}: {status.get(item['status'], 'đang chờ bố mẹ xem')}\n    {item['requested_at']}"
                 for item in report["requests"]], "Em chưa gửi yêu cầu nào."),
        section("Bố mẹ đã thay đổi gì", changes, "Chưa có thay đổi."),
    )


def child_report_text(report: dict[str, object]) -> str:
    return "\n\n".join((
        f"Hôm nay ({report['date']}) em đã dùng ứng dụng {report['today']}.",
        *child_report_sections(report),
        "Bố mẹ cũng thấy những số liệu này. Nếu có điều gì chưa đúng, em hãy nói với bố mẹ.",
    ))


def exit_refusal_text(result: dict[str, object]) -> str:
    """Explain to the child why the tray did not exit."""
    reason = result.get("reason")
    if reason == "code_required":
        return "Nhờ bố mẹ nhập mã."
    if reason == "wrong_code":
        return f"Mã chưa đúng. Còn {result.get('attempts_left')} lần thử."
    if reason == "too_many_attempts":
        minutes = max(1, (int(result.get("retry_after") or 60) + 59) // 60)
        return f"Nhập sai nhiều lần. Thử lại sau {minutes} phút."
    return "Chưa kiểm tra được mã. Thử lại sau ít giây."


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
        modern_window: bool = False,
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
        self._managed_requests = not demo_save_grace and not request_api_url
        self._activity = WindowsActivitySource()
        self._service_status: dict[str, object] | None = None
        self._request_api_url = request_api_url.rstrip("/") if request_api_url else None
        self._request_access_token = request_access_token
        self._request_refresh_token = request_refresh_token
        self._request_device_id = request_device_id
        self._request_child_id = request_child_id
        self._report_false_blocks = report_false_blocks
        self._request_result_queue: queue.Queue[tuple[bool, str]] = queue.Queue()
        self._false_block_result_queue: queue.Queue[tuple[bool, str]] = queue.Queue()
        self._reward_task_result_queue: queue.Queue[tuple[str, str | None]] = queue.Queue()
        self._reward_task_choices: queue.Queue[list[tuple[str, str, int, str]]] = queue.Queue()
        self._reward_task_active = False
        self._next_reward_list_poll = 0.0
        self._reward_page = 0
        self._reward_tasks: list[tuple[str, str, int, str]] = []
        # Submitted task awaiting the parent's decision: (task_id, title, minutes).
        self._reward_task_pending: tuple[str, str, int] | None = None
        self._reward_note = ""
        self.next_note = ""  # Optional words the child typed for the next action.
        self._reward_status_queue: queue.Queue[str | None] = queue.Queue()
        self._reward_status_active = False
        self._next_reward_status_poll = 0.0
        self._parent_response_queue: queue.Queue[list[dict[str, object]]] = queue.Queue()
        self._recipient_queue: queue.Queue[str] = queue.Queue()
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
        _apply_child_theme(self.root)
        self.root.title("OpenGuard Kids")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        initial_status = (
            "Đang kết nối OpenGuard trên máy này…"
            if self.token
            else "OpenGuard trên máy này chưa kết nối."
        )
        self.status_var = tk.StringVar(value=initial_status)
        self.timer_var = tk.StringVar(value="Chưa biết thời gian còn lại.")
        if demo_save_grace:
            self.status_var.set("Hạn mức demo đã hết • còn 60 giây để lưu bài")
            self.timer_var.set("Thời gian lưu bài còn lại: 00:01:00")
        shell = tk.Frame(self.root)
        shell.pack(padx="16p", pady=("12p", "10p"), fill="both")
        tk.Label(shell, text="OpenGuard Kids", font=("Segoe UI", 12, "bold"),
                 fg=_CHILD_THEME["primary_strong"]).pack(anchor="w", pady=(0, "8p"))
        navigation = tk.Frame(shell)
        navigation.pack(fill=tk.X, pady=(0, "8p"))
        navigation.columnconfigure((0, 1, 2), weight=1, uniform="child-tabs")
        self._pages = {key: tk.Frame(shell) for key in ("home", "requests", "notices")}
        self._page_buttons = {}
        for column, (key, label) in enumerate(zip(self._pages, ("Trang chính", "Yêu cầu", "Thông báo"), strict=True)):
            button = tk.Button(navigation, text=label, command=lambda key=key: self._show_child_page(key),
                               **_SECONDARY_BUTTON)
            button.grid(row=0, column=column, sticky="ew", padx=2)
            self._page_buttons[key] = button
        for page in self._pages.values():
            page.columnconfigure(0, minsize="278p", weight=1)
        body = self._body = self._pages["home"]
        requests = self._pages["requests"]
        notices = self._pages["notices"]
        self._child_page_heading(requests, "Nhờ bố mẹ giúp", "Em muốn xin thêm giờ hay báo một vấn đề?")
        self._recipient = "Bố mẹ"
        self._recipient_text = tk.StringVar(value=f"Gửi cho {self._recipient}")
        tk.Label(requests, textvariable=self._recipient_text, wraplength="246p", justify="left",
                 fg=_CHILD_THEME["primary_strong"]).grid(row=1, column=0, sticky="w")
        self._child_page_heading(notices, "Thông báo của em", "Xem tin mới và câu trả lời của bố mẹ.")
        self._build_child_header(body)
        self._build_timer_card(body, row=2)
        self.parent_response_status_var = tk.StringVar(value="")
        tk.Label(notices, textvariable=self.status_var, justify="left", wraplength="246p",
                 bg=_CHILD_THEME["card"], padx="12p", pady="10p").grid(row=1, column=0, sticky="ew", pady="8p")
        self._status_line(notices, self.parent_response_status_var, row=2, bold=True)
        tk.Button(body, text="Xem thông báo", command=lambda: self._show_child_page("notices"),
                  **_SECONDARY_BUTTON).grid(row=8, column=0, sticky="ew", pady=(4, 0))

        self.request_status_var = tk.StringVar(value="")
        self.request_button = None
        if (request_extra_time and self._request_access_token) or self._managed_requests:
            self.request_button = tk.Button(
                requests,
                text="Xin thêm 15 phút",
                font=("Segoe UI", 12, "bold"),
                pady="7p",
                command=self._send_extra_time_request,
                state=tk.DISABLED if self._managed_requests else tk.NORMAL,
            )
            self.request_button.grid(row=2, column=0, sticky="ew", pady=("8p", "3p"))
            self._status_line(requests, self.request_status_var, row=3)
            tk.Button(body, text="Nhờ bố mẹ giúp", command=lambda: self._show_child_page("requests"),
                      font=("Segoe UI", 12, "bold"), pady="7p").grid(row=11, column=0, sticky="ew", pady=("8p", 0))
        self.reward_task_status_var = tk.StringVar(value="")
        self._report_window = None
        self._block_window = None
        self._block_window_kind: str | None = None
        self._block_domain_shown: dict[str, float] = {}
        self._report_active = False
        self._report_queue: queue.Queue[tuple[tuple[str, str, tuple[str, ...]], tuple[list[str], ...]]] = queue.Queue()
        self.report_button = None
        if self._managed_requests:
            tasks = tk.LabelFrame(body, text="Nhiệm vụ của em", padx="8p", pady="4p")
            tasks.grid(row=5, column=0, sticky="ew", pady=(4, 0))
            tk.Button(tasks, text="Tải lại nhiệm vụ", command=self._open_reward_tasks,
                      **_LINK_BUTTON).pack(anchor="e")
            self.reward_task_rows = tk.Frame(tasks)
            self.reward_task_rows.pack(fill=tk.X)
            tk.Label(self.reward_task_rows, text="Đang chờ kết nối để xem nhiệm vụ…").pack(anchor="w")
            self.report_button = tk.Button(
                body, text="Xem em đã dùng gì hôm nay", command=self._open_child_report, state=tk.DISABLED,
                **_SECONDARY_BUTTON)
            self.report_button.grid(row=6, column=0, sticky="ew", pady=(4, 0))
            self._status_line(body, self.reward_task_status_var, row=7)

        # Reporting a wrong block stays folded until a website is blocked or the child opens it.
        self.false_block_status_var = tk.StringVar(value="")
        self.false_block_button = None
        self.false_block_domain_var = tk.StringVar(value="")
        self._false_block_link = None
        self._false_block_panel = None
        if (self._report_false_blocks and self._request_access_token) or self._managed_requests:
            self._false_block_link = tk.Button(
                requests, text="Nhờ bố mẹ xem lại một trang web", command=self._open_false_block_panel, **_LINK_BUTTON)
            self._false_block_link.grid(row=8, column=0, pady=(2, 0))
            panel = self._false_block_panel = tk.Frame(
                requests, bg=_CHILD_THEME["card"], highlightthickness=1, highlightbackground=_CHILD_THEME["line"], padx="10p", pady="8p")
            panel.grid(row=9, column=0, sticky="ew", pady=(6, 2))
            panel.columnconfigure(0, weight=1)
            tk.Label(panel, text="Báo trang web bị chặn nhầm", font=("Segoe UI", 10, "bold"),
                     bg=_CHILD_THEME["card"]).grid(row=0, column=0, sticky="w")
            if self._managed_requests:
                tk.Label(panel, text="Địa chỉ trang, ví dụ example.org", font=("Segoe UI", 9), bg=_CHILD_THEME["card"],
                         fg=_CHILD_THEME["muted"]).grid(row=1, column=0, sticky="w")
                tk.Entry(panel, textvariable=self.false_block_domain_var).grid(
                    row=2, column=0, sticky="ew", pady="3p", ipady="3p")
            self.false_block_button = tk.Button(
                panel, text="Gửi cho bố mẹ", command=self._send_false_block_report, state=tk.DISABLED,
                **{**_SECONDARY_BUTTON, "bg": _CHILD_THEME["primary_soft"]})
            self.false_block_button.grid(row=3, column=0, sticky="ew", pady=(2, 0))
            self._status_line(panel, self.false_block_status_var, row=4, bg=_CHILD_THEME["card"])
            panel.grid_remove()
        tk.Label(
            body,
            text="OpenGuard tính giờ, ghi tên ứng dụng và tên miền. Nội dung em xem hay gõ vẫn riêng tư.",
            wraplength="266p",
            justify="center",
            font=("Segoe UI", 9),
            fg=_CHILD_THEME["muted"],
        ).grid(row=10, column=0, pady=(10, 0))
        self._show_child_page("home")
        self._closed = False
        self._exit_dialog = None
        self._exit_message_var = None
        self._exit_check_active = False
        self._exit_result_queue: queue.Queue[dict[str, object]] = queue.Queue()
        self._block_notice_queue: queue.Queue[tuple[str, str, str, str]] = queue.Queue()
        self._icon_added = False
        # Keep the tray UI test independent from the channel and store tasks.
        # A live service policy replaces this local demo countdown when available.
        self._remaining_deadline: float | None = None if self._managed_requests else time.monotonic() + 3600
        self._quota_warning_tracker = QuotaWarningTracker()
        self._quota_warning_queue: list[int] = []
        self._next_quota_warning_at = 0.0
        self._save_grace_visible = False
        self._windows_lock_attempted = False
        self._windows_lock_confirmed = False
        self._next_windows_lock_attempt = 0.0
        self._next_poll = 0.0
        self._next_icon_check = 0.0
        self._icon_missing_since: float | None = None
        self._web = None
        self._setup_tray_icon()
        if modern_window and self._managed_requests:
            from app.tray_web import web_window

            self._web = web_window(self, shell)  # None keeps the Tk pages built above.
        self._show_startup_notice()
        self.root.after(100, self._tick)

    def _status_line(self, parent, variable, *, row: int, bold: bool = False, bg: str | None = None) -> None:
        """A message row that takes no space while its text is empty."""
        label = self.tk.Label(
            parent, textvariable=variable, wraplength="260p", justify="center", bg=bg or _CHILD_THEME["bg"],
            font=("Segoe UI", 9, "bold") if bold else ("Segoe UI", 9),
        )
        label.grid(row=row, column=0, pady=(1, 4))

        def refresh(*_args: object) -> None:
            if variable.get():
                label.grid()
            else:
                label.grid_remove()

        variable.trace_add("write", refresh)
        refresh()

    def _build_child_header(self, parent) -> None:
        tk = self.tk
        theme = _CHILD_THEME
        hero = tk.Frame(parent, bg=theme["card"], highlightthickness=1, highlightbackground=theme["line"],
                        padx="10p", pady="8p")
        hero.grid(row=1, column=0, sticky="ew")
        hero.columnconfigure(0, weight=1)
        tk.Label(hero, text="Xin chào, bạn nhỏ!", bg=theme["card"],
                 font=("Segoe UI", 15, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(hero, textvariable=self.status_var, font=("Segoe UI", 9), fg=theme["muted"], bg=theme["card"],
                 wraplength="180p", justify="left").grid(row=1, column=0, sticky="w", pady=("2p", 0))
        shield = tk.Canvas(hero, width="58p", height="54p", bg=theme["card"], highlightthickness=0)
        shield.grid(row=0, column=1, rowspan=2, padx=(6, 0))
        unit = shield.winfo_fpixels("1p")

        def points(*values):
            return tuple(value * unit for value in values)

        shield.create_oval(*points(3, 2, 55, 53), fill=theme["primary_soft"], outline="")
        shield.create_polygon(*points(29, 5, 47, 13, 46, 31, 39, 42, 29, 49, 19, 42, 12, 31, 11, 13),
                              fill="#123d70", outline=theme["primary"], width=2 * unit)
        shield.create_line(*points(22, 27, 27, 32, 36, 22), fill=theme["primary_strong"], width=3 * unit)

    def _child_page_heading(self, page, title: str, description: str) -> None:
        heading = self.tk.Frame(page)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, "4p"))
        self.tk.Label(heading, text=title, font=("Segoe UI", 15, "bold")).pack(anchor="w")
        self.tk.Label(heading, text=description, fg=_CHILD_THEME["muted"]).pack(anchor="w")

    def _show_child_page(self, selected: str) -> None:
        for key, page in self._pages.items():
            if key == selected:
                page.pack(fill=self.tk.BOTH, expand=True)
            else:
                page.pack_forget()
            self._page_buttons[key].configure(
                bg=_CHILD_THEME["primary_soft"] if key == selected else _CHILD_THEME["card"],
            )

    def _build_timer_card(self, parent, *, row: int) -> None:
        tk = self.tk
        card = tk.Frame(parent, bg=_CHILD_THEME["card"], highlightthickness=1, highlightbackground=_CHILD_THEME["line"],
                        padx="12p", pady="12p")
        card.grid(row=row, column=0, sticky="ew", pady=("8p", "8p"))
        card.columnconfigure(1, weight=1)
        tk.Label(card, text="Giờ dùng máy hôm nay", bg=_CHILD_THEME["card"],
                 fg=_CHILD_THEME["primary_strong"], font=("Segoe UI", 11, "bold")).grid(
                     row=0, column=0, columnspan=2, sticky="w", pady=(0, "6p"))
        self._timer_caption_var = tk.StringVar()
        self._timer_value_var = tk.StringVar()
        caption = tk.Label(card, textvariable=self._timer_caption_var, bg=_CHILD_THEME["card"], wraplength="146p",
                           justify="left")
        caption.grid(row=1, column=1, sticky="sw", padx=("10p", 0))
        value = tk.Label(card, textvariable=self._timer_value_var, font=("Segoe UI", 22, "bold"),
                         bg=_CHILD_THEME["card"], fg=_CHILD_THEME["primary"])
        value.grid(row=2, column=1, sticky="nw", padx=("10p", 0))
        self._quota_detail = tk.StringVar()
        tk.Label(card, textvariable=self._quota_detail, bg=_CHILD_THEME["card"], fg=_CHILD_THEME["muted"],
                 font=("Segoe UI", 9), justify="left").grid(row=3, column=1, sticky="w", padx=("10p", 0))
        self._progress = tk.Canvas(card, height="86p", width="86p", bg=_CHILD_THEME["card"], highlightthickness=0)
        low, high = (self._progress.winfo_fpixels(points) for points in ("6p", "80p"))
        bounds = (low, low, high, high)
        stroke = self._progress.winfo_fpixels("6p")
        self._progress.create_oval(*bounds, width=stroke, outline=_CHILD_THEME["line"])
        self._progress_fill = self._progress.create_arc(*bounds, width=stroke, start=90, style=tk.ARC)
        self._progress_label = self._progress.create_text((low + high) / 2, (low + high) / 2,
                                                          fill=_CHILD_THEME["muted"], font=("Segoe UI", 12, "bold"))
        self._progress.grid(row=1, column=0, rowspan=3, sticky="w")

        def refresh(*_args: object) -> None:
            label, number = split_timer_text(self.timer_var.get())
            self._timer_caption_var.set(label)
            self._timer_value_var.set(number)
            caption.configure(font=("Segoe UI", 10) if number else ("Segoe UI", 13, "bold"))
            if number:
                value.grid()
            else:
                value.grid_remove()

        self.timer_var.trace_add("write", refresh)
        refresh()

    def _update_progress(self) -> None:
        fraction = remaining_fraction(self._service_status)
        status = self._service_status or {}
        limit, remaining = status.get("limit_seconds"), status.get("remaining_seconds")
        if type(limit) is int and type(remaining) is int:
            detail = f"Em đã dùng {max(0, limit - remaining) // 60} phút\nHôm nay em có {limit // 60} phút"
        else:
            detail = ""
        if detail != self._quota_detail.get():
            self._quota_detail.set(detail)
        self._progress.itemconfigure(self._progress_label, text="—" if fraction is None else f"{fraction:.0%}")
        self._progress.itemconfigure(
            self._progress_fill, state="hidden" if not fraction else "normal",
            extent=-min(359.99, 360 * (fraction or 0)),
            outline=_CHILD_THEME["sun"] if fraction is not None and fraction <= 0.1 else _CHILD_THEME["primary"],
        )

    def _open_false_block_panel(self, *, select_page: bool = True) -> None:
        if self._false_block_panel is not None:
            if select_page:
                self._show_child_page("requests")
                if self._web is not None:
                    self._web.open_block_report(self.false_block_domain_var.get())
            self._false_block_link.grid_remove()
            self._false_block_panel.grid()

    def _take_note(self) -> dict[str, str]:
        """Use the words the child typed for the action being sent, once."""
        note, self.next_note = " ".join(self.next_note.split())[:200], ""
        return {"note": note} if note else {}

    def _send_extra_time_request(self) -> None:
        if self._managed_requests:
            if self._request_active:
                return
            self._request_active = True
            self.request_button.configure(state=self.tk.DISABLED)
            payload = {"action": "extra_time", **self._take_note()}

            def queue_request() -> None:
                try:
                    result = self._request("/v1/requests", payload)
                    if result.get("queued") is not True:
                        raise ValueError("Service did not queue the request")
                    self._request_result_queue.put((True, "Đã ghi yêu cầu 15 phút. Máy sẽ gửi cho bố mẹ khi có mạng."))
                except (OSError, ValueError):
                    self._request_result_queue.put((False, "Chưa gửi được yêu cầu. Em thử lại nhé."))

            threading.Thread(target=queue_request, name="OpenGuardExtraTimeRequest", daemon=True).start()
            return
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
                with _open_tray_api(request, timeout=5) as response:
                    result = json.loads(response.read().decode("utf-8"))
                if result.get("accepted", 0) + result.get("duplicates", 0) != 1:
                    raise ValueError("API không xác nhận đã lưu yêu cầu")
                self._request_result_queue.put((True, f"Đã gửi yêu cầu thêm 15 phút. Đang chờ {self._recipient} xem."))
            except urllib.error.HTTPError as exc:
                self._request_result_queue.put((False, f"API từ chối yêu cầu (HTTP {exc.code}); có thể thử lại."))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
                self._request_result_queue.put((False, f"Chưa nhận được xác nhận từ API ({exc}); có thể thử lại."))

        threading.Thread(target=submit, name="OpenGuardExtraTimeRequest", daemon=True).start()

    def _setup_tray_icon(self) -> None:
        """Run the icon window on its own thread.

        Windows may deliver icon clicks while Tk is inside its own loop, where any
        tkinter call aborts the process. The icon thread therefore only queues a
        command for ``_tick``. An open icon menu also no longer stops the heartbeat.
        """
        self._icon_commands: queue.Queue[str] = queue.Queue()
        self._hwnd = 0
        ready = threading.Event()
        self._icon_thread = threading.Thread(
            target=self._run_icon_window, args=(ready,), name="OpenGuardTrayIcon", daemon=True,
        )
        self._icon_thread.start()
        if not ready.wait(10) or not self._hwnd:
            raise RuntimeError("Windows không tạo được cửa sổ biểu tượng khay; agent sẽ thoát an toàn")
        gui = self.win32gui
        con = self.win32con
        try:
            self._icon = gui.LoadImage(0, str(ICON_FILE), con.IMAGE_ICON, self.win32api.GetSystemMetrics(con.SM_CXSMICON),
                                       self.win32api.GetSystemMetrics(con.SM_CYSMICON), con.LR_LOADFROMFILE)
        except Exception:
            # The visible icon matters more than its picture.
            self._icon = gui.LoadIcon(0, con.IDI_APPLICATION)
        self._nid = (
            self._hwnd,
            0,
            gui.NIF_MESSAGE | gui.NIF_ICON | gui.NIF_TIP,
            self._callback_message,
            self._icon,
            ICON_TIP,
        )
        deadline = time.monotonic() + ICON_RETRY_SECONDS
        while not self._shell_icon(gui.NIM_ADD, self._nid):
            if time.monotonic() >= deadline:
                raise RuntimeError("Windows không tạo được biểu tượng khay; agent sẽ thoát an toàn")
            time.sleep(1)  # The taskbar may not be ready right after sign-in.
        self._icon_added = True

    def _show_web_filter_tip(self, web_filter: object) -> None:
        """The icon is refreshed every few seconds, so only its text is replaced here."""
        tip = "OpenGuard Kids — lọc web đang tắt" if web_filter in WEB_FILTER_TEXT else ICON_TIP
        if self._nid[5] != tip:
            self._nid = (*self._nid[:5], tip)

    def _shell_icon(self, operation: int, data: tuple) -> bool:
        """Return whether the taskbar accepted the icon change."""
        try:
            result = self.win32gui.Shell_NotifyIcon(operation, data)
        except self.win32gui.error:
            return False
        # Some pywin32 builds return None for Shell_NotifyIcon even when the
        # shell call succeeds; treat only an explicit false result as failure.
        return result is None or bool(result)

    def _keep_icon_visible(self, now: float) -> bool:
        """Restore a lost icon; False once Windows has refused it for ICON_RETRY_SECONDS."""
        if self._shell_icon(self.win32gui.NIM_MODIFY, self._nid) or self._shell_icon(self.win32gui.NIM_ADD, self._nid):
            self._icon_missing_since = None
            self._next_icon_check = now + 5
            return True
        self._next_icon_check = now + 1
        if self._icon_missing_since is None:
            self._icon_missing_since = now
        return now - self._icon_missing_since < ICON_RETRY_SECONDS

    def _run_icon_window(self, ready: threading.Event) -> None:
        try:
            self._create_icon_window()
        finally:
            ready.set()
        self.win32gui.PumpMessages()

    def _create_icon_window(self) -> None:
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

    def _show_startup_notice(self) -> None:
        gui = self.win32gui
        nid = (
            self._hwnd,
            0,
            gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids",
            "OpenGuard đang chạy. Bấm biểu tượng này để xem thời gian còn lại.",
            8000,
            "OpenGuard Kids — đã khởi động",
            gui.NIIF_INFO,
        )
        gui.Shell_NotifyIcon(gui.NIM_MODIFY, nid)

    def _show_quota_warning(self, minutes_remaining: int, *, actual_seconds: int | None = None) -> None:
        notice = warning_text(minutes_remaining)
        if actual_seconds is not None and actual_seconds != minutes_remaining * 60:
            minutes, seconds = divmod(actual_seconds, 60)
            remaining = f"{minutes} phút {seconds} giây" if minutes else f"{seconds} giây"
            notice = f"Còn {remaining} trước khi hết thời gian sử dụng hôm nay."
        self._show_time_notice("OpenGuard Kids — nhắc thời gian", notice)

    def _show_time_notice(self, title: str, notice: str) -> None:
        gui = self.win32gui
        nid = (
            self._hwnd,
            0,
            gui.NIF_INFO,
            self._callback_message,
            self._icon,
            title,
            notice,
            8000,
            "OpenGuard Kids",
            gui.NIIF_INFO,
        )
        shown = gui.Shell_NotifyIcon(gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Windows không nhận thông báo nhắc thời gian.")

    def _update_save_grace_notice(self, status: dict) -> None:
        if not status.get("quota_warnings_enabled"):
            self._save_grace_visible = False
            return
        grace = status.get("grace_seconds")
        active = type(grace) is int and grace > 0 and not status.get("schedule_lock_due")
        entering = active and not self._save_grace_visible
        self._save_grace_visible = active
        if entering:
            try:
                self._show_time_notice(
                    "OpenGuard Kids — lưu bài",
                    f"Đã hết hạn mức hôm nay. Em còn {grace} giây để lưu bài.",
                )
            except (self.win32gui.error, OSError):
                self.status_var.set("Không gửi được thông báo lưu bài.")

    def _show_blocked_application_notice(
        self, application_name: str, explanation: str, *, time_warning: bool = False,
    ) -> None:
        """Explain why an application was closed, or warn that its group is running out of time."""
        self.status_var.set(
            f"{application_name[:48]}: sắp hết giờ" if time_warning else f"Ứng dụng bị chặn: {application_name[:48]}")
        nid = (
            self._hwnd,
            0,
            self.win32gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — sắp hết giờ" if time_warning else "OpenGuard Kids — ứng dụng bị chặn",
            explanation[:240],
            8000,
            "OpenGuard Kids",
            self.win32gui.NIIF_WARNING,
        )
        shown = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Không hiển thị được giải thích chặn trong Windows.")
        self._show_block_window("time" if time_warning else "application", application_name, explanation)

    def _show_block_window(self, kind: str, subject: str, explanation: str, *, review_required: bool = False) -> None:
        """Keep the reason on screen until the child closes it; Windows may hide notifications."""
        tk = self.tk
        is_open = self._block_window is not None and self._block_window.winfo_exists()
        if kind == "website":
            # A page can look up blocked addresses by itself, so one address opens the window
            # only once in a while and never replaces the reason an app was just closed.
            now = time.monotonic()
            last = self._block_domain_shown.get(subject)
            if (last is not None and now - last < BLOCK_WINDOW_REPEAT_SECONDS) or (
                is_open and self._block_window_kind != "website"
            ):
                return
            self._block_domain_shown = {
                domain: shown for domain, shown in self._block_domain_shown.items()
                if now - shown < BLOCK_WINDOW_REPEAT_SECONDS
            }
            self._block_domain_shown[subject] = now
        if not is_open:
            window = self._block_window = tk.Toplevel(self.root)
            window.resizable(False, False)
            window.attributes("-topmost", True)  # Visible without taking the keyboard.
            body = tk.Frame(window, padx="18p", pady="16p")
            body.pack()
            self._block_title_var = tk.StringVar()
            self._block_text_var = tk.StringVar()
            tk.Label(body, textvariable=self._block_title_var, font=("Segoe UI", 14, "bold"),
                     wraplength="300p", justify="left").pack(anchor="w")
            tk.Label(body, textvariable=self._block_text_var, wraplength="300p", justify="left").pack(
                anchor="w", pady=("6p", "14p"))
            buttons = tk.Frame(body)
            buttons.pack(anchor="e")
            self._block_report_button = tk.Button(
                buttons, text="Báo chặn nhầm", command=self._report_from_block_window, **_SECONDARY_BUTTON)
            self._block_close_button = tk.Button(buttons, text="Em đã hiểu", command=window.destroy)
            self._block_close_button.pack(side=tk.RIGHT)
            window.bind("<Escape>", lambda _event: window.destroy())
        self._block_window_kind = kind
        name = subject if len(subject) <= 60 else subject[:59] + "…"
        self._block_window.title("OpenGuard Kids — sắp hết giờ" if kind == "time" else "OpenGuard Kids — vì sao bị chặn?")
        self._block_title_var.set({
            "application": f"{name} đã được đóng",
            "time": f"{name} sắp hết giờ",
            "website": f"Trang {name} đang bị chặn",
        }[kind])
        self._block_text_var.set(explanation)
        if kind == "website" and self.false_block_button is not None:
            self._block_report_button.configure(text="Nhờ bố mẹ duyệt" if review_required else "Báo chặn nhầm")
            self._block_report_button.pack(side=tk.RIGHT, padx=(0, 8))
        else:
            self._block_report_button.pack_forget()
        self._block_window.deiconify()
        self._block_window.lift()

    def _report_from_block_window(self) -> None:
        """Open the main window, where the blocked address is already filled in."""
        self._block_window.destroy()
        self._open_false_block_panel()
        self.show_window()

    def enqueue_block_notice(self, kind: str, subject: str, reason: str, rule_set_by: str) -> None:
        """Queue a notice from a worker thread for the Windows UI thread."""
        self._block_notice_queue.put((kind, subject, reason, rule_set_by))

    def _show_blocked_domain_notice(self, domain: str, reason: str, rule_set_by: str) -> None:
        # DNS filtering passes the matched canonical rule, not the full URL or query.
        self._current_blocked_domain = domain
        review_required = rule_set_by == REVIEW_RULE_SET_BY
        if self._managed_requests:
            self.false_block_domain_var.set(domain)
        if self.false_block_button is not None:
            self.false_block_button.configure(state=self.tk.NORMAL)
            self._open_false_block_panel(select_page=False)
            self.false_block_status_var.set(f"Trang chờ bố mẹ duyệt: {domain}" if review_required else f"Trang vừa bị chặn: {domain}")
        explanation = format_block_explanation("website", domain, reason, rule_set_by)
        notice_text = (
            format_block_explanation("website", domain, reason, rule_set_by, limit=165)[:165]
            + (" Bấm để nhờ bố mẹ duyệt." if review_required else " Bấm thông báo hoặc biểu tượng khay để báo chặn nhầm.")
            if self.false_block_button is not None
            else explanation[:240]
        )
        self.status_var.set(f"Trang web bị chặn: {domain[:48]}")
        nid = (
            self._hwnd,
            0,
            self.win32gui.NIF_INFO,
            self._callback_message,
            self._icon,
            "OpenGuard Kids — trang web bị chặn",
            notice_text[:240],
            8000,
            "OpenGuard Kids",
            self.win32gui.NIIF_WARNING,
        )
        shown = self.win32gui.Shell_NotifyIcon(self.win32gui.NIM_MODIFY, nid)
        if shown is not None and not shown:
            self.status_var.set("Không hiển thị được giải thích chặn trong Windows.")
        self._show_block_window("website", domain, f"{explanation}\n\n{SAVED_PAGE_TEXT}", review_required=review_required)

    def _send_false_block_report(self) -> None:
        domain = self.false_block_domain_var.get().strip().lower() if self._managed_requests else self._current_blocked_domain
        if not self._managed_requests and not all((self._request_api_url, self._request_access_token, domain)):
            self.false_block_status_var.set("Chưa có kết nối thiết bị lab hoặc miền bị chặn.")
            return
        if not is_second_level_domain(domain):
            self.false_block_status_var.set("Địa chỉ chưa đúng. Hãy nhập dạng example.org.")
            return
        if self._false_block_active:
            return
        self._false_block_active = True
        self.false_block_button.configure(state=self.tk.DISABLED)
        self.false_block_status_var.set("Đang gửi cho bố mẹ…")
        note = self._take_note()

        def submit() -> None:
            try:
                if self._managed_requests:
                    result = self._request("/v1/requests", {"action": "false_block", "domain": domain, **note})
                else:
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
                    with _open_tray_api(request, timeout=5) as response:
                        result = json.loads(response.read().decode("utf-8"))
                if not isinstance(result.get("report_id"), str) or result.get("status") != "pending":
                    raise ValueError("API không xác nhận đã lưu báo cáo")
                self._false_block_result_queue.put((True, f"Đã gửi {domain} cho bố mẹ xem lại."))
            except urllib.error.HTTPError as exc:
                self._false_block_result_queue.put((False, f"API từ chối báo cáo (HTTP {exc.code}); có thể thử lại."))
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
                self._false_block_result_queue.put((False, f"Chưa nhận được xác nhận từ API ({exc}); có thể thử lại."))

        threading.Thread(target=submit, name="OpenGuardFalseBlockReport", daemon=True).start()

    def _open_reward_tasks(self) -> None:
        """Show what the parent assigned before offering to report completion."""
        if not self._managed_requests or self._reward_task_active:
            return
        self._reward_task_active = True
        self._next_reward_list_poll = time.monotonic() + 30
        self.reward_task_status_var.set("Đang tải nhiệm vụ…")

        def load() -> None:
            try:
                result = self._request("/v1/requests", {"action": "reward_tasks"})
                tasks = result.get("tasks") if isinstance(result, dict) else None
                if not isinstance(tasks, list):
                    raise ValueError("Service did not return tasks")
                assigned = [
                    (str(task["id"]), str(task["title"]), int(task["reward_minutes"]), str(task["status"]))
                    for task in tasks if isinstance(task, dict) and task.get("status") in {"assigned", "submitted"}
                ]
                self._reward_task_choices.put(assigned)
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
                self._reward_task_result_queue.put(("Chưa tải được nhiệm vụ. Em thử lại sau nhé.", None))

        threading.Thread(target=load, name="OpenGuardRewardTaskList", daemon=True).start()

    def _show_reward_tasks(self) -> None:
        tk = self.tk
        panel = self.reward_task_rows
        for widget in panel.winfo_children():
            widget.destroy()
        if not self._reward_tasks:
            tk.Label(panel, text="Hiện em chưa có nhiệm vụ.").pack(anchor="w")
            return

        page_size = 2
        last_page = (len(self._reward_tasks) - 1) // page_size
        self._reward_page = min(self._reward_page, last_page)
        start = self._reward_page * page_size
        for task_id, title, minutes, status in self._reward_tasks[start:start + page_size]:
            row = tk.Frame(panel, pady=4)
            row.pack(fill=tk.X)
            tk.Label(row, text=title, font=("Segoe UI", 11, "bold"),
                     wraplength="230p", justify="left").pack(anchor="w")
            if status == "submitted":
                tk.Label(row, text=f"Thưởng {minutes} phút · đang chờ bố mẹ duyệt",
                         wraplength="230p", justify="left").pack(anchor="w")
            else:
                tk.Label(row, text=f"Thưởng {minutes} phút khi bố mẹ duyệt").pack(anchor="w")
                tk.Button(row, text="Báo đã làm xong", **_SECONDARY_BUTTON,
                          command=lambda task=(task_id, title, minutes): self._submit_reward_task(task)).pack(anchor="w")

        if last_page:
            navigation = tk.Frame(panel)
            navigation.pack(fill=tk.X)
            tk.Button(navigation, text="Trước", command=lambda: self._change_reward_page(-1),
                      state=tk.NORMAL if self._reward_page else tk.DISABLED).pack(side=tk.LEFT)
            tk.Label(navigation, text=f"{self._reward_page + 1} / {last_page + 1}").pack(side=tk.LEFT, padx=6)
            tk.Button(navigation, text="Sau", command=lambda: self._change_reward_page(1),
                      state=tk.NORMAL if self._reward_page < last_page else tk.DISABLED).pack(side=tk.LEFT)

    def _change_reward_page(self, offset: int) -> None:
        self._reward_page += offset
        self._show_reward_tasks()

    def _submit_reward_task(self, task: tuple[str, str, int]) -> None:
        if self._reward_task_active:
            return
        self._reward_task_active = True
        task_id, title, minutes = task
        self.reward_task_status_var.set("Đang gửi cho bố mẹ…")
        note = self._take_note()

        def submit() -> None:
            try:
                reply = self._request("/v1/requests", {"action": "submit_reward_task", "task_id": task_id, **note})
                if not isinstance(reply, dict) or reply.get("status") != "submitted":
                    raise ValueError("Service did not confirm the submission")
                self._reward_task_pending = task
                self._next_reward_status_poll = 0.0
                self._reward_task_result_queue.put((
                    f"Đã báo xong “{title}”. Chờ bố mẹ duyệt {minutes} phút thưởng.", task_id,
                ))
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                self._reward_task_result_queue.put(("Chưa gửi được. Em thử lại khi có mạng nhé.", None))

        threading.Thread(target=submit, name="OpenGuardRewardTaskSubmit", daemon=True).start()

    def _open_child_report(self) -> None:
        """Load the child's own figures and rule history; nothing here can be edited."""
        if self._report_active:
            return
        self._report_active = True
        self.report_button.configure(state=self.tk.DISABLED)

        def load() -> None:
            try:
                report = self._request("/v1/requests", {"action": "child_report"})
                view = str(report["today"]), str(report["date"]), child_report_sections(report, friendly_app_names=True)
                icons = (
                    [child_activity_icon(item["name"]) for item in report["apps"]],
                    [child_activity_icon(item["name"], website=True) for item in report["domains"]],
                    [child_activity_icon(item["subject"], website=not item["kind"].startswith("Ứng dụng"))
                     for item in report["blocks"]],
                )
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
                view = "Chưa tải được", "Kiểm tra mạng rồi thử lại nhé.", ()
                icons = ()
            self._report_queue.put((view, icons))

        threading.Thread(target=load, name="OpenGuardChildReport", daemon=True).start()

    def _show_child_report(
        self, report: tuple[str, str, tuple[str, ...]], row_icons: tuple[list[str], ...] = (),
    ) -> None:
        tk = self.tk
        theme = _CHILD_THEME
        duration, day, sections = report
        if self._report_window is not None and self._report_window.winfo_exists():
            self._report_window.destroy()
        window = self._report_window = tk.Toplevel(self.root)
        window.title("OpenGuard Kids — Hoạt động của em")
        gap = round(window.winfo_fpixels("12p"))
        width = min(round(window.winfo_fpixels("390p")), window.winfo_screenwidth() - 2 * gap)
        height = min(round(window.winfo_fpixels("450p")), window.winfo_screenheight() - 5 * gap)
        window.geometry(f"{width}x{height}+{max(0, (window.winfo_screenwidth() - width) // 2)}+{gap}")
        window.bind("<Escape>", lambda _event: window.destroy())
        shell = tk.Frame(window)
        shell.pack(fill=tk.BOTH, expand=True, padx="12p", pady="10p")
        tk.Label(shell, text="Hoạt động của em", fg=theme["primary_strong"],
                 font=("Segoe UI", 18, "bold")).pack(anchor="w", pady=(0, "7p"))
        hero = tk.Frame(shell, bg=theme["card"], highlightthickness=1, highlightbackground=theme["line"],
                        padx="12p", pady="8p")
        hero.pack(fill=tk.X)
        tk.Label(hero, text="Hôm nay em đã dùng ứng dụng", bg=theme["card"],
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(hero, text=duration, bg=theme["card"], fg=theme["primary"],
                 font=("Segoe UI", 23, "bold")).pack(anchor="w")
        tk.Label(hero, text=day, bg=theme["card"], fg=theme["muted"]).pack(anchor="w")
        if not sections:
            return

        navigation = tk.Frame(shell)
        navigation.pack(fill=tk.X, pady="8p")
        navigation.columnconfigure((0, 1), weight=1, uniform="report")
        panel = tk.Frame(shell, bg=theme["card"], highlightthickness=1, highlightbackground=theme["line"])
        panel.pack(fill=tk.BOTH, expand=True)
        scrollbar = tk.Scrollbar(panel)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        box = tk.Text(panel, wrap=tk.WORD, font=("Segoe UI", 12), padx="12p", pady="8p", relief="flat",
                      bg=theme["card"], spacing1="3p", spacing3="3p", yscrollcommand=scrollbar.set)
        box.pack(fill=tk.BOTH, expand=True)
        scrollbar.configure(command=box.yview)
        box.tag_configure("heading", font=("Segoe UI", 13, "bold"), foreground=theme["primary_strong"],
                          spacing3="7p")
        images = {}
        if row_icons:
            try:
                atlas = tk.PhotoImage(master=window, file=str(_ACTIVITY_ICON_FILE))
                for index, name in enumerate(_ACTIVITY_ICONS):
                    tile = tk.PhotoImage(master=window, width=24, height=24)
                    start = index * 24
                    window.tk.call(str(tile), "copy", str(atlas), "-from", start, 0, start + 24, 24)
                    images[name] = tile
            except tk.TclError:
                images.clear()

        buttons = []

        def select_section(index: int) -> None:
            heading, _, items = sections[index].partition("\n")
            for position, button in enumerate(buttons):
                button.configure(relief="sunken" if position == index else "flat",
                                 bg=theme["primary_soft"] if position == index else theme["card"])
            box.configure(state=tk.NORMAL)
            box.delete("1.0", tk.END)
            box.insert(tk.END, heading + "\n", "heading")
            icons = iter(row_icons[index] if index < len(row_icons) else ())
            for line in items.splitlines(keepends=True):
                mark = images.get(next(icons, "")) if line.startswith("  • ") else None
                if mark is not None:
                    box.image_create(tk.END, image=mark, padx=5)
                    line = line[4:]
                box.insert(tk.END, line)
            box.configure(state=tk.DISABLED)
            box.yview_moveto(0)

        for index, label in enumerate(("Em dùng gì?", "Em mở trang nào?", "Máy đã chặn gì?", "Bố mẹ trả lời", "Luật dùng máy thay đổi")):
            button = tk.Button(navigation, text=label, command=lambda index=index: select_section(index),
                               **{**_SECONDARY_BUTTON, "font": ("Segoe UI", 11, "bold")})
            button.grid(row=index // 2, column=index % 2, sticky="ew", padx=3, pady=2,
                        columnspan=2 if index == 4 else 1)
            buttons.append(button)
        select_section(0)

    def _poll_reward_task_status(self, task_id: str) -> None:
        """Ask the local service for the last synchronized decision on the submitted task."""

        def poll() -> None:
            try:
                reply = self._request("/v1/requests", {"action": "reward_task_status", "task_id": task_id})
                status = reply.get("status") if isinstance(reply, dict) else None
                note = reply.get("note") if isinstance(reply, dict) else None
                self._reward_note = note[:200] if isinstance(note, str) else ""
                self._reward_status_queue.put(status if isinstance(status, str) else None)
            except (OSError, ValueError, json.JSONDecodeError):
                self._reward_status_queue.put(None)

        threading.Thread(target=poll, name="OpenGuardRewardTaskStatus", daemon=True).start()

    def _apply_reward_task_status(self, status: str | None) -> None:
        if self._reward_task_pending is None:
            return
        _, title, minutes = self._reward_task_pending
        if status == "approved":
            self.reward_task_status_var.set(f"Phụ huynh đã duyệt “{title}”. Đã cộng {minutes} phút thưởng.")
        elif status == "rejected":
            self.reward_task_status_var.set(f"Phụ huynh chưa đồng ý nhiệm vụ “{title}”. Không cộng thêm thời gian.")
        else:
            return
        if self._reward_note:
            self.reward_task_status_var.set(f"{self.reward_task_status_var.get()} {self._recipient} viết: “{self._reward_note}”")
        if self._web is not None:
            self._web.parent_replied(answers_time=False)
        self._reward_task_pending = None

    def _poll_parent_responses(self) -> None:
        if not self._managed_requests and not all((self._request_api_url, self._request_access_token)):
            self._parent_response_queue.put([])
            return

        def poll() -> None:
            try:
                if self._managed_requests:
                    result = self._request("/v1/requests", {"action": "responses"})
                else:
                    request = urllib.request.Request(
                        f"{self._request_api_url}/requests/responses",
                        headers={
                            "Authorization": f"Bearer {self._request_access_token}",
                            "Accept": "application/json",
                        },
                    )
                    with _open_tray_api(request, timeout=4) as response:
                        result = json.loads(response.read().decode("utf-8"))
                responses = result.get("responses", []) if isinstance(result, dict) else []
                recipient = result.get("recipient") if isinstance(result, dict) else None
                if isinstance(recipient, str) and recipient.strip():
                    self._recipient_queue.put(recipient[:30])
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
                with _open_tray_api(request, timeout=5) as response:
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
                if self._managed_requests:
                    self._request("/v1/requests", {"action": "ack", "decision_id": decision_id})
                    return
                request = urllib.request.Request(
                    f"{self._request_api_url}/requests/responses/{decision_id}/ack",
                    headers={"Authorization": f"Bearer {self._request_access_token}"},
                    method="POST",
                )
                with _open_tray_api(request, timeout=4):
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
        if self._web is not None:
            opinion = item.get("request_type") == "opinion"
            self._web.parent_replied(answers_time=not opinion, opinion=opinion)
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
        """Icon thread only: never touch tkinter here, queue a command instead."""
        con = self.win32con
        gui = self.win32gui
        if message == self._callback_message:
            balloon_click = getattr(con, "NIN_BALLOONUSERCLICK", con.WM_USER + 5)
            if lparam in (con.WM_LBUTTONUP, con.WM_LBUTTONDBLCLK, balloon_click):
                self._icon_commands.put("open")
            elif lparam == con.WM_RBUTTONUP:
                menu = gui.CreatePopupMenu()
                gui.AppendMenu(menu, con.MF_STRING, 1001, "Mở trạng thái")
                gui.AppendMenu(menu, con.MF_STRING, 1002, "Tắt OpenGuard")
                position = gui.GetCursorPos()
                gui.SetForegroundWindow(hwnd)
                gui.TrackPopupMenu(menu, con.TPM_LEFTALIGN, position[0], position[1], 0, hwnd, None)
                gui.PostMessage(hwnd, con.WM_NULL, 0, 0)
            return 0
        if message == con.WM_COMMAND:
            command = self.win32api.LOWORD(wparam)
            if command == 1001:
                self._icon_commands.put("open")
            elif command == 1002:
                self._icon_commands.put("exit")
            return 0
        if message == con.WM_DESTROY:
            gui.PostQuitMessage(0)
            return 0
        return gui.DefWindowProc(hwnd, message, wparam, lparam)

    def show_window(self) -> None:
        self._next_reward_list_poll = 0.0
        self.root.deiconify()
        self.root.lift()

    def _start_exit(self) -> None:
        """"Tắt OpenGuard": the service decides; it asks for the parent's code when one is set."""
        if self._closed:
            return
        if self._exit_dialog is not None:
            self._exit_dialog.lift()
            return
        if not self.token or not self._managed_requests:
            self.close()
            return
        self._check_exit("")

    def _check_exit(self, code: str) -> None:
        if self._exit_check_active:
            return
        self._exit_check_active = True

        def check() -> None:
            try:
                result = self._request("/v1/requests", {"action": "exit", "code": code})
            except urllib.error.HTTPError as exc:
                # 404: the service has no parent controls (demo mode).
                result = {"allowed": True} if exc.code == 404 else {"allowed": False, "reason": "unavailable"}
                exc.close()
            except urllib.error.URLError as exc:
                stopped = isinstance(exc.reason, ConnectionRefusedError)
                result = {"allowed": True} if stopped else {"allowed": False, "reason": "unavailable"}
            except (OSError, ValueError):
                result = {"allowed": False, "reason": "unavailable"}
            self._exit_result_queue.put(result)

        threading.Thread(target=check, name="OpenGuardExitCheck", daemon=True).start()

    def _handle_exit_result(self, result: dict[str, object]) -> None:
        self._exit_check_active = False
        if result.get("allowed") is True:
            self.close()
            return
        message = exit_refusal_text(result)
        if self._exit_dialog is None:
            self._open_exit_dialog()
        self._exit_message_var.set(message)

    def _open_exit_dialog(self) -> None:
        tk = self.tk
        dialog = self._exit_dialog = tk.Toplevel(self.root)
        dialog.title("Tắt OpenGuard Kids")
        dialog.configure(bg=_CHILD_THEME["bg"])
        dialog.resizable(False, False)
        dialog.attributes("-topmost", True)
        code_var = tk.StringVar(master=dialog)
        self._exit_message_var = tk.StringVar(master=dialog)

        def dismiss() -> None:
            self._exit_dialog = None
            dialog.destroy()

        def submit(_event: object = None) -> None:
            code = code_var.get().strip()
            code_var.set("")
            if not code:
                self._exit_message_var.set("Hãy nhập mã của bố mẹ.")
                return
            self._exit_message_var.set("Đang kiểm tra…")
            self._check_exit(code)

        tk.Label(dialog, text="Cần mã của bố mẹ để tắt", font=("Segoe UI", 13, "bold")).pack(
                     padx="20p", pady=("14p", "4p"))
        tk.Label(dialog, text="Khi tắt, OpenGuard Kids ngừng tính giờ và ngừng chặn trên máy này.",
                 wraplength="240p", justify="center").pack(padx="16p", pady="2p")
        entry = tk.Entry(dialog, textvariable=code_var, show="•", width=14, justify="center",
                         font=("Segoe UI", 14))
        entry.pack(pady="6p", ipady="3p")
        tk.Label(dialog, textvariable=self._exit_message_var, font=("Segoe UI", 9),
                 wraplength="240p", justify="center").pack(padx="16p", pady="2p")
        buttons = tk.Frame(dialog)
        buttons.pack(pady=("4p", "14p"))
        tk.Button(buttons, text="Tắt", command=submit).pack(side="left", padx=5)
        tk.Button(buttons, text="Quay lại", command=dismiss, **_SECONDARY_BUTTON).pack(side="left", padx=5)
        dialog.protocol("WM_DELETE_WINDOW", dismiss)
        entry.bind("<Return>", submit)
        dialog.bind("<Escape>", lambda _event: dismiss())
        entry.focus_force()

    def _web_visible(self) -> bool:
        return self._web is not None and self._web.visible

    def hide_window(self) -> None:
        self.root.withdraw()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._web is not None:
            self._web.close()
        if self._icon_added:
            self._shell_icon(self.win32gui.NIM_DELETE, (self._hwnd, 0))
            self._icon_added = False
        try:  # The window must be destroyed by the thread that created it.
            self.win32gui.PostMessage(self._hwnd, self.win32con.WM_CLOSE, 0, 0)
        except self.win32gui.error:
            pass
        self._icon_thread.join(2)
        self.root.destroy()

    def _request(self, path: str, payload: dict[str, object] | None = None) -> dict[str, object]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{DEFAULT_PORT}{path}",
            data=json.dumps(payload).encode("utf-8") if payload is not None else None,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
        )
        with _LOCAL_OPENER.open(request, timeout=6 if path == "/v1/requests" else 1.5) as response:
            raw = json.loads(response.read(262_144))
        if not isinstance(raw, dict):
            raise ValueError("Invalid local service response")
        return raw

    def _format_remaining(self) -> str:
        if self._service_status and "device_status" in self._service_status:
            if self._service_status.get("parent_lock"):
                return "Trò chơi đang tạm khóa. Em vẫn có thể dùng ứng dụng học tập."
            paused = self._service_status.get("pause_remaining_seconds")
            if isinstance(paused, int) and paused > 0:
                minutes, seconds = divmod(paused, 60)
                return f"Tạm dừng hạn mức và lịch: {minutes:02d}:{seconds:02d}"
            if self._service_status.get("schedule_lock_due"):
                return "Chưa đến giờ dùng máy theo lịch của em."
            grace = self._service_status.get("grace_seconds")
            if isinstance(grace, int) and grace > 0:
                return f"Thời gian lưu bài còn lại: {grace} giây"
            remaining = self._service_status.get("remaining_seconds")
            if self._service_status.get("quota_lock_due"):
                return "Hôm nay em đã dùng hết giờ."
            if not isinstance(remaining, int):
                return "Hôm nay bố mẹ chưa đặt giới hạn giờ dùng máy."
            hours, rest = divmod(remaining, 3600)
            minutes, seconds = divmod(rest, 60)
            return f"Thời gian còn lại: {hours:02d}:{minutes:02d}:{seconds:02d}"
        if self._remaining_deadline is None:
            return "Chưa biết thời gian còn lại."
        seconds = max(0, int(self._remaining_deadline - time.monotonic()))
        hours, rest = divmod(seconds, 3600)
        minutes, seconds = divmod(rest, 60)
        return f"Thời gian còn lại: {hours:02d}:{minutes:02d}:{seconds:02d}"

    def _apply_windows_quota_lock(self, status: dict, locked: bool, now: float) -> None:
        expected_sid = status.get("windows_quota_lock_sid")
        if not self._managed_requests or not isinstance(expected_sid, str) or status.get("quota_lock_due") is not True:
            self._windows_lock_attempted = False
            self._windows_lock_confirmed = False
            self._next_windows_lock_attempt = 0.0
            return
        if locked:
            if self._windows_lock_attempted:
                self._windows_lock_confirmed = True
            return
        if not self._windows_lock_confirmed and now >= self._next_windows_lock_attempt:
            self._next_windows_lock_attempt = now + 2
            self._windows_lock_attempted = self._activity.request_console_lock(expected_sid) or self._windows_lock_attempted

    def _sync_button_colours(self) -> None:
        # Tk buttons have no disabled background; show a paler blue instead.
        for button in (self.request_button,):
            if button is None:
                continue
            try:
                disabled = str(button.cget("state")) == "disabled"
                wanted = _CHILD_THEME["disabled"] if disabled else _CHILD_THEME["primary"]
                if button.cget("bg") != wanted:
                    button.configure(bg=wanted)
            except Exception:
                continue

    def _tick(self) -> None:
        if self._closed:
            return
        now = time.monotonic()
        self._sync_button_colours()
        if not self._icon_thread.is_alive():
            self.close()
            return
        try:
            icon_command = self._icon_commands.get_nowait()
        except queue.Empty:
            pass
        else:
            if icon_command == "exit":
                self._start_exit()
                if self._closed:
                    return
            else:
                self.show_window()
        if now >= self._next_icon_check:
            if not self._keep_icon_visible(now):
                self.status_var.set("Không hiển thị được biểu tượng; agent đang dừng.")
                self.close()
                return
        try:
            exit_result = self._exit_result_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._handle_exit_result(exit_result)
            if self._closed:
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
            self._next_poll = now + 1
            try:
                try:
                    activity = self._activity.sample()
                    if not activity["workstation_locked"]:
                        foreground = self._activity.foreground_process_id()
                        if foreground is not None:
                            activity["foreground_pid"] = foreground
                except OSError:
                    activity = {"workstation_locked": True, "idle_seconds": 0}
                try:
                    status = self._request("/v1/activity", activity)
                except urllib.error.HTTPError as exc:
                    if exc.code == 400 and "foreground_pid" in activity:
                        activity.pop("foreground_pid")
                        status = self._request("/v1/activity", activity)
                    elif exc.code != 404:
                        raise
                    else:
                        status = self._request("/v1/status")
                self._service_status = status
                self._apply_windows_quota_lock(status, locked=bool(activity["workstation_locked"]), now=now)
                remaining = status.get("remaining_seconds")
                if isinstance(remaining, int) and not isinstance(remaining, bool) and remaining >= 0:
                    self._remaining_deadline = now + remaining
                    warnings_enabled = status.get("demo_mode") or status.get("quota_warnings_enabled")
                    warning_remaining = remaining if warnings_enabled else None
                    due_warnings = self._quota_warning_tracker.update(
                        warning_remaining,
                        policy_revision=status.get("policy_revision"),
                    )
                    if warnings_enabled and remaining > 0 and not status.get("schedule_lock_due"):
                        if due_warnings:
                            self._quota_warning_queue[:] = due_warnings[-1:]
                    else:
                        self._quota_warning_queue.clear()
                else:
                    self._quota_warning_queue.clear()
                policy_status = status.get("policy_status")
                if status.get("device_status") == "unpaired":
                    self.status_var.set("Máy này chưa được ghép với bố mẹ.")
                elif status.get("device_status") == "policy_unavailable":
                    self.status_var.set("Máy này chưa nhận được cài đặt từ bố mẹ.")
                elif status.get("device_status") == "credentials_rejected":
                    self.status_var.set("Máy này không còn ghép với bố mẹ. Không có giới hạn nào đang áp dụng.")
                elif status.get("device_status") in {"deleting", "deleted"}:
                    self.status_var.set("Đang xử lý yêu cầu xóa dữ liệu.")
                elif policy_status == "policy_expired":
                    self.status_var.set("Cài đặt đã hết hạn, cần kết nối mạng để cập nhật.")
                elif policy_status == "limited_fail_open":
                    self.status_var.set("Hơn 7 ngày chưa kết nối được máy chủ. Hãy kiểm tra mạng.")
                elif policy_status == "cached_valid":
                    if status.get("server_connectivity") == "offline":
                        self.status_var.set("Đang mất mạng. Máy dùng cài đặt đã nhận gần nhất.")
                    elif status.get("web_filter") in WEB_FILTER_TEXT:
                        self.status_var.set(WEB_FILTER_TEXT[status["web_filter"]])
                    else:
                        self.status_var.set("OpenGuard đang chạy bình thường.")
                elif status.get("demo_mode"):
                    self.status_var.set("OpenGuard đang chạy • demo")
                else:
                    self.status_var.set("OpenGuard đang chạy.")
                self._show_web_filter_tip(status.get("web_filter"))
                self._update_save_grace_notice(status)
                notice = status.get("blocked_domain_notice")
                if isinstance(notice, dict) and all(
                    isinstance(notice.get(key), str) for key in ("domain", "reason", "rule_set_by")
                ):
                    self._show_blocked_domain_notice(notice["domain"], notice["reason"], notice["rule_set_by"])
                app_notice = status.get("blocked_application_notice")
                if isinstance(app_notice, dict) and all(
                    isinstance(app_notice.get(key), str) for key in ("title", "message")
                ):
                    self._show_blocked_application_notice(
                        app_notice["title"], app_notice["message"], time_warning=app_notice.get("kind") == "time",
                    )
            except (OSError, ValueError, json.JSONDecodeError, urllib.error.URLError):
                self._service_status = None
                self._remaining_deadline = None
                self._quota_warning_queue.clear()
                self.status_var.set("OpenGuard trên máy này chưa kết nối.")
        managed_ready = (
            self._managed_requests and self._service_status is not None
            and self._service_status.get("device_status") in {"starting", "paired", "policy_unavailable"}
        )
        if self._managed_requests and not self._request_active:
            self.request_button.configure(state=self.tk.NORMAL if managed_ready else self.tk.DISABLED)
        if self._managed_requests and not self._report_active:
            self.report_button.configure(state=self.tk.NORMAL if managed_ready else self.tk.DISABLED)
        try:
            report_text, row_icons = self._report_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._report_active = False
            self._show_child_report(report_text, row_icons)
        if self._managed_requests and not self._false_block_active:
            self.false_block_button.configure(state=self.tk.NORMAL if managed_ready else self.tk.DISABLED)
        if (self._request_access_token or managed_ready) and now >= self._next_parent_response_poll:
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
                if self._web is not None:
                    self._web.request_sent()
            if self.request_button is not None:
                self.request_button.configure(state=self.tk.NORMAL)
        try:
            recipient = self._recipient_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._recipient = recipient
            self._recipient_text.set(f"Gửi cho {recipient}")
        if (
            managed_ready and self._reward_task_pending is not None
            and not self._reward_status_active and now >= self._next_reward_status_poll
        ):
            self._reward_status_active = True
            self._next_reward_status_poll = now + 5
            self._poll_reward_task_status(self._reward_task_pending[0])
        try:
            reward_status = self._reward_status_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._reward_status_active = False
            self._apply_reward_task_status(reward_status)
        if managed_ready and (self.reward_task_rows.winfo_viewable() or self._web_visible()) and now >= self._next_reward_list_poll:
            self._open_reward_tasks()
        try:
            reward_choices = self._reward_task_choices.get_nowait()
        except queue.Empty:
            pass
        else:
            self._reward_task_active = False
            self.reward_task_status_var.set("")
            self._reward_tasks = reward_choices
            self._show_reward_tasks()
        try:
            reward_message, submitted_id = self._reward_task_result_queue.get_nowait()
        except queue.Empty:
            pass
        else:
            self._reward_task_active = False
            self.reward_task_status_var.set(reward_message)
            if submitted_id is not None:
                self._reward_tasks = [
                    (task_id, title, minutes, "submitted" if task_id == submitted_id else status)
                    for task_id, title, minutes, status in self._reward_tasks
                ]
                self._show_reward_tasks()
                self._next_reward_list_poll = 0.0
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
                status = self._service_status or {}
                remaining = status.get("remaining_seconds")
                if isinstance(remaining, int) and remaining > 0:
                    self._show_quota_warning(warning_minutes, actual_seconds=remaining)
            except (self.win32gui.error, OSError):
                self.status_var.set("Không gửi được thông báo nhắc thời gian.")
            self._next_quota_warning_at = now + 9
        timer_text = self._format_remaining()
        if timer_text != self.timer_var.get():
            self.timer_var.set(timer_text)
        self._update_progress()
        if self._web is not None:
            self._web.tick()
        self.root.after(100, self._tick)

    def run(self) -> None:
        self.root.mainloop()
        if not self._closed:
            self.close()


def main() -> None:
    set_app_identity()
    enable_dpi_awareness()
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
    instance = acquire_single_instance()
    if instance is False:
        # Another visible tray already serves this Windows session; one icon is enough.
        return
    try:
        TrayApplication(modern_window=True).run()
    finally:
        if instance is not None:
            instance.close()


class _SessionMutex:
    def __init__(self, handle: object) -> None:
        self._handle = handle

    def close(self) -> None:
        import win32api

        if self._handle is not None:
            win32api.CloseHandle(self._handle)
            self._handle = None


def acquire_single_instance(name: str = r"Local\OpenGuardKidsTray") -> "_SessionMutex | bool | None":
    """Hold a per-session named mutex. False: another tray runs; None: not on Windows."""
    if sys.platform != "win32":
        return None
    import win32api
    import win32event
    import winerror

    handle = win32event.CreateMutex(None, False, name)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        win32api.CloseHandle(handle)
        return False
    return _SessionMutex(handle)


if __name__ == "__main__":
    main()
