"""Demo only: the child's real tray page next to the parent dashboard, sharing made-up data in memory.

Nothing here is mounted by the real server. Data is synthetic and disappears when the demo stops.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.services.child_voice import OPINION_TOPICS, NotePayload, OpinionText, clean_text, with_parent_note
from app.tray_web import ICONS, PAGE, change_rows_state

router = APIRouter()
_PARENT = "Mẹ"
DEMO_CHANGES = [
    {"change": "Khoá trò chơi", "action": "child.manual_lock", "created_at": "07/12/2026 19:05",
     "rows": [{"what": "Trò chơi", "now": "đang khoá", "was": ""}]},
    {"change": "Giờ dùng máy mỗi ngày", "action": "policy.quota.update", "created_at": "06/12/2026 14:42",
     "rows": [{"what": "Ngày thường", "now": "2 giờ", "was": "1 giờ 30 phút"},
              {"what": "Cuối tuần", "now": "3 giờ", "was": "2 giờ 30 phút"}]},
    {"change": "Khung giờ được dùng máy", "action": "policy.weekly_schedule.update", "created_at": "06/12/2026 08:00",
     "rows": [{"what": "Thứ 2 đến Thứ 6", "now": "17:00 – 20:30", "was": "17:00 – 20:00"}]},
    {"change": "Ứng dụng", "action": "policy.applications.update", "created_at": "05/12/2026 18:20",
     "rows": [{"what": "mspaint.exe", "now": "được dùng", "was": "bị chặn", "app": True}]},
    {"change": "Trang web", "action": "policy.domains.update", "created_at": "05/12/2026 18:12",
     "rows": [{"what": "library.example", "now": "luôn mở được", "was": ""}]},
]
_BRIDGE = """<script>
window.chrome=window.chrome||{};
(()=>{let draw=null,last="";
const read=r=>r.json().then(s=>{const k=JSON.stringify(s);if(draw&&k!==last){last=k;draw({data:s})}});
const pull=()=>fetch("/demo/tray",{cache:"no-store"}).then(read).catch(()=>{});
Object.defineProperty(window.chrome,"webview",{configurable:true,value:{
 addEventListener:(_,f)=>{draw=f},
 postMessage:m=>fetch("/demo/tray",{method:"POST",headers:{"Content-Type":"application/json"},body:m}).then(read).catch(()=>{})}});
setInterval(pull,1000)})();
</script>"""


def _now() -> str:
    return datetime.now().strftime("%H:%M %d/%m/%Y")


class Family:
    """One pretend child and parent."""

    def __init__(self) -> None:
        self.page = "home"
        self.unread: set[str] = set()
        self.reply = self.ask_said = self.block_said = self.task_said = self.opinion_said = ""
        self.added = 25
        self.sent = 0
        self.next_id = 300
        self.task = {"id": "demo-task-105", "title": "Dọn bàn học", "minutes": 10}
        self.requests = [
            {"kind": "extra_time", "id": "101", "minutes": 15, "when": "14:30 06/12/2026", "status": "pending",
             "child_note": "Con chưa làm xong bài", "parent_note": ""},
            {"kind": "reward", "id": "demo-task-104", "title": "Hoàn thành bài tập Toán", "minutes": 15,
             "when": "14:10 06/12/2026", "status": "pending", "child_note": "", "parent_note": ""},
            {"kind": "false_block", "id": "205", "domain": "study.example", "when": "14:42 06/12/2026",
             "status": "pending", "child_note": "Cô giáo gửi trang này", "parent_note": ""},
            {"kind": "extra_time", "id": "87", "minutes": 15, "when": "19:03 04/12/2026", "status": "rejected",
             "child_note": "Con muốn xem nốt video", "parent_note": "Đến giờ ngủ rồi con"},
            {"kind": "extra_time", "id": "80", "minutes": 15, "when": "19:10 03/12/2026", "status": "rejected",
             "child_note": "", "parent_note": ""},
        ]
        self.opinions = [
            {"id": "demo-opinion-1", "topic": "time", "text": "Cuối tuần cho con chơi thêm 30 phút được không ạ?",
             "status": "new", "reply": "", "when": "15:05 06/12/2026"},
            {"id": "demo-opinion-2", "topic": "content", "text": "Con muốn dùng ứng dụng vẽ để làm bài mỹ thuật",
             "status": "replied", "reply": "Được, bố mẹ mở cho con", "when": "18:20 05/12/2026"},
        ]

    def find(self, rows: list[dict[str, object]], ref: str) -> dict[str, object]:
        row = next((item for item in rows if item["id"] == ref), None)
        if row is None:
            raise HTTPException(status_code=404, detail="request_not_found")
        return row

    def tell(self, page: str, message: str) -> None:
        self.reply = message
        if self.page != page:
            self.unread.add(page)

    def ask(self, kind: str, note: object, **extra: object) -> None:
        self.next_id += 1
        note = clean_text(note) if isinstance(note, str) else ""
        self.requests.insert(0, {"kind": kind, "id": str(self.next_id), "when": _now(), "status": "pending",
                                 "child_note": note[:200], "parent_note": "", **extra})

    def child_acts(self, message: dict[str, object]) -> None:
        kind = message.get("type")
        if kind == "page":
            self.page = str(message.get("page"))
            self.unread.discard(self.page)
        elif kind == "extra_time":
            self.ask("extra_time", message.get("note"), minutes=15)
            self.ask_said = ""
        elif kind == "block":
            domain = str(message.get("domain", ""))[:80]
            self.ask("false_block", message.get("note"), domain=domain)
            self.block_said = f"Đã gửi {domain} cho {_PARENT} xem lại."
        elif kind == "task" and self.task:
            self.ask("reward", message.get("note"), id=self.task["id"], title=self.task["title"], minutes=10)
            self.task_said = f"Đã báo xong “{self.task['title']}”."
            self.task = None
        elif kind == "opinion":
            text = clean_text(str(message.get("text", "")))[:300]
            if not text:
                self.opinion_said = "Em viết ý kiến trước đã nhé."
            elif self.sent >= 3:
                self.opinion_said = "Hôm nay em đã gửi đủ 3 ý kiến. Mai em gửi tiếp nhé."
            elif message.get("topic") in OPINION_TOPICS:
                self.next_id += 1
                self.sent += 1
                self.opinions.insert(0, {"id": f"demo-opinion-{self.next_id}", "topic": message["topic"], "text": text,
                                         "status": "new", "reply": "", "when": _now()})
                self.opinion_said = f"Đã gửi cho {_PARENT}."

    def decide(self, ref: str, decision: str, note: str) -> None:
        row = self.find(self.requests, ref)
        if row["status"] != "pending":
            raise HTTPException(status_code=409, detail="request_already_decided")
        row["status"], row["parent_note"] = decision, note
        yes = decision == "approved"
        if yes and row["kind"] != "false_block":
            self.added += int(row["minutes"])
        message = {
            "extra_time": "đã đồng ý cho em thêm 15 phút." if yes else "chưa đồng ý cho em thêm 15 phút.",
            "false_block": f"{'đã cho phép' if yes else 'chưa đồng ý mở'} trang web {row.get('domain')}.",
            "reward": f"{'đã duyệt' if yes else 'chưa đồng ý'} nhiệm vụ “{row.get('title')}”.",
        }[str(row["kind"])]
        self.tell("ask", with_parent_note(f"{_PARENT} {message}", note, _PARENT, rejected=not yes))

    def opinion_views(self) -> list[dict[str, object]]:
        return [{**item, "topic_label": OPINION_TOPICS[str(item["topic"])]["label"]} for item in self.opinions]

    def tray(self) -> dict[str, object]:
        """The same shape as ``ChildWebWindow.state``."""
        waiting = [row for row in self.requests if row["status"] == "pending"]
        names = {"extra_time": "Xin thêm 15 phút", "false_block": "Báo chặn nhầm", "reward": "Nhiệm vụ"}
        task_rows = [{"id": row["id"], "title": row["title"], "minutes": row["minutes"], "waiting": True}
                     for row in waiting if row["kind"] == "reward"]
        if self.task:
            task_rows.insert(0, {**self.task, "waiting": False})
        limit, used = 120 + self.added, 85
        return {
            "time": {"mood": "ok", "words": "", "note": "", "caption": "Em còn", "number": limit - used, "unit": "phút",
                     "limit": limit, "used": used},
            "ready": True, "recipient": _PARENT, "tasks": task_rows, "task_busy": False, "task_said": self.task_said,
            "ask_state": "sent" if any(row["kind"] == "extra_time" for row in waiting) else "idle",
            "ask_said": self.ask_said, "block_busy": False, "block_said": self.block_said, "reply": self.reply,
            "unread": sorted(self.unread), "goto": None, "report_said": "",
            "opinions": {"left": max(0, 3 - self.sent), "items": [
                {"topic": item["topic_label"], "text": item["text"], "status": item["status"], "reply": item["reply"],
                 "at": item["when"]} for item in self.opinion_views()]},
            "opinion_said": self.opinion_said, "opinion_busy": False, "opinion_sent": self.sent,
            "report": {
                "today": "1 giờ 25 phút", "since": "06/12",
                "apps": [{"name": "Microsoft Word", "duration": "42 phút", "icon": "word", "share": 1},
                         {"name": "Google Chrome", "duration": "28 phút", "icon": "chrome", "share": 0.67}],
                "domains": [{"name": "hoclieu.example", "count": 12, "icon": "globe"}],
                "block_total": 1, "blocks": [{"name": "game.example", "at": "13:02 06/12", "icon": "globe"}],
                "changes": [{"change": item["change"], "at": item["created_at"],
                             "rows": change_rows_state(item)} for item in DEMO_CHANGES],
                "requests": [{
                    "kind": names[str(row["kind"])] + (f": {row.get('domain') or row.get('title')}"
                                                       if row["kind"] != "extra_time" else ""),
                    "status": row["status"], "at": row["when"], "child_note": row["child_note"],
                    "parent_note": row["parent_note"]} for row in self.requests],
            },
        }

    def dashboard_child(self) -> dict[str, object]:
        """The parts of the dashboard's first profile that follow this demo."""
        waiting = [row for row in self.requests if row["status"] == "pending"]
        counts = {kind: sum(row["kind"] == kind for row in waiting) for kind in ("extra_time", "false_block", "reward")}
        new = [item for item in self.opinion_views() if item["status"] == "new"]
        return {"pending": {**counts, "total": len(waiting)}, "pending_items": waiting, "opinions": new,
                "new_opinions": len(new)}

    def request_page(self) -> dict[str, list[dict[str, object]]]:
        def rows(kind: str) -> list[dict[str, object]]:
            return [{**row, "at": datetime.strptime(str(row["when"]), "%H:%M %d/%m/%Y").strftime("%Y-%m-%dT%H:%M:00+07:00"),
                     "platform": "Windows 11 x64 (demo)", "device_id": "demo-device-01"}
                    for row in self.requests if row["kind"] == kind]

        return {
            "requests": [{**row, "event_id": row["id"], "subject": "extra_time", "requested_at": row["at"],
                          "decision": None if row["status"] == "pending" else row["status"]} for row in rows("extra_time")],
            "reports": [{**row, "report_id": row["id"], "created_at": row["at"]} for row in rows("false_block")],
            "tasks": [{**row, "reward_minutes": row["minutes"], "submitted_at": row["at"],
                       "status": "submitted" if row["status"] == "pending" else row["status"]} for row in rows("reward")],
        }


