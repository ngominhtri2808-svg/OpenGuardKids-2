"""A newly paired computer never collects task rewards approved before it was paired."""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.encoders import jsonable_encoder  # noqa: E402

from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import Child, Device, Parent  # noqa: E402
from app.routes import reward_tasks as routes  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.reward_tasks import create_reward_task, decide_reward_task, submit_reward_task  # noqa: E402
from verify_task081_managed_reward import make_runtime  # noqa: E402


def main() -> None:
    failed = []

    def check(message: str, actual: object, expected: object) -> None:
        print(f"{'PASS' if actual == expected else 'FAIL'}: {message}" + ("" if actual == expected else f" (got {actual}, expected {expected})"))
        if actual != expected:
            failed.append(message)

    os.environ["OPENGUARD_DATA_KEY_B64"] = base64.b64encode(b"r" * 32).decode()
    os.environ["OPENGUARD_DATA_KEY_ID"] = "reward-new-device-test"
    cipher, now = DataCipher.from_environment(), datetime.now(timezone.utc)
    day = datetime.now().astimezone().date().isoformat()
    with tempfile.TemporaryDirectory(prefix="ogk-reward-device-") as temp:
        engine, sessions = create_store(Path(temp) / "server.sqlite3")
        try:
            with sessions() as db:
                parent = Parent(email_lookup_hash=b"a" * 32, email_ciphertext=b"x", email_nonce=b"n" * 12,
                                email_key_id="test", password_hash="test")
                db.add(parent)
                db.flush()
                child = Child(parent_id=parent.id, display_name_ciphertext=b"x", display_name_nonce=b"n" * 12,
                              display_name_key_id="test")
                db.add(child)
                db.flush()

                def device(paired: datetime) -> str:
                    row = Device(child_id=child.id, fingerprint_minimal={}, device_secret_hash=os.urandom(32), enrolled_at=paired)
                    db.add(row)
                    db.flush()
                    return row.id

                def reward(minutes: int, decided: datetime | None, decision: str = "approved") -> str:
                    task = create_reward_task(db, parent_id=parent.id, child_id=child.id, title=f"Việc {minutes}",
                                              reward_minutes=minutes, cipher=cipher)
                    if decided is not None:
                        submit_reward_task(db, task_id=task.id, child_id=child.id)
                        decide_reward_task(db, task_id=task.id, parent_id=parent.id, child_id=child.id, decision=decision)
                        task.decided_at = decided
                    db.flush()
                    return task.id

                old_device, new_device = device(now - timedelta(days=200)), device(now - timedelta(hours=1))
                expired = reward(50, now - timedelta(days=90, hours=6))  # Waits for the daily server clean-up.
                reward(30, now - timedelta(days=40))
                reward(20, now - timedelta(hours=2))
                waiting = reward(10, None)
                child_id = child.id
                db.commit()

            current = {}
            routes._device = lambda _credentials, db: db.get(Device, current["id"])

            def listed() -> list[dict[str, object]]:
                with sessions() as db:
                    return jsonable_encoder(routes.list_device_reward_tasks(None, db))

            class Api:
                base_url = "https://agent.example"

                def open(self, _request):
                    return io.BytesIO(json.dumps(listed()).encode("utf-8"))

            def sync(device_id: str, name: str) -> int:
                """Minutes credited today after one sync of that computer."""
                current["id"] = device_id
                store = LocalStateStore(Path(temp) / f"{name}.sqlite3")
                runtime = make_runtime(store, Api(), [])
                runtime.state["child_id"] = child_id
                runtime._app_event = lambda *_args: None
                runtime._sync_reward_tasks("device-token")
                return store.reward_seconds(child_id=child_id, local_day=day) // 60

            check("a newly paired computer gets no earlier rewards", sync(new_device, "new"), 0)
            check("a computer paired long ago still collects rewards it missed", sync(old_device, "old"), 50)
            rows = {row["id"]: row["status"] for row in listed()}
            check("a reward past the 90-day record is not offered again", expired in rows, False)
            current["id"] = new_device
            rows = {row["id"]: row["status"] for row in listed()}
            check("the new computer still lists open tasks", rows.get(waiting), "assigned")

            with sessions() as db:
                submit_reward_task(db, task_id=waiting, child_id=child_id)
                decide_reward_task(db, task_id=waiting, parent_id=db.get(Child, child_id).parent_id, child_id=child_id, decision="approved")
                db.commit()
            check("a reward approved after pairing is credited", sync(new_device, "new"), 10)
            check("and only once", sync(new_device, "new"), 10)
        finally:
            engine.dispose()
    if failed:
        raise SystemExit(f"New-device reward verification: FAIL ({len(failed)})")
    print("New-device reward verification: PASS (temporary databases removed; synthetic tasks only)")


if __name__ == "__main__":
    main()
