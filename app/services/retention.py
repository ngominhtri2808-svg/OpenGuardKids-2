"""Bounded 90-day retention for server-side history and request metadata."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    AuditRecord,
    AuthSession,
    ChildViewSession,
    ChildDeletionDevice,
    ChildDeletionRequest,
    Command,
    DetachedDeletionTicket,
    DeviceHeartbeat,
    DeviceWebFilter,
    EventBatchKey,
    ChildOpinion,
    FalseBlockReport,
    Policy,
    RequestDecision,
    RequestNote,
    RewardTask,
    ParentTotp,
    UsageEvent,
)


RETENTION_DAYS = 90
RETENTION_INTERVAL_SECONDS = 24 * 60 * 60


def retention_cutoff(now: datetime | None = None) -> datetime:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    return current.astimezone(timezone.utc) - timedelta(days=RETENTION_DAYS)


def purge_expired_history(session: Session, *, now: datetime | None = None) -> dict[str, int]:
    """Delete only historical rows strictly older than 90 days.

    Current account/profile/device rows, pairing-consent evidence, and each child's
    newest policy are retained. Request decisions are deleted before their event/
    report sources to respect foreign keys.
    """
    cutoff = retention_cutoff(now)
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    old_events = select(UsageEvent.id).where(UsageEvent.ts < cutoff)
    old_false_block_reports = select(FalseBlockReport.id).where(FalseBlockReport.created_at < cutoff)

    counts: dict[str, int] = {}
    decision_result = session.execute(
        delete(RequestDecision).where(
            or_(
                RequestDecision.created_at < cutoff,
                RequestDecision.unlock_request_event_id.in_(old_events),
                RequestDecision.false_block_report_id.in_(old_false_block_reports),
            )
        )
    )
    counts["request_decisions"] = max(0, decision_result.rowcount or 0)
    reward_result = session.execute(
        delete(RewardTask).where(RewardTask.decided_at.is_not(None), RewardTask.decided_at < cutoff)
    )
    counts["reward_tasks"] = max(0, reward_result.rowcount or 0)
    pending_totp_result = session.execute(
        delete(ParentTotp).where(
            ParentTotp.enabled_at.is_(None),
            ParentTotp.pending_expires_at.is_not(None),
            ParentTotp.pending_expires_at < current,
        )
    )
    counts["expired_totp_setups"] = max(0, pending_totp_result.rowcount or 0)

    deletion_plan = (
        ("usage_events", UsageEvent, UsageEvent.ts),
        ("false_block_reports", FalseBlockReport, FalseBlockReport.created_at),
        ("request_notes", RequestNote, RequestNote.created_at),
        ("child_opinions", ChildOpinion, ChildOpinion.created_at),
        ("audit_records", AuditRecord, AuditRecord.created_at),
        ("event_batch_keys", EventBatchKey, EventBatchKey.accepted_at),
        ("commands", Command, Command.created_at),
        ("device_heartbeats", DeviceHeartbeat, DeviceHeartbeat.received_at),
        ("device_web_filters", DeviceWebFilter, DeviceWebFilter.received_at),
        ("auth_sessions", AuthSession, AuthSession.created_at),
        ("child_view_sessions", ChildViewSession, ChildViewSession.created_at),
        ("detached_deletion_receipts", DetachedDeletionTicket, DetachedDeletionTicket.acknowledged_at),
    )
    for name, model, timestamp_column in deletion_plan:
        result = session.execute(delete(model).where(timestamp_column < cutoff))
        counts[name] = max(0, result.rowcount or 0)

    completed_deletions = select(ChildDeletionRequest.id).where(
        ChildDeletionRequest.completed_at.is_not(None),
        ChildDeletionRequest.completed_at < cutoff,
    )
    ticket_result = session.execute(
        delete(ChildDeletionDevice).where(ChildDeletionDevice.deletion_id.in_(completed_deletions))
    )
    counts["completed_deletion_device_tickets"] = max(0, ticket_result.rowcount or 0)
    deletion_result = session.execute(
        delete(ChildDeletionRequest).where(ChildDeletionRequest.id.in_(completed_deletions))
    )
    counts["completed_deletion_requests"] = max(0, deletion_result.rowcount or 0)

    # Keep the newest signed policy per child and any older version still referenced
    # by a retained event. Remove only stale, unreferenced historical versions.
    newer_policy = aliased(Policy)
    newest_version = (
        select(func.max(newer_policy.version))
        .where(newer_policy.child_id == Policy.child_id)
        .correlate(Policy)
        .scalar_subquery()
    )
    recent_event_reference = exists(
        select(UsageEvent.id).where(UsageEvent.policy_id == Policy.id)
    )
    old_policy_ids = select(Policy.id).where(
        Policy.issued_at < cutoff,
        Policy.version < newest_version,
        ~recent_event_reference,
    )
    policy_result = session.execute(delete(Policy).where(Policy.id.in_(old_policy_ids)))
    counts["historical_policies"] = max(0, policy_result.rowcount or 0)

    session.commit()
    return counts
