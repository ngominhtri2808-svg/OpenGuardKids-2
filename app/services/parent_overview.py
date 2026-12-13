"""Read-only figures for the parent dashboard's "Hôm nay" overview.

Everything here is derived from data the server already stores: the latest
policy, device heartbeats, pending child requests and parent device names.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.daily_quota import quota_limit_seconds
from app.models import Device, DeviceLabel, FalseBlockReport, Policy, RequestDecision, RewardTask, UsageEvent
from app.schemas.quota import DailyQuotaPolicy
from app.security.data_cipher import DataCipher, EncryptedValue
from app.services.usage_reports import REPORT_TZ
from app.services.policies import InvalidPolicyPayload, decode_policy_payload

DEVICE_NAME_MAX_LENGTH = 40
REVIEW_ITEMS_PER_KIND = 5


def pending_request_counts(db: Session, child_id: str) -> dict[str, int]:
    """Requests from the child that still wait for a parent decision."""
    extra_time = db.scalar(
        select(func.count())
        .select_from(UsageEvent)
        .outerjoin(RequestDecision, RequestDecision.unlock_request_event_id == UsageEvent.id)
        .where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type == "unlock_request",
            RequestDecision.id.is_(None),
        )
    ) or 0
    false_block = db.scalar(
        select(func.count()).select_from(FalseBlockReport).where(
            FalseBlockReport.child_id == child_id, FalseBlockReport.status == "pending",
        )
    ) or 0
    rewards = db.scalar(
        select(func.count()).select_from(RewardTask).where(
            RewardTask.child_id == child_id, RewardTask.status == "submitted",
        )
    ) or 0
    counts = {"extra_time": int(extra_time), "false_block": int(false_block), "reward": int(rewards)}
    counts["total"] = sum(counts.values())
    return counts


def _when(value: datetime | None) -> str:
    if value is None:
        return ""
    aware = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return aware.astimezone(REPORT_TZ).strftime("%H:%M %d/%m/%Y")


def pending_request_items(db: Session, cipher: DataCipher, child_id: str) -> list[dict[str, object]]:
    """Newest waiting requests of one (already owner-scoped) child, for review on the dashboard."""
    items: list[dict[str, object]] = []
    events = db.scalars(
        select(UsageEvent)
        .outerjoin(RequestDecision, RequestDecision.unlock_request_event_id == UsageEvent.id)
        .where(
            UsageEvent.child_id == child_id,
            UsageEvent.event_type == "unlock_request",
            RequestDecision.id.is_(None),
        )
        .order_by(UsageEvent.ts.desc(), UsageEvent.id.desc())
        .limit(REVIEW_ITEMS_PER_KIND)
    )
    for event in events:
        subject = cipher.decrypt_text(
            EncryptedValue(event.subject_ciphertext, event.subject_nonce, event.subject_key_id),
            purpose="usage_events.subject",
        )
        # The decision route accepts only the 15-minute request; others stay on the requests page.
        if subject == "extra_time" and event.duration_sec == 900:
            items.append({"kind": "extra_time", "id": event.id, "minutes": 15, "when": _when(event.ts)})
    tasks = db.scalars(
        select(RewardTask)
        .where(RewardTask.child_id == child_id, RewardTask.status == "submitted")
        .order_by(RewardTask.submitted_at.desc(), RewardTask.id)
        .limit(REVIEW_ITEMS_PER_KIND)
    )
    for task in tasks:
        title = cipher.decrypt_text(
            EncryptedValue(task.title_ciphertext, task.title_nonce, task.title_key_id),
            purpose="reward_tasks.title",
        )
        items.append({"kind": "reward", "id": task.id, "title": title, "minutes": task.reward_minutes,
                      "when": _when(task.submitted_at)})
    reports = db.scalars(
        select(FalseBlockReport)
        .where(FalseBlockReport.child_id == child_id, FalseBlockReport.status == "pending")
        .order_by(FalseBlockReport.created_at.desc(), FalseBlockReport.id)
        .limit(REVIEW_ITEMS_PER_KIND)
    )
    for report in reports:
        domain = cipher.decrypt_text(
            EncryptedValue(report.domain_ciphertext, report.domain_nonce, report.domain_key_id),
            purpose="false_block_reports.domain",
        )
        items.append({"kind": "false_block", "id": report.id, "domain": domain, "when": _when(report.created_at)})
    return items


def latest_policy_figures(db: Session, cipher: DataCipher, child_id: str, today: date) -> dict[str, int | None]:
    """Latest policy version and today's quota limit (``None`` when not set)."""
    policy = db.scalar(
        select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
    )
    if policy is None:
        return {"version": None, "limit_seconds": None}
    limit = None
    try:
        payload = decode_policy_payload(policy, data_cipher=cipher)
        if "daily_quota" in payload:
            limit = quota_limit_seconds(DailyQuotaPolicy.model_validate(payload["daily_quota"]), today)
    except (InvalidPolicyPayload, ValidationError, ValueError):
        limit = None
    return {"version": policy.version, "limit_seconds": limit}


def device_names(db: Session, cipher: DataCipher, devices: list[Device]) -> dict[str, str]:
    """Decrypted parent-chosen names for the given (already owner-scoped) devices."""
    if not devices:
        return {}
    names: dict[str, str] = {}
    for label in db.scalars(select(DeviceLabel).where(DeviceLabel.device_id.in_([d.id for d in devices]))):
        names[label.device_id] = cipher.decrypt_text(
            EncryptedValue(label.name_ciphertext, label.name_nonce, label.name_key_id),
            purpose="device_labels.name",
        )
    return names


def clean_device_name(value: object) -> str:
    """Normalise a parent-entered device name; reject empty, long or control text."""
    if not isinstance(value, str):
        raise ValueError("device_name_required")
    name = " ".join(value.split())
    if not name:
        raise ValueError("device_name_required")
    if len(name) > DEVICE_NAME_MAX_LENGTH:
        raise ValueError("device_name_too_long")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        raise ValueError("device_name_invalid")
    return name