class _Holder:
    family = Family()


def family() -> Family:
    return _Holder.family


# The parent page posts the same requests as on the real server.
@router.post("/parent/children/{child_id}/requests/{request_type}/{request_id}/{decision}", include_in_schema=False)
@router.post("/parent/children/{child_id}/reward-tasks/{request_id}/{decision}", include_in_schema=False)
def decide(request_id: str, decision: str, child_id: str, request_type: str = "reward",
           payload: NotePayload | None = None) -> dict[str, str]:
    if decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=404)
    family().decide(request_id, decision, payload.note if payload else "")
    return {"decision": decision, "message": "Đã lưu trong bản demo."}


@router.post("/parent/children/{child_id}/opinions/{opinion_id}/seen", include_in_schema=False)
def seen(child_id: str, opinion_id: str) -> dict[str, str]:
    item = family().find(family().opinions, opinion_id)
    if item["status"] == "new":
        item["status"] = "seen"
    return {"status": str(item["status"])}


@router.post("/parent/children/{child_id}/opinions/{opinion_id}/reply", include_in_schema=False)
def reply(child_id: str, opinion_id: str, payload: OpinionText) -> dict[str, str]:
    item = family().find(family().opinions, opinion_id)
    item["status"], item["reply"] = "replied", payload.text
    if family().page != "voice":
        family().unread.add("voice")
    return {"status": "replied", "reply": payload.text}


