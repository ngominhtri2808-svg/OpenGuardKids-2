"""The child's tray window as a WebView2 page. ``TrayApplication`` keeps all logic and state.

The page only draws the state below and asks the tray to run an existing action. When WebView2
is missing or stops, the window falls back to the Tk pages that stay built underneath.
"""

from __future__ import annotations

import base64
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.error import HTTPError

if TYPE_CHECKING:
    from app.webview_host import WebViewHost

PAGE = Path(__file__).with_name("tray_page.html")
ICONS = Path(__file__).with_name("activity-icons.png")
SIZE = (400, 690)  # CSS pixels
BACKGROUND = (0x10, 0x26, 0x4A)
START_TIMEOUT_SECONDS = 15
RETRY_SECONDS = 3  # A tray that just closed may still hold the WebView2 data folder.
REPORT_REFRESH_SECONDS = 60
WAIT_FOR_REPLY_SECONDS = 600
OPINION_REFRESH_SECONDS = 30
OPINION_MAX_LENGTH = 300
LOW_SECONDS = 600
_READY = {"starting", "paired", "policy_unavailable"}
_QUIET = {"OpenGuard đang chạy bình thường.", "OpenGuard đang chạy.", "OpenGuard đang chạy • demo"}


def time_state(status: dict[str, object] | None, status_text: str) -> dict[str, object]:
    """Describe the remaining time in the same order of importance as the Tk window."""
    limit = used = None

    def state(mood: str, *, words: str = "", note: str = "", caption: str = "", number: int | None = None,
              unit: str = "") -> dict[str, object]:
        return {"mood": mood, "words": words, "note": note, "caption": caption, "number": number, "unit": unit,
                "limit": limit, "used": used}

    def left(mood: str, caption: str, seconds: int, note: str = "") -> dict[str, object]:
        number, unit = (seconds // 60, "phút") if seconds >= 60 else (seconds, "giây")
        return state(mood, caption=caption, number=number, unit=unit, note=note)

    if status is None:
        return state("off", words="OpenGuard chưa kết nối",
                     note="" if status_text.endswith("chưa kết nối.") else status_text)
    if status.get("device_status") not in _READY:
        return state("off", words="Chưa có giới hạn nào đang chạy", note=status_text)
    note = "" if status_text in _QUIET else status_text
    total, remaining = status.get("limit_seconds"), status.get("remaining_seconds")
    if type(total) is int and type(remaining) is int:
        limit = total // 60
        used = max(0, limit - max(0, remaining) // 60)
    if status.get("parent_lock"):
        return state("lock", words="Trò chơi đang tạm khoá", note=note or "Em vẫn dùng được ứng dụng học tập.")
    paused, grace = status.get("pause_remaining_seconds"), status.get("grace_seconds")
    if type(paused) is int and paused > 0:
        return left("ok", "Đang tạm dừng giới hạn, còn", paused, note)
    if status.get("schedule_lock_due"):
        return state("out", words="Chưa đến giờ dùng máy theo lịch của em", note=note)
    if type(grace) is int and grace > 0:
        return left("low", "Em lưu bài nhé, còn", grace, note)
    if status.get("quota_lock_due"):
        return state("out", words="Hôm nay em đã dùng hết giờ", note=note)
    if type(remaining) is not int:
        return state("ok", words="Hôm nay bố mẹ chưa đặt giới hạn giờ dùng máy", note=note)
    if remaining <= LOW_SECONDS:
        return left("low", "Em còn", max(0, remaining), note or "Sắp hết giờ, em nhớ lưu bài nhé.")
    return left("off" if status.get("server_connectivity") == "offline" else "ok", "Em còn", remaining, note)


def _minutes(duration: object) -> int:
    hours, minutes = (re.search(rf"(\d+) {unit}", str(duration)) for unit in ("giờ", "phút"))
    return (int(hours[1]) * 60 if hours else 0) + (int(minutes[1]) if minutes else 0)


def change_rows_state(item: dict[str, object]) -> list[dict[str, str]]:
    """Short rows from the server; an older server or another kind of change has only its summary."""
    from app.tray_agent import child_report_app_name

    rows = item.get("rows") or [{"what": re.sub(r"^Phiên bản \d+: ", "", str(item["after"])), "now": "", "was": ""}]
    return [{"what": child_report_app_name(str(row["what"])) if row.get("app") else str(row["what"]),
             "now": str(row["now"]), "was": str(row["was"])} for row in rows]


def opinion_state(reply: dict[str, object]) -> dict[str, object]:
    """Keep only what the page shows from the child's own opinions."""
    return {
        "left": int(reply["left"]),
        "items": [{"topic": str(item["topic_label"]), "text": str(item["text"]), "status": str(item["status"]),
                   "reply": str(item["reply"]), "at": str(item["when"])} for item in reply["opinions"]],
    }


def report_state(report: dict[str, object]) -> dict[str, object]:
    """Keep only what the page shows from the server's child report."""
    from app.tray_agent import child_activity_icon, child_report_app_name, child_request_title

    minutes = [_minutes(item["duration"]) for item in report["apps"]]
    longest = max(minutes, default=0) or 1
    return {
        "today": str(report["today"]),
        "since": str(report["since"]),
        "apps": [{"name": child_report_app_name(item["name"]), "duration": item["duration"],
                  "icon": child_activity_icon(item["name"]), "share": max(0.03, round(value / longest, 3))}
                 for item, value in zip(report["apps"], minutes, strict=True)],
        "domains": [{"name": item["name"], "count": item["count"],
                     "icon": child_activity_icon(item["name"], website=True)} for item in report["domains"]],
        "block_total": int(report["blocked_apps"]) + int(report["blocked_domains"]),
        "blocks": [{"name": child_report_app_name(item["subject"]), "at": item["occurred_at"],
                    "icon": child_activity_icon(item["subject"], website=not item["kind"].startswith("Ứng dụng"))}
                   for item in report["blocks"]],
        "requests": [{"kind": child_request_title(item), "status": item["status"], "at": item["requested_at"],
                      "child_note": str(item.get("child_note") or ""), "parent_note": str(item.get("parent_note") or "")}
                     for item in report["requests"]],
        "changes": [{"change": item["change"], "at": item["created_at"],
                     "rows": change_rows_state(item)} for item in report["changes"]],
    }


class ChildWebWindow:
    """Show the web page in place of the Tk pages while the tray window is open."""

    def __init__(self, app, classic) -> None:
        from app.webview_host import WebViewHost, runtime_version

        self._app, self._classic = app, classic
        self._host: WebViewHost | None = None
        self._frame = None
        self._opened_at = 0.0
        self._page_ready = False
        self._failures = 0
        self._retry_at = 0.0
        self._sent: dict[str, object] | None = None
        self._page = "home"
        self._report: dict[str, object] | None = None
        self._report_said = ""
        self._report_busy = False
        self._next_report = 0.0
        self._asked_at: float | None = None
        self._unread: set[str] = set()  # Pages with a new answer from the parent.
        self._opinions: dict[str, object] | None = None
        self._opinion_said = ""
        self._opinion_busy = self._opinion_loading = False
        self._opinion_sent = 0  # Grows after each delivery, so the page clears its box once.
        self._next_opinions = 0.0
        self._goto: dict[str, object] | None = None
        self._goto_count = 0
        self.available = runtime_version() is not None and PAGE.is_file()
        if self.available:
            data_dir = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "OpenGuardKids" / "TrayView"
            try:
                self._host = WebViewHost(data_dir)
            except (AttributeError, OSError):
                self.available = False

    @property
    def visible(self) -> bool:
        return self._frame is not None

    # Called by the tray when something happens outside the page.
    def request_sent(self) -> None:
        self._asked_at = time.monotonic()
        self._next_report = 0.0

    def parent_replied(self, *, answers_time: bool = True, opinion: bool = False) -> None:
        if answers_time:
            self._asked_at = None
        page = "voice" if opinion else "ask"
        if self._page != page or not self.visible:
            self._unread.add(page)
        self._next_report = self._next_opinions = 0.0

    def open_block_report(self, domain: str) -> None:
        self._goto_count += 1
        self._goto = {"count": self._goto_count, "domain": domain}

    def tick(self) -> None:
        """Run from the tray's Tk loop. A WebView2 problem falls back instead of raising."""
        if not self.available:
            return
        try:
            window = self._app.root.state()
            if window == "normal" and self._frame is None and time.monotonic() >= self._retry_at:
                self._open()
            elif window == "withdrawn" and self._frame is not None:
                self._close()  # Frees the browser processes while the window is hidden.
            if self._frame is None:
                return
            for message in self._host.pump():
                self._handle(message)
            if not self._page_ready:
                if time.monotonic() - self._opened_at > START_TIMEOUT_SECONDS:
                    raise OSError("WebView2 did not show the page in time")
                return
            if self._page in ("act", "ask") and self._managed_ready() and time.monotonic() >= self._next_report:
                self._load_report()
            if self._page == "voice" and self._managed_ready() and time.monotonic() >= self._next_opinions:
                self._load_opinions()
            state = self.state()
            if state != self._sent:
                self._host.send(state)
                self._sent = state
        except OSError:
            self._fail()

    def close(self) -> None:
        if self._host is not None and self._frame is not None:
            self._host.close()
            self._frame = None
        self.available = False

    def _open(self) -> None:
        root = self._app.root
        scale = root.winfo_fpixels("1i") / 96
        width = round(SIZE[0] * scale)
        height = min(round(SIZE[1] * scale), root.winfo_screenheight() - round(90 * scale))
        html = PAGE.read_text(encoding="utf-8").replace(
            "%ICONS%", "data:image/png;base64," + base64.b64encode(ICONS.read_bytes()).decode("ascii"))
        self._classic.pack_forget()
        root.geometry(f"{width}x{height}")
        self._frame = self._app.tk.Frame(root, width=width, height=height, bg="#%02x%02x%02x" % BACKGROUND)
        self._frame.pack(fill="both", expand=True)
        root.update_idletasks()
        self._opened_at = time.monotonic()
        self._page_ready, self._sent, self._page = False, None, "home"
        self._host.open(self._frame.winfo_id(), (width, height), html, BACKGROUND)

    def _close(self) -> None:
        self._host.close()
        self._frame.destroy()
        self._frame = None
        self._page_ready, self._sent = False, None
        self._page = "home"
        self._goto = None

    def _fail(self) -> None:
        """Show the Tk window; try the page once more, then keep Tk for this session."""
        self._failures += 1
        self._retry_at = time.monotonic() + RETRY_SECONDS
        if self._frame is not None:
            self._close()
        self.available = self._failures < 2
        self._app.root.geometry("")
        self._classic.pack(padx="16p", pady=("12p", "10p"), fill="both")

    def _handle(self, message: dict[str, object]) -> None:
        app, kind = self._app, message.get("type")
        if kind == "ready":
            self._page_ready = True
            self._host.focus()
        elif kind == "page" and message.get("page") in ("home", "act", "ask", "voice"):
            self._page = message["page"]
            self._goto = None
            self._unread.discard(self._page)
        elif not self._managed_ready():
            return
        elif kind == "opinion" and isinstance(message.get("text"), str):
            self._send_opinion(str(message.get("topic")), " ".join(message["text"].split())[:OPINION_MAX_LENGTH])
        elif kind == "extra_time":
            app.next_note = self._note(message)
            app._send_extra_time_request()
        elif kind == "task":
            task = next((task for task in app._reward_tasks if task[0] == message.get("id")), None)
            if task is not None and task[3] == "assigned":
                app.next_note = self._note(message)
                app._submit_reward_task(task[:3])
        elif kind == "block" and isinstance(message.get("domain"), str):
            app.false_block_domain_var.set(message["domain"][:253])
            app.next_note = self._note(message)
            app._send_false_block_report()
            self._next_report = time.monotonic() + 3

    @staticmethod
    def _note(message: dict[str, object]) -> str:
        note = message.get("note")
        return note if isinstance(note, str) else ""

    def _load_opinions(self) -> None:
        if self._opinion_loading:
            return
        self._opinion_loading = True
        self._next_opinions = time.monotonic() + OPINION_REFRESH_SECONDS

        def load() -> None:
            try:
                self._opinions = opinion_state(self._app._request("/v1/requests", {"action": "opinions"}))
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                if self._opinions is None:
                    self._opinion_said = "Chưa tải được. Em kiểm tra mạng rồi thử lại nhé."
            else:
                if self._opinion_said.startswith("Chưa tải"):
                    self._opinion_said = ""
            self._opinion_loading = False

        threading.Thread(target=load, name="OpenGuardOpinions", daemon=True).start()

    def _send_opinion(self, topic: str, text: str) -> None:
        if self._opinion_busy:
            return
        if not text:
            self._opinion_said = "Em viết ý kiến trước đã nhé."
            return
        self._opinion_busy = True
        self._opinion_said = "Đang gửi…"

        def send() -> None:
            try:
                self._app._request("/v1/requests", {"action": "send_opinion", "topic": topic, "text": text})
            except HTTPError as exc:
                exc.close()
                self._opinion_said = (
                    "Hôm nay em đã gửi đủ 3 ý kiến. Mai em gửi tiếp nhé." if exc.code == 429
                    else "Chưa gửi được. Em thử lại nhé."
                )
            except (OSError, ValueError, TypeError):
                self._opinion_said = "Chưa gửi được. Em kiểm tra mạng rồi thử lại nhé."
            else:
                self._opinion_said = f"Đã gửi cho {self._app._recipient}."
                self._opinion_sent += 1
            self._next_opinions = 0.0
            self._opinion_busy = False

        threading.Thread(target=send, name="OpenGuardSendOpinion", daemon=True).start()

    def _managed_ready(self) -> bool:
        status = self._app._service_status
        return status is not None and status.get("device_status") in _READY

    def _load_report(self) -> None:
        if self._report_busy:
            return
        self._report_busy = True
        self._next_report = time.monotonic() + REPORT_REFRESH_SECONDS

        def load() -> None:
            try:
                self._report = report_state(self._app._request("/v1/requests", {"action": "child_report"}))
                self._report_said = ""
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                self._report_said = "Chưa tải được. Em kiểm tra mạng rồi thử lại nhé."
                self._next_report = time.monotonic() + 10
            self._report_busy = False

        threading.Thread(target=load, name="OpenGuardChildReport", daemon=True).start()

    def state(self) -> dict[str, object]:
        app = self._app
        if self._asked_at is not None and time.monotonic() - self._asked_at > WAIT_FOR_REPLY_SECONDS:
            self._asked_at = None  # The child may ask again when nobody has answered.
        task_said = app.reward_task_status_var.get()
        return {
            "time": time_state(app._service_status, app.status_var.get()),
            "ready": self._managed_ready(),
            "recipient": app._recipient,
            "tasks": [{"id": task_id, "title": title, "minutes": minutes, "waiting": status == "submitted"}
                      for task_id, title, minutes, status in app._reward_tasks],
            "task_busy": app._reward_task_active and task_said.startswith("Đang gửi"),
            "task_said": "" if task_said.startswith("Đang tải") else task_said,
            "ask_state": "sending" if app._request_active else "sent" if self._asked_at is not None else "idle",
            "ask_said": app.request_status_var.get(),
            "block_busy": app._false_block_active,
            "block_said": app.false_block_status_var.get(),
            "reply": app.parent_response_status_var.get(),
            "unread": sorted(self._unread),
            "opinions": self._opinions,
            "opinion_said": self._opinion_said,
            "opinion_busy": self._opinion_busy,
            "opinion_sent": self._opinion_sent,
            "report": self._report,
            "report_said": self._report_said,
            "goto": self._goto,
        }


def web_window(app, classic) -> ChildWebWindow | None:
    """Return the modern window, or None to keep Tk (also with OPENGUARD_TRAY_CLASSIC=1)."""
    if sys.platform != "win32" or os.environ.get("OPENGUARD_TRAY_CLASSIC") == "1":
        return None
    window = ChildWebWindow(app, classic)
    return window if window.available else None
