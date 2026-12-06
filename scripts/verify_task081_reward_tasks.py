"""Verify reward-task approval and one-time local quota credit with fake data."""

from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.daily_quota import record_daily_usage  # noqa: E402
from app.database import create_store  # noqa: E402
from app.local_store import LocalStateStore  # noqa: E402
from app.models import Child, Parent, RewardTask  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.reward_tasks import (  # noqa: E402
    RewardTaskError, create_reward_task, decide_reward_task, submit_reward_task, task_view,
)
from app.services.child_data_deletion import request_child_data_deletion  # noqa: E402


def check(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def main() -> None:
    day = date(2026, 12, 6)
    cipher = DataCipher(b"r" * 32, "task081-test")
    with tempfile.TemporaryDirectory(prefix="ogk-task081-") as temp:
        root = Path(temp)
        engine, sessions = create_store(root / "server.sqlite3")
        try:
            with sessions() as db:
                parent = Parent(
                    email_lookup_hash=b"a" * 32, email_ciphertext=b"x", email_nonce=b"n" * 12,
                    email_key_id="test", password_hash="test",
                )
                other = Parent(
                    email_lookup_hash=b"b" * 32, email_ciphertext=b"x", email_nonce=b"n" * 12,
                    email_key_id="test", password_hash="test",
                )
                db.add_all([parent, other])
                db.flush()
                child = Child(
                    parent_id=parent.id, display_name_ciphertext=b"x", display_name_nonce=b"n" * 12,
                    display_name_key_id="test",
                )
                db.add(child)
                db.flush()
                task = create_reward_task(
                    db, parent_id=parent.id, child_id=child.id,
                    title="  Đọc sách thử  ", reward_minutes=15, cipher=cipher,
                )
                db.commit()
                check(task_view(task, cipher)["title"] == "Đọc sách thử", "task title was not encrypted/recovered")
                print("Parent creates a scoped, encrypted task with a fixed 15-minute reward: PASS")

                try:
                    decide_reward_task(db, task_id=task.id, parent_id=parent.id, child_id=child.id, decision="approved")
                except RewardTaskError:
                    pass
                else:
                    raise AssertionError("unsubmitted task was approved")
                try:
                    decide_reward_task(db, task_id=task.id, parent_id=other.id, child_id=child.id, decision="approved")
                except RewardTaskError:
                    pass
                else:
                    raise AssertionError("foreign parent approved the task")
                print("Unsubmitted task and foreign parent approval are rejected: PASS")

                check(submit_reward_task(db, task_id=task.id, child_id=child.id).status == "submitted", "submission failed")
                check(submit_reward_task(db, task_id=task.id, child_id=child.id).status == "submitted", "retry failed")
                check(decide_reward_task(db, task_id=task.id, parent_id=parent.id, child_id=child.id, decision="approved").status == "approved", "approval failed")
                check(decide_reward_task(db, task_id=task.id, parent_id=parent.id, child_id=child.id, decision="approved").status == "approved", "approval retry failed")
                try:
                    decide_reward_task(db, task_id=task.id, parent_id=parent.id, child_id=child.id, decision="rejected")
                except RewardTaskError:
                    pass
                else:
                    raise AssertionError("approved task was reversed")
                db.commit()
                task_id, child_id = task.id, child.id
            print("Child submission, one parent approval, and idempotent retries: PASS")

            store = LocalStateStore(root / "agent.sqlite3")
            policy = {"weekday_minutes": 3, "weekend_minutes": 3}
            before_reward = record_daily_usage(store, policy, child_id=child_id, local_day=day, additional_seconds=240)
            check(before_reward["locked"], "quota should reach its pre-reward lock boundary")
            check(store.apply_reward_grant(task_id=task_id, child_id=child_id, local_day=day.isoformat(), reward_minutes=15), "first grant failed")
            check(not store.apply_reward_grant(task_id=task_id, child_id=child_id, local_day=day.isoformat(), reward_minutes=15), "duplicate grant was applied")
            check(LocalStateStore(root / "agent.sqlite3").reward_seconds(child_id=child_id, local_day=day.isoformat()) == 900, "reward was not durable")
            result = record_daily_usage(store, policy, child_id=child_id, local_day=day, additional_seconds=0)
            check(result["limit_seconds"] == 1080 and not result["locked"] and result["reward_seconds"] == 900, "reward did not extend quota exactly once")
            check(store.reward_seconds(child_id="another-child", local_day=day.isoformat()) == 0, "reward leaked to another child")
            check(store.reward_seconds(child_id=child_id, local_day=date(2026, 12, 7).isoformat()) == 0, "reward leaked to next day")
            print("Local credit adds exactly 900 seconds; reload, child and day isolation: PASS")
            try:
                store.apply_reward_grant(task_id=task_id, child_id=child_id, local_day=day.isoformat(), reward_minutes=30)
            except ValueError:
                pass
            else:
                raise AssertionError("changed reward was accepted for the same task")
            check(store.erase_child_data(child_id)["reward_grants"] == 0, "unlinked lab cache was unexpectedly wiped")
            # The wipe ticket erases only the child whose verified remote policy is cached.
            store.save_remote_policy(1, policy_id="lab-policy", child_id=child_id, payload={"daily_quota": policy})
            check(store.erase_child_data(child_id)["reward_grants"] == 1, "child reward was not wiped")
            check(store.reward_seconds(child_id=child_id, local_day=day.isoformat()) == 0, "reward survived child wipe")
            print("Conflicting replay rejected and child deletion removes local reward: PASS")
            with sessions() as db:
                request_child_data_deletion(db, parent_id=parent.id, child_id=child_id)
                db.commit()
                check(db.get(RewardTask, task_id) is None, "reward task survived server child deletion")
            print("Server child deletion removes reward task: PASS")
        finally:
            engine.dispose()
    print("TASK-081 reward-task verification: PASS (temporary databases removed; no real child data)")


if __name__ == "__main__":
    main()