@router.get("/demo/tray", include_in_schema=False)
def tray_state() -> JSONResponse:
    return JSONResponse(family().tray(), headers={"Cache-Control": "no-store"})


@router.post("/demo/tray", include_in_schema=False)
async def tray_message(request: Request) -> JSONResponse:
    message = json.loads(await request.body())
    if isinstance(message, dict):
        family().child_acts(message)
    return tray_state()


@router.post("/demo/reset", include_in_schema=False)
def reset() -> dict[str, bool]:
    _Holder.family = Family()
    return {"ok": True}


@router.get("/child-tray-preview", response_class=HTMLResponse, include_in_schema=False)
def child_tray() -> HTMLResponse:
    """Serve the tray's own page; only the bridge to Windows is replaced."""
    html = PAGE.read_text(encoding="utf-8")
    html = html.replace("%ICONS%", "data:image/png;base64," + base64.b64encode(ICONS.read_bytes()).decode("ascii"))
    html = html.replace("default-src 'none';", "default-src 'none'; connect-src 'self';", 1)
    return HTMLResponse(html.replace("<style>", _BRIDGE + "<style>", 1), headers={"Cache-Control": "no-store"})


@router.get("/family-preview", response_class=HTMLResponse, include_in_schema=False)
def family_preview() -> HTMLResponse:
    page = Path(__file__).resolve().parent.parent / "design" / "family-preview.html"
    return HTMLResponse(page.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})
