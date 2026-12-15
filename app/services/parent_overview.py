"""Read-only figures for the parent dashboard's "Hôm nay" overview.

Everything here is derived from data the server already stores: the latest
policy, device heartbeats, pending child requests and parent device names.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from itertools import groupby, pairwise

from pydantic import ValidationError
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.daily_quota import quota_limit_seconds
from app.protection_pause import PAUSE_KEY, pause_seconds_remaining
from app.models import (
    Device,
    DeviceHeartbeat,
    DeviceLabel,
    FalseBlockReport,
    Policy,
    RequestDecision,
    RewardTask,
    UsageEvent,
)
from app.schemas.applications import ApplicationPolicy
from app.schemas.quota import DailyQuotaPolicy
from app.schemas.schedule import WeeklySchedule
from app.security.data_cipher import DataCipher, EncryptedValue
from app.services.child_voice import request_notes
from app.services.heartbeats import HEARTBEAT_INTERVAL_SECONDS
from app.services.policies import InvalidPolicyPayload, decode_policy_payload
from app.services.usage_reports import REPORT_TZ, WEEKDAY_NAMES, format_duration

DEVICE_NAME_MAX_LENGTH = 40
REVIEW_ITEMS_PER_KIND = 5


def dashboard_activity(db: Session, child_ids: list[str], today: date) -> dict[str, object]:
    """Summarize seven local days of already owner-scoped app sessions and blocks."""
    days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    boundaries = [
        datetime.combine(day, time.min, tzinfo=REPORT_TZ).astimezone(UTC)
        for day in [*days, today + timedelta(days=1)]
    ]
    buckets = [
        func.sum(case(
            (and_(UsageEvent.ts >= start, UsageEvent.ts < end), UsageEvent.duration_sec),
            else_=0,
        ))
        for start, end in pairwise(boundaries)
    ]
    rows = {}
    if child_ids:
        rows = {
            kind: (count, seconds)
            for kind, count, *seconds in db.execute(
                select(UsageEvent.event_type, func.count(), *buckets)
                .where(
                    UsageEvent.child_id.in_(child_ids),
                    UsageEvent.event_type.in_(("app_stop", "blocked_app", "blocked_domain")),
                    UsageEvent.ts >= boundaries[0],
                    UsageEvent.ts < boundaries[-1],
                )
                .group_by(UsageEvent.event_type)
            )
        }
    _, usage = rows.get("app_stop", (0, [0] * len(days)))
    maximum = max((seconds or 0 for seconds in usage), default=0)
    return {
        "has_usage": maximum > 0,
        "daily": [
            {
                "label": WEEKDAY_NAMES[day.weekday()],
                "date": day.strftime("%d/%m"),
                "duration": format_duration(seconds or 0),
                "percent": round(100 * (seconds or 0) / maximum) if maximum else 0,
            }
            for day, seconds in zip(days, usage, strict=True)
        ],
        "blocked_apps": rows.get("blocked_app", (0, []))[0],
        "blocked_domains": rows.get("blocked_domain", (0, []))[0],
    }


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
    aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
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
    for kind in {item["kind"] for item in items}:
        same = [item for item in items if item["kind"] == kind]
        notes = request_notes(db, cipher, child_id, kind, [item["id"] for item in same])
        for item in same:
            item["child_note"] = notes[str(item["id"])]["child_note"]
    return items


def latest_policy_figures(db: Session, cipher: DataCipher, child_id: str, today: date) -> dict[str, int | None]:
    """Latest policy version and today's quota limit (``None`` when not set)."""
    policy = db.scalar(
        select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1)
    )
    if policy is None:
        return {"version": None, "limit_seconds": None, "pause_ends_at": None}
    limit = None
    pause_ends_at = None
    try:
        payload = decode_policy_payload(policy, data_cipher=cipher)
        pause = payload.get(PAUSE_KEY)
        if pause_seconds_remaining(pause, datetime.now(UTC)):
            pause_ends_at = pause["ends_at"]
        if "daily_quota" in payload:
            limit = quota_limit_seconds(DailyQuotaPolicy.model_validate(payload["daily_quota"]), today)
    except (InvalidPolicyPayload, ValidationError, ValueError):
        limit = None
    return {"version": policy.version, "limit_seconds": limit, "pause_ends_at": pause_ends_at}


