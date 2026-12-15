"""Persist the latest agent status and answer each heartbeat with server work."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Command, Device, DeviceHeartbeat, DeviceWebFilter, Policy
from app.schemas.heartbeat import HeartbeatRequest, HeartbeatResponse, PendingCommand


HEARTBEAT_INTERVAL_SECONDS = 60
MAX_PENDING_COMMANDS_PER_HEARTBEAT = 50


class HeartbeatDeviceUnavailable(LookupError):
    """The token's device is absent or revoked."""


def _utc(value: datetime) -> datetime:
    # SQLite drops timezone metadata for DateTime(timezone=True); all app writes
    # are UTC, so treat those values as UTC when returning pending work.
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def receive_heartbeat(
    session: Session,
    *,
    device_id: str,
    payload: HeartbeatRequest,
    now: datetime | None = None,
) -> HeartbeatResponse:
    """Record current status and return latest policy version plus live commands.

    The caller authenticates the device access token and owns commit/rollback.
    Only the latest heartbeat is retained, avoiding an unbounded status history.
    Pending commands are returned without changing their state; acknowledgments
    are handled by the later command task.
    """
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    current = current.astimezone(timezone.utc)

    device = session.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise HeartbeatDeviceUnavailable("device_unavailable")

    heartbeat_state = session.get(DeviceHeartbeat, device.id)
    if heartbeat_state is None:
        heartbeat_state = DeviceHeartbeat(
            device_id=device.id,
            agent_status=payload.agent_status,
            quota_used_seconds=payload.quota_used_seconds,
            reported_policy_version=payload.policy_version,
            received_at=current,
        )
        session.add(heartbeat_state)
    else:
        heartbeat_state.agent_status = payload.agent_status
        heartbeat_state.quota_used_seconds = payload.quota_used_seconds
        heartbeat_state.reported_policy_version = payload.policy_version
        heartbeat_state.received_at = current
    device.last_seen_at = current

    web_filter = session.get(DeviceWebFilter, device.id)
    if payload.web_filter is None:
        if web_filter is not None:
            session.delete(web_filter)
    elif web_filter is None:
        session.add(DeviceWebFilter(device_id=device.id, state=payload.web_filter, received_at=current))
    else:
        web_filter.state = payload.web_filter
        web_filter.received_at = current

    current_policy_version = session.scalar(
        select(func.max(Policy.version)).where(Policy.child_id == device.child_id)
    ) or 0

    pending = session.scalars(
        select(Command)
        .where(
            Command.device_id == device.id,
            Command.child_id == device.child_id,
            Command.status.in_(("pending", "received")),
            Command.expires_at > current,
        )
        .order_by(Command.created_at, Command.id)
        .limit(MAX_PENDING_COMMANDS_PER_HEARTBEAT)
    ).all()

    session.flush()
    return HeartbeatResponse(
        device_id=device.id,
        child_id=device.child_id,
        accepted_at=current,
        reported_policy_version=payload.policy_version,
        current_policy_version=current_policy_version,
        policy_update_available=current_policy_version > payload.policy_version,
        pending_commands=[
            PendingCommand(
                command_id=command.id,
                type=command.command_type,
                issued_at=_utc(command.created_at),
                expires_at=_utc(command.expires_at),
                payload=command.payload,
            )
            for command in pending
        ],
    )
