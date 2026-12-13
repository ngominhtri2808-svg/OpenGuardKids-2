"""Parent-authorized full deletion for one child and its enrolled agents."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    AuditRecord,
    Child,
    ChildDeletionDevice,
    ChildDeletionRequest,
    ChildExitCode,
    ChildViewSession,
    Command,
    DeviceLabel,
    Device,
    DeviceHeartbeat,
    EventBatchKey,
    FalseBlockReport,
    PairingCode,
    PairingConsent,
    Policy,
    RequestDecision,
    RewardTask,
    UsageEvent,
)
from app.repositories import get_child_for_parent
from app.services.audit_log import child_audit_scope


class ChildDeletionError(LookupError):
    pass


def device_id_digest(device_id: str) -> bytes:
    return hashlib.sha256(device_id.encode("ascii")).digest()


def pending_deletion_for_child(session: Session, child_id: str) -> ChildDeletionRequest | None:
    return session.scalar(
        select(ChildDeletionRequest).where(
            ChildDeletionRequest.child_id == child_id,
            ChildDeletionRequest.completed_at.is_(None),
        )
    )


def _erase_server_child_records(session: Session, child_id: str, device_ids: list[str]) -> None:
    # Answered requests are found through their events and reports, so this runs first.
    session.execute(
        delete(AuditRecord)
        .where(child_audit_scope(session.get(Child, child_id).parent_id, child_id))
        .execution_options(synchronize_session=False)
    )
    session.execute(delete(RewardTask).where(RewardTask.child_id == child_id))
    session.execute(delete(RequestDecision).where(RequestDecision.child_id == child_id))
    session.execute(delete(UsageEvent).where(UsageEvent.child_id == child_id))
    session.execute(delete(FalseBlockReport).where(FalseBlockReport.child_id == child_id))
    if device_ids:
        session.execute(delete(EventBatchKey).where(EventBatchKey.device_id.in_(device_ids)))
        session.execute(delete(Command).where(Command.child_id == child_id))
        session.execute(delete(DeviceHeartbeat).where(DeviceHeartbeat.device_id.in_(device_ids)))
        session.execute(delete(DeviceLabel).where(DeviceLabel.device_id.in_(device_ids)))
        session.execute(
            delete(AuditRecord).where(
                AuditRecord.parent_id == session.get(Child, child_id).parent_id,
                (AuditRecord.object_id.in_(device_ids)) | (AuditRecord.actor_id.in_(device_ids)),
            )
        )
    session.execute(delete(AuditRecord).where(AuditRecord.object_id == child_id))
    session.execute(delete(ChildExitCode).where(ChildExitCode.child_id == child_id))
    session.execute(delete(Policy).where(Policy.child_id == child_id))
    session.execute(delete(ChildViewSession).where(ChildViewSession.child_id == child_id))
    session.execute(delete(PairingConsent).where(PairingConsent.child_id == child_id))
    session.execute(delete(PairingCode).where(PairingCode.child_id == child_id))


def _finish_deletion(session: Session, deletion: ChildDeletionRequest, *, now: datetime) -> None:
    child_id = deletion.child_id
    if child_id is not None:
        session.execute(delete(Device).where(Device.child_id == child_id))
        session.execute(delete(Child).where(Child.id == child_id))
    deletion.child_id = None
    deletion.completed_at = now
    session.flush()


@dataclass(frozen=True)
class ChildDeletionProgress:
    deletion_id: str
    pending_devices: int
    completed: bool


def request_child_data_deletion(
    session: Session,
    *,
    parent_id: str,
    child_id: str,
    now: datetime | None = None,
) -> ChildDeletionProgress:
    """Erase server data now; keep only a scoped tombstone for offline agents."""
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    current = current.astimezone(timezone.utc)

    existing = pending_deletion_for_child(session, child_id)
    if existing is not None:
        pending = session.scalar(
            select(func.count()).select_from(ChildDeletionDevice).where(
                ChildDeletionDevice.deletion_id == existing.id,
                ChildDeletionDevice.acknowledged_at.is_(None),
            )
        ) or 0
        return ChildDeletionProgress(existing.id, int(pending), False)

    child = get_child_for_parent(session, parent_id, child_id)
    if child is None:
        raise ChildDeletionError("child_not_found")

    devices = list(session.scalars(select(Device).where(Device.child_id == child_id)))
    deletion = ChildDeletionRequest(parent_id=parent_id, child_id=child_id, created_at=current)
    session.add(deletion)
    session.flush()
    for device in devices:
        session.add(
            ChildDeletionDevice(
                deletion_id=deletion.id,
                device_id_hash=device_id_digest(device.id),
            )
        )

    _erase_server_child_records(session, child_id, [device.id for device in devices])

    # Scrub identifying profile/device details while retaining only the linkage
    # needed to block stale credentials and deliver a wipe request after reconnect.
    child.display_name_ciphertext = b""
    child.display_name_nonce = b"\x00" * 12
    child.display_name_key_id = "deleted"
    for device in devices:
        device.fingerprint_minimal = {}
        device.device_secret_hash = secrets.token_bytes(32)
        device.refresh_token_hash = None
        device.revoked_at = current
        device.enrolled_at = current
        device.last_seen_at = None

    if not devices:
        _finish_deletion(session, deletion, now=current)
    session.flush()
    pending = len(devices)
    return ChildDeletionProgress(deletion.id, pending, not devices)


def pending_deletion_for_device(
    session: Session,
    *,
    device_id: str,
) -> tuple[ChildDeletionRequest, ChildDeletionDevice] | None:
    digest = device_id_digest(device_id)
    row = session.execute(
        select(ChildDeletionRequest, ChildDeletionDevice)
        .join(ChildDeletionDevice, ChildDeletionDevice.deletion_id == ChildDeletionRequest.id)
        .where(
            ChildDeletionDevice.device_id_hash == digest,
            ChildDeletionDevice.acknowledged_at.is_(None),
            ChildDeletionRequest.completed_at.is_(None),
            ChildDeletionRequest.child_id.is_not(None),
        )
    ).first()
    return (row[0], row[1]) if row else None


def acknowledge_child_data_deletion(
    session: Session,
    *,
    deletion_id: str,
    device_id: str,
    now: datetime | None = None,
) -> bool:
    """Record that this device erased its local child data; finish when all ack."""
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    current = current.astimezone(timezone.utc)
    match = session.execute(
        select(ChildDeletionRequest, ChildDeletionDevice)
        .join(ChildDeletionDevice, ChildDeletionDevice.deletion_id == ChildDeletionRequest.id)
        .where(
            ChildDeletionRequest.id == deletion_id,
            ChildDeletionDevice.device_id_hash == device_id_digest(device_id),
        )
    ).first()
    if match is None:
        raise ChildDeletionError("deletion_ticket_not_found")
    deletion, ticket = match
    if ticket.acknowledged_at is not None:
        return deletion.completed_at is not None

    ticket.acknowledged_at = current
    # The application session factory disables autoflush; persist this ACK before
    # counting outstanding tickets or the last device would appear pending.
    session.flush()
    child_id = deletion.child_id
    if child_id is not None:
        device = session.get(Device, device_id)
        if device is not None:
            device.revoked_at = current
            device.refresh_token_hash = None
        pending_count = session.scalar(
            select(func.count()).select_from(ChildDeletionDevice).where(
                ChildDeletionDevice.deletion_id == deletion.id,
                ChildDeletionDevice.acknowledged_at.is_(None),
            )
        ) or 0
        if pending_count == 0:
            _finish_deletion(session, deletion, now=current)
            return True
    session.flush()
    return False