def granted_seconds_today(db: Session, cipher: DataCipher, child_id: str, today: date) -> dict[str, dict[str, int]]:
    """Extra time each device says it added today, split into requests and task rewards.

    The agent records ``override_granted`` when it really adds the time, so this matches
    the countdown on the child's computer even for a late or offline delivery.
    """
    start, end = (
        datetime.combine(day, time.min, tzinfo=REPORT_TZ).astimezone(UTC) for day in (today, today + timedelta(days=1))
    )
    granted: dict[str, dict[str, int]] = {}
    for event in db.scalars(select(UsageEvent).where(
        UsageEvent.child_id == child_id, UsageEvent.event_type == "override_granted",
        UsageEvent.ts >= start, UsageEvent.ts < end,
    )):
        subject = cipher.decrypt_text(
            EncryptedValue(event.subject_ciphertext, event.subject_nonce, event.subject_key_id),
            purpose="usage_events.subject",
        )
        kinds = granted.setdefault(event.device_id, {"extra_time": 0, "reward": 0})
        kinds["extra_time" if subject == "extra_time" else "reward"] += event.duration_sec or 0
    return granted


def child_policy_summary(db: Session, cipher: DataCipher, child_id: str) -> dict[str, object]:
    """Read the saved rules for the scoped, read-only child web view."""
    policy = db.scalar(select(Policy).where(Policy.child_id == child_id).order_by(Policy.version.desc()).limit(1))
    if policy is None:
        return {}
    now = datetime.now(UTC)
    today = now.astimezone(REPORT_TZ).date()
    try:
        payload = decode_policy_payload(policy, data_cipher=cipher)
        schedule = WeeklySchedule.model_validate(payload["weekly_schedule"]) if "weekly_schedule" in payload else None
        apps = ApplicationPolicy.model_validate(payload.get("application_policy", {}))
        quota = DailyQuotaPolicy.model_validate(payload["daily_quota"]) if "daily_quota" in payload else None
    except (InvalidPolicyPayload, ValueError):
        return {}
    ranges = None
    if schedule is not None:
        ranges = []
        for allowed, cells in groupby(enumerate(schedule.days[today.weekday()]), key=lambda cell: cell[1]):
            indices = [index for index, _ in cells]
            if allowed:
                start, end = indices[0] * 30, (indices[-1] + 1) * 30
                ranges.append(f"{start // 60:02d}:{start % 60:02d} – {end // 60:02d}:{end % 60:02d}")
    names = sorted({rule.process_name for rule in apps.rules if rule.action == "allow"})
    limit = quota_limit_seconds(quota, today) if quota else None
    day_start = datetime.combine(today, time.min, tzinfo=REPORT_TZ).astimezone(UTC)
    earliest_beat = max(day_start, now - timedelta(seconds=2 * HEARTBEAT_INTERVAL_SECONDS))
    busiest = db.execute(
        select(DeviceHeartbeat.device_id, DeviceHeartbeat.quota_used_seconds)
        .join(Device, Device.id == DeviceHeartbeat.device_id)
        .where(
            Device.child_id == child_id,
            Device.revoked_at.is_(None),
            DeviceHeartbeat.agent_status == "running",
            DeviceHeartbeat.reported_policy_version == policy.version,
            DeviceHeartbeat.received_at >= earliest_beat,
        )
        .order_by(DeviceHeartbeat.quota_used_seconds.desc(), DeviceHeartbeat.device_id)
        .limit(1)
    ).first() if limit is not None else None
    used = busiest.quota_used_seconds if busiest else None
    if busiest:
        limit += sum(granted_seconds_today(db, cipher, child_id, today).get(busiest.device_id, {}).values())
    remaining = max(0, limit - used) if limit is not None and used is not None else None
    return {
        "quota": format_duration(limit) if limit is not None else None,
        "remaining": format_duration(remaining) if remaining is not None else None,
        "remaining_percent": round(100 * remaining / limit) if limit and remaining is not None else 0,
        "time_ranges": ranges,
        "allowed_apps": names,
    }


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
