"""Verify the WebView2 tray window with synthetic data: states, actions, hiding, reopening and fallback."""

from __future__ import annotations

import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from app.tray_web import BACKGROUND, PAGE, report_state, time_state  # noqa: E402
from app.webview_host import WebViewHost, runtime_version  # noqa: E402
from app.tray_agent import WEB_FILTER_TEXT, enable_dpi_awareness  # noqa: E402
from demo_tray import TASKS, DemoTray  # noqa: E402

QUIET = "OpenGuard đang chạy bình thường."


def check(name: str, passed: bool) -> None:
    print(f"{'PASS' if passed else 'FAIL'}: {name}")
    if not passed:
        raise SystemExit(1)


def wait(root, condition, seconds: float = 60) -> bool:
    """Run the Tk loop until the condition holds."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        if condition():
            return True
        time.sleep(0.02)
    return False


def check_states() -> None:
    base = {"device_status": "paired", "server_connectivity": "online", "limit_seconds": 8700, "remaining_seconds": 3540}
    normal = time_state(base, QUIET)
    check("59 minutes left, 86 of 145 used, no note",
          (normal["mood"], normal["number"], normal["unit"], normal["used"], normal["limit"], normal["note"])
          == ("ok", 59, "phút", 86, 145, ""))
    moods = {
        "low": base | {"remaining_seconds": 480},
        "out": base | {"remaining_seconds": 0, "quota_lock_due": True},
        "lock": base | {"parent_lock": True},
        "off": base | {"server_connectivity": "offline"},
    }
    check("mood follows low time, no time, parent lock and lost network",
          all(time_state(status, QUIET)["mood"] == mood for mood, status in moods.items()))
    check("seconds are shown in the last minute", time_state(base | {"remaining_seconds": 40}, QUIET)["unit"] == "giây")
    check("no service and an unpaired machine show no time",
          time_state(None, "x")["number"] is None and time_state({"device_status": "unpaired"}, "x")["number"] is None)
    for state, text in WEB_FILTER_TEXT.items():
        check(f"web filter {state} is told to the child", time_state(base, text)["note"] == text)
    page = PAGE.read_text(encoding="utf-8")
    check("page has a strict policy and never inserts HTML",
          "default-src 'none'" in page and not any(
              word in page for word in ("innerHTML", "insertAdjacentHTML", "outerHTML", "http://", "https://", "eval(")))
    report = report_state(DemoTray._request(None, "/v1/requests", {"action": "child_report"}))
    check("report keeps names, icons and relative bars",
          [(app["name"], app["icon"], app["share"]) for app in report["apps"]]
          == [("Microsoft Word", "word", 1.0), ("Google Chrome", "chrome", 0.667)] and report["block_total"] == 2)


def check_navigation(tray) -> None:
    """A page cannot leave: the script must still be running after it tries."""
    frame = tray.tk.Toplevel(tray.root)
    frame.update()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        host = WebViewHost(Path(folder))
        html = ("<script>setTimeout(()=>{location.href='https://127.0.0.1:9/';"
                "setTimeout(()=>chrome.webview.postMessage('{\"type\":\"still\"}'),1500)},200)</script>")
        host.open(frame.winfo_id(), (200, 200), html, BACKGROUND)
        seen: list[dict[str, object]] = []
        wait(tray.root, lambda: seen.extend(host.pump()) or bool(seen))
        check("the page cannot navigate away", seen == [{"type": "still"}])
        host.close()
        wait(tray.root, lambda: False, 0.5)
    frame.destroy()


def main() -> int:
    check_states()
    if runtime_version() is None:
        print("NOT RUN: WebView2 runtime is missing; window checks skipped")
        return 1
    enable_dpi_awareness()  # As the real tray; WebView2 refuses to share a folder across modes.
    tray = DemoTray()
    errors: list[str] = []
    tray.root.report_callback_exception = lambda *exc: errors.append("".join(traceback.format_exception(*exc)[-2:]))
    web, root = tray._web, tray.root
    try:
        check("modern window is selected", web is not None)
        check("page opens and receives data", wait(root, lambda: web._page_ready and web._sent and web._sent["ready"]))
        web._failures = 0  # A slow first start may have used the one retry that is checked below.
        check("tasks and recipient reach the page",
              wait(root, lambda: web._sent and len(web._sent["tasks"]) == len(TASKS) and web._sent["recipient"] == "Mẹ"))

        for bad in ({}, {"type": "exit"}, {"type": "page", "page": ["home"]}, {"type": "task", "id": "x"},
                    {"type": "block", "domain": 5}):
            web._handle(bad)
        check("unknown messages change nothing", web._page == "home" and not tray._reward_task_active)

        web._handle({"type": "extra_time"})
        check("asking for time waits for the parent", wait(root, lambda: web._sent and web._sent["ask_state"] == "sent"))
        tray._display_parent_response({"decision_id": "demo", "message": "Mẹ đồng ý thêm 15 phút."})
        check("the answer frees the button and marks the tab",
              wait(root, lambda: web._sent and web._sent["ask_state"] == "idle" and web._sent["unread"] and "Mẹ" in web._sent["reply"]))
        web._handle({"type": "page", "page": "ask"})
        check("opening the parent page clears the mark and loads the report",
              wait(root, lambda: web._sent and not web._sent["unread"] and web._sent["report"] is not None))
        web._handle({"type": "task", "id": TASKS[0]["id"]})
        check("a finished task waits for approval", wait(root, lambda: web._sent and web._sent["tasks"][0]["waiting"]))
        web._handle({"type": "block", "domain": "not a domain"})
        check("a wrong address is explained", wait(root, lambda: web._sent and "chưa đúng" in web._sent["block_said"]))

        tray.hide_window()
        check("hiding closes the browser view", wait(root, lambda: not web.visible and not web._host.ready))
        tray.false_block_domain_var.set("game.example")
        tray._open_false_block_panel()
        tray.show_window()
        check("reopening shows the blocked address",
              wait(root, lambda: web._page_ready and web._sent and (web._page == "ask" or web._sent["goto"])))
        check("the page follows to the parent tab", wait(root, lambda: web._page == "ask"))
        check_navigation(tray)

        web._host._events.put(("failed", "test"))
        check("a failure shows the Tk window meanwhile", wait(root, lambda: web._classic.winfo_viewable(), 2))
        check("one failure reopens the page", wait(root, lambda: web._failures == 1 and web._page_ready and web._sent))
        web._host._events.put(("failed", "test"))
        check("a second failure returns to the Tk window",
              wait(root, lambda: not web.available and web._classic.winfo_viewable()
                   and any(page.winfo_viewable() for page in tray._pages.values())))
        before = tray.timer_var.get()
        check("the countdown keeps running", wait(root, lambda: tray.timer_var.get() != before, 5))
        check("no callback errors", not errors)
    finally:
        print("\n".join(errors), end="")
        tray.close()
    print("Tray web window verification: PASS (synthetic data; no service, server or lock)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
