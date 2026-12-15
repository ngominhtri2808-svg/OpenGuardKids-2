"""Parent-assigned tasks with one durable approval per task."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.models import Device, RewardTask
from app.repositories import get_child_for_parent
from app.security.data_cipher import DataCipher, EncryptedValue
from app.services.retention import RETENTION_DAYS


class RewardTaskError(ValueError):
    pass


def create_reward_task(
    db: Session, *, parent_id: str, child_id: str, title: str,
    reward_minutes: int, cipher: DataCipher,
) -> RewardTask:
    clean_title = title.strip()
    if not 1 <= len(clean_title) <= 120:
        raise RewardTaskError("invalid_title")
    if isinstance(reward_minutes, bool) or not isinstance(reward_minutes, int) or not 1 <= reward_minutes <= 120:
        raise RewardTaskError("invalid_reward_minutes")
    if get_child_for_parent(db, parent_id, child_id) is None:
        raise RewardTaskError("child_not_found")
    encrypted = cipher.encrypt_text(clean_title, purpose="reward_tasks.title")
    task = RewardTask(
        parent_id=parent_id, child_id=child_id,
        title_ciphertext=encrypted.ciphertext, title_nonce=encrypted.nonce,
        title_key_id=encrypted.key_id, reward_minutes=reward_minutes,
        status="assigned",
    )
    db.add(task)
    db.flush()
    return task


def task_view(task: RewardTask, cipher: DataCipher) -> dict[str, object]:
    title = cipher.decrypt_text(
        EncryptedValue(task.title_ciphertext, task.title_nonce, task.title_key_id),
        purpose="reward_tasks.title",
    )
    return {
        "id": task.id, "child_id": task.child_id, "title": title,
        "reward_minutes": task.reward_minutes, "status": task.status,
    }


def device_reward_tasks(db: Session, device: Device) -> list[RewardTask]:
    """Tasks this computer may show or credit, newest first.

    A computer credits every approved task it has no local record of. It therefore must not see
    approvals from before it was paired, nor any old enough (90 days) for its own record to be purged.
    """
    oldest = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    return list(db.scalars(
        select(RewardTask)
        .join(Device, Device.child_id == RewardTask.child_id)
        .where(
            Device.id == device.id,
            or_(
                RewardTask.status != "approved",
                and_(RewardTask.decided_at >= Device.enrolled_at, RewardTask.decided_at >= oldest),
            ),
        )
        .order_by(RewardTask.created_at.desc())
    ))


def submit_reward_task(db: Session, *, task_id: str, child_id: str) -> RewardTask:
    task = db.scalar(select(RewardTask).where(RewardTask.id == task_id, RewardTask.child_id == child_id))
    if task is None:
        raise RewardTaskError("task_not_found")
    if task.status == "submitted":
        return task
    if task.status != "assigned":
        raise RewardTaskError("task_not_assignable")
    current = datetime.now(timezone.utc)
    changed = db.execute(
        update(RewardTask)
        .where(RewardTask.id == task_id, RewardTask.child_id == child_id, RewardTask.status == "assigned")
        .values(status="submitted", submitted_at=current)
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        raise RewardTaskError("task_state_changed")
    db.expire(task)
    return task


def decide_reward_task(
    db: Session, *, task_id: str, parent_id: str, child_id: str, decision: str,
) -> RewardTask:
    if decision not in {"approved", "rejected"}:
        raise RewardTaskError("invalid_decision")
    if get_child_for_parent(db, parent_id, child_id) is None:
        raise RewardTaskError("child_not_found")
    task = db.scalar(select(RewardTask).where(RewardTask.id == task_id, RewardTask.child_id == child_id))
    if task is None:
        raise RewardTaskError("task_not_found")
    if task.status == decision:
        return task
    if task.status != "submitted":
        raise RewardTaskError("task_not_submitted")
    changed = db.execute(
        update(RewardTask)
        .where(RewardTask.id == task_id, RewardTask.child_id == child_id, RewardTask.status == "submitted")
        .values(status=decision, decided_at=datetime.now(timezone.utc))
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        raise RewardTaskError("task_state_changed")
    db.expire(task)
    return task
