"""Open the real child tray with synthetic data, without the service, a server or any lock.

Nothing is read from or changed on this computer. Parent code in the demo: 2468.
``--check`` runs for a few seconds, prints what the window shows and closes.
"""

from __future__ import annotations

import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.tray_agent import TrayApplication, enable_dpi_awareness, set_app_identity  # noqa: E402

LIMIT_MINUTES, USED_MINUTES = 145, 85
TASKS = [
    {"id": "11111111-1111-4111-8111-111111111111", "title": "Đọc sách 20 trang", "status": "assigned", "reward_minutes": 15},
    {"id": "22222222-2222-4222-8222-222222222222", "title": "Dọn bàn học", "status": "submitted", "reward_minutes": 10},
]

OPINIONS: list[dict[str, object]] = []


class DemoActivity:
    """Stands in for the Windows activity reader, so the demo observes and locks nothing."""

    def sample(self) -> dict[str, object]:
        return {"workstation_locked": False, "idle_seconds": 0}

    def foreground_process_id(self) -> None:
        return None

    def request_console_lock(self, _sid: str) -> bool:
        return False


class DemoTray(TrayApplication):
    def __init__(self) -> None:
        self._demo_end = time.monotonic() + (LIMIT_MINUTES - USED_MINUTES) * 60
        super().__init__(modern_window=True)
        self._activity = DemoActivity()
        self.token = "demo"
        self.root.title("OpenGuard Kids (demo, dữ liệu giả)")

    def _request(self, path: str, payload: dict[str, object] | None = None) -> dict[str, object]:
        if path != "/v1/requests":
            return {
                "device_status": "paired", "policy_status": "cached_valid", "server_connectivity": "online",
                "limit_seconds": LIMIT_MINUTES * 60, "remaining_seconds": max(0, int(self._demo_end - time.monotonic())),
            }
        action, now = payload["action"], datetime.now()
        if action == "extra_time":
            return {"queued": True}
        if action == "opinions":
            return {"left": 3 - len(OPINIONS), "opinions": OPINIONS}
        if action == "send_opinion":
            labels = {"time": "Giờ chơi", "content": "Trang web, ứng dụng", "rule": "Quy định", "other": "Chuyện khác"}
            OPINIONS.insert(0, {"topic_label": labels[payload["topic"]], "text": payload["text"], "status": "new",
                                "reply": "", "when": now.strftime("%H:%M %d/%m/%Y")})
            return dict(OPINIONS[0])
        if action == "responses":
            return {"responses": [], "recipient": "Mẹ"}
        if action == "reward_tasks":
            return {"tasks": [dict(task) for task in TASKS]}
        if action == "submit_reward_task":
            task = next(task for task in TASKS if task["id"] == payload["task_id"])
            task["status"] = "submitted"
            return dict(task)
        if action == "reward_task_status":
            return {"task_id": payload["task_id"], "status": "submitted"}
        if action == "exit":
            code = payload["code"]
            if code == "2468":
                return {"allowed": True}
            return {"allowed": False, "reason": "wrong_code" if code else "code_required", "attempts_left": 4}
        if action == "child_report":
            stamp = now.strftime("%H:%M %d/%m")
            return {
                "today": "1 giờ 25 phút", "date": now.strftime("%d/%m/%Y"), "since": now.strftime("%d/%m"),
                "apps": [{"name": "winword.exe", "duration": "42 phút"}, {"name": "chrome.exe", "duration": "28 phút"}],
                "domains": [{"name": "hoclieu.example", "count": 12}, {"name": "video.example", "count": 5}],
                "blocked_apps": 1, "blocked_domains": 1,
                "blocks": [{"kind": "Ứng dụng", "subject": "game-demo.exe", "occurred_at": stamp},
                           {"kind": "Trang web", "subject": "game.example", "occurred_at": stamp}],
                "requests": [{"kind": "Xin thêm 15 phút", "status": "approved", "requested_at": stamp}],
                "changes": [{"change": "Giờ mỗi ngày", "before": "90 phút", "after": "120 phút", "created_at": stamp}],
            }
        return {"status": "ok"}


def main() -> int:
    set_app_identity()
    enable_dpi_awareness()
    tray = DemoTray()
    tray.show_window()
    if "--check" not in sys.argv[1:]:
        tray.run()
        return 0
    errors: list[str] = []
    tray.root.report_callback_exception = lambda *exc: errors.append("".join(traceback.format_exception(*exc)[-2:]))
    seen: list[str] = []
    tray.root.after(3000, lambda: seen.append(tray.timer_var.get()))
    tray.root.after(4000, lambda: tray._web and tray._web._handle({"type": "page", "page": "act"}))

    def finish() -> None:
        seen.extend([tray.timer_var.get(), tray.status_var.get(), tray._recipient_text.get(),
                     tray._quota_detail.get().replace("\n", " | "),
                     f"Modern window: {bool(tray._web and tray._web._page_ready and tray._web._sent)}",
                     f"Report loaded: {bool(tray._web and tray._web._report)}"])
        tray.close()

    tray.root.after(7000, finish)
    tray.root.mainloop()
    print("\n".join(seen))
    print("\n".join(errors) or "No errors")
    still_counting = seen[0] != seen[1]
    print("Tray demo check:", "PASS" if still_counting and not errors else "FAIL")
    return 0 if still_counting and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
