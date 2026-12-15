"""TASK-081: the Windows service runtime credits approved reward tasks once and relays tray submissions."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.agent_runtime import AgentRuntime  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402

CHILD = "task081-child"
TASK_APPROVED = "11111111-1111-4111-8111-111111111111"
TASK_ASSIGNED = "22222222-2222-4222-8222-222222222222"
TASK_REJECTED = "33333333-3333-4333-8333-333333333333"


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


class FakeApi:
    base_url = "https://agent.example"

    def __init__(self) -> None:
        self.rows: list[dict[str, object]] = []
        self.posts: list[tuple[str, dict[str, object], str | None]] = []

    def open(self, request):
        self.gets = getattr(self, "gets", 0) + 1
        check(request.full_url == self.base_url + "/device/reward-tasks", f"Unexpected GET {request.full_url}")
        check(request.get_header("Authorization") == "Bearer device-token", "Device token missing")
        return io.BytesIO(json.dumps(self.rows).encode("utf-8"))

    def post(self, path: str, payload: dict[str, object], token: str | None = None):
        self.posts.append((path, payload, token))
        return {"task_id": path.split("/")[3], "status": "submitted"}


def make_runtime(store: LocalStateStore, api: FakeApi, logs: list[str]) -> AgentRuntime:
    runtime = AgentRuntime.__new__(AgentRuntime)
    runtime.store = store
    runtime.api = api
    runtime.state = {"child_id": CHILD, "device_id": "reward-device", "access_token": "device-token"}
    runtime.log = logs.append
    runtime._command_lock = threading.Lock()
    runtime.device_status = "paired"
    runtime.tray_present = lambda: True
    runtime.stop_event = threading.Event()
    return runtime


def task(task_id: str, status: str, minutes: int = 15, child_id: str = CHILD) -> dict[str, object]:
    return {"id": task_id, "child_id": child_id, "title": "Đọc sách 20 phút", "status": status,
            "reward_minutes": minutes, "created_at": "2026-12-11T00:00:00Z"}


def main() -> None:
    day = datetime.now().astimezone().date().isoformat()
    with tempfile.TemporaryDirectory(prefix="ogk-task081-managed-") as directory:
        store = LocalStateStore(Path(directory) / "agent.sqlite3")
        api, logs = FakeApi(), []
        runtime = make_runtime(store, api, logs)

        api.rows = [task(TASK_APPROVED, "approved"), task(TASK_ASSIGNED, "assigned"), task(TASK_REJECTED, "rejected")]
        runtime._sync_reward_tasks("device-token")
        check(store.reward_seconds(child_id=CHILD, local_day=day) == 900, "Approved task not credited")
        check(logs == ["Applied one-time task reward: 15 minutes"], f"Unexpected log {logs}")
        print("Service sync credits only the approved task, 900 seconds: PASS")

        runtime._sync_reward_tasks("device-token")
        reopened = make_runtime(LocalStateStore(Path(directory) / "agent.sqlite3"), api, logs)
        reopened._sync_reward_tasks("device-token")
        check(store.reward_seconds(child_id=CHILD, local_day=day) == 900, "Approved task credited twice")
        check(len(logs) == 1, "Duplicate reward log after repeat sync")
        print("Repeat sync and service restart do not credit the task again: PASS")

        api.rows = [task(TASK_APPROVED, "approved", child_id="other-child")]
        try:
            runtime._sync_reward_tasks("device-token")
        except ValueError:
            pass
        else:
            raise RuntimeError("Out-of-scope reward row accepted")
        api.rows = [task(TASK_ASSIGNED, "approved", minutes=True)]  # type: ignore[arg-type]
        try:
            runtime._sync_reward_tasks("device-token")
        except ValueError:
            pass
        else:
            raise RuntimeError("Malformed reward minutes accepted")
        check(store.reward_seconds(child_id=CHILD, local_day=day) == 900, "Rejected rows changed the credit")
        print("Other-child and malformed rows are rejected without credit: PASS")

        api.rows = [task(TASK_ASSIGNED, "assigned")]
        listed = runtime.tray_request({"action": "reward_tasks"})
        check(listed == {"tasks": [{"id": TASK_ASSIGNED, "title": "Đọc sách 20 phút", "status": "assigned",
                                    "reward_minutes": 15}]}, f"Unexpected tray list {listed}")
        result = runtime.tray_request({"action": "submit_reward_task", "task_id": TASK_ASSIGNED})
        check(result["status"] == "submitted", "Submission not relayed")
        check(api.posts == [(f"/device/reward-tasks/{TASK_ASSIGNED}/submit", {}, "device-token")], "Wrong submit call")
        for bad in ({"action": "submit_reward_task", "task_id": "../parent"},
                    {"action": "submit_reward_task", "task_id": TASK_ASSIGNED, "extra": 1},
                    {"action": "reward_tasks", "child_id": "other-child"}):
            try:
                runtime.tray_request(bad)
            except ValueError:
                continue
            raise RuntimeError(f"Unsafe tray payload accepted: {bad}")
        check(len(api.posts) == 1, "Unsafe payload reached the server")
        print("Tray IPC lists minimal task fields and submits only a UUID task ID: PASS")

        api.rows = [task(TASK_ASSIGNED, "submitted"), task(TASK_REJECTED, "rejected")]
        runtime._sync_reward_tasks("device-token")
        gets = api.gets
        status = runtime.tray_request({"action": "reward_task_status", "task_id": TASK_ASSIGNED})
        check(status == {"task_id": TASK_ASSIGNED, "status": "submitted", "note": ""}, f"Unexpected status {status}")
        check(api.gets == gets, "Status poll must not call the server")
        check(runtime.tray_request({"action": "reward_task_status", "task_id": TASK_REJECTED})["status"] == "rejected",
              "Rejected decision not reported")
        api.rows = [task(TASK_ASSIGNED, "approved", minutes=20) | {"parent_note": "Giỏi lắm"}]
        runtime._sync_reward_tasks("device-token")
        check(store.reward_seconds(child_id=CHILD, local_day=day) == 900 + 1200, "Second approval not credited")
        check(runtime.tray_request({"action": "reward_task_status", "task_id": TASK_ASSIGNED})
              == {"task_id": TASK_ASSIGNED, "status": "approved", "note": "Giỏi lắm"},
              "Approved decision or the parent's note not reported after the grant")
        check(runtime.tray_request({"action": "reward_task_status", "task_id": TASK_REJECTED})["status"] is None,
              "Task absent from the last sync must report no status")
        for bad in ({"action": "reward_task_status", "task_id": "../x"},
                    {"action": "reward_task_status", "task_id": TASK_ASSIGNED, "child_id": "x"}):
            try:
                runtime.tray_request(bad)
            except ValueError:
                continue
            raise RuntimeError(f"Unsafe status payload accepted: {bad}")
        print("Service reports the synchronized decision locally, approved only after the grant: PASS")

        from app.tray_agent import TrayApplication

        class Var:
            value = "Đã báo xong"

            def set(self, value: str) -> None:
                self.value = value

            def get(self) -> str:
                return self.value

        tray = TrayApplication.__new__(TrayApplication)
        tray.reward_task_status_var = Var()
        tray._reward_note, tray._web = "", None
        tray._reward_task_pending = (TASK_ASSIGNED, "Đọc sách", 15)
        for pending in ("assigned", "submitted", None):
            tray._apply_reward_task_status(pending)
            check(tray._reward_task_pending is not None and tray.reward_task_status_var.value == "Đã báo xong",
                  f"Tray changed on non-final status {pending}")
        tray._apply_reward_task_status("approved")
        check(tray.reward_task_status_var.value == "Phụ huynh đã duyệt “Đọc sách”. Đã cộng 15 phút thưởng."
              and tray._reward_task_pending is None, "Tray did not show the approval")
        tray._reward_task_pending = (TASK_REJECTED, "Dọn phòng", 10)
        tray._apply_reward_task_status("rejected")
        check(tray.reward_task_status_var.value == "Phụ huynh chưa đồng ý nhiệm vụ “Dọn phòng”. Không cộng thêm thời gian."
              and tray._reward_task_pending is None, "Tray did not show the rejection")
        tray._reward_task_pending = (TASK_ASSIGNED, "Đọc sách", 15)
        tray._reward_note, tray._recipient = "Giỏi lắm", "Bố mẹ"
        tray._apply_reward_task_status("approved")
        check(tray.reward_task_status_var.value.endswith("Đã cộng 15 phút thưởng. Bố mẹ viết: “Giỏi lắm”"),
              "Tray did not show the parent's note")
        print("Tray replaces the pending label with the parent's decision and note: PASS")
    print("TASK-081 managed reward verification: PASS (temporary database removed; synthetic tasks only)")


if __name__ == "__main__":
    main()
