"""Durable, device-scoped command delivery and acknowledgement rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Command, Device
from app.schemas.commands import CommandAckStatus, CommandMessage


COMMAND_POLL_INTERVAL_SECONDS = 0.5
MAX_COMMANDS_PER_DELIVERY = 50


class CommandDeviceUnavailable(LookupError):
    pass


class CommandNotFound(LookupError):
    pass


class CommandAckConflict(ValueError):
    pass


@dataclass(frozen=True)
class CommandAckResult:
    status: str
    expired: bool = False


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def pending_commands_for_device(
    session: Session,
    *,
    device_id: str,
    now: datetime | None = None,
    exclude_ids: set[str] | None = None,
) -> list[CommandMessage]:
    """Return queued/unconfirmed, unexpired commands bound to this device.

    Only fixed command types with an empty JSON payload are sent; shell/code or
    arbitrary action data is never part of the command protocol.
    """
    current = _utc(now or datetime.now(timezone.utc))
    device = session.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise CommandDeviceUnavailable("device_unavailable")

    statement = (
        select(Command)
        .where(
            Command.device_id == device.id,
            Command.child_id == device.child_id,
            Command.status.in_(("pending", "received")),
            Command.expires_at > current,
        )
        .order_by(Command.created_at, Command.id)
        .limit(MAX_COMMANDS_PER_DELIVERY)
    )
    excluded = exclude_ids or set()
    messages: list[CommandMessage] = []
    for command in session.scalars(statement):
        if command.id in excluded:
            continue
        if not isinstance(command.payload, dict) or command.payload:
            # Reject unsafe legacy rows and stop retrying them forever.
            command.status = "failed"
            command.acknowledged_at = current
            continue
        messages.append(
            CommandMessage(
                command_id=command.id,
                command_type=command.command_type,
                issued_at=_utc(command.created_at),
                expires_at=_utc(command.expires_at),
                payload={},
            )
        )
    session.flush()
    return messages


def acknowledge_command(
    session: Session,
    *,
    device_id: str,
    command_id: str,
    status: CommandAckStatus,
    now: datetime | None = None,
) -> CommandAckResult:
    """Apply an idempotent received -> applied/failed command state transition."""
    current = _utc(now or datetime.now(timezone.utc))
    device = session.get(Device, device_id)
    if device is None or device.revoked_at is not None:
        raise CommandDeviceUnavailable("device_unavailable")

    command = session.scalar(
        select(Command).where(
            Command.id == command_id,
            Command.device_id == device.id,
            Command.child_id == device.child_id,
        )
    )
    if command is None:
        raise CommandNotFound("command_not_found")
    if command.status == "expired":
        return CommandAckResult(status="expired", expired=True)
    if command.status in {"pending", "received"} and _utc(command.expires_at) <= current:
        command.status = "expired"
        command.acknowledged_at = current
        session.flush()
        return CommandAckResult(status="expired", expired=True)

    if command.status in {"applied", "failed"}:
        if command.status == status:
            return CommandAckResult(status=command.status)
        raise CommandAckConflict("command_already_completed")

    if command.status == "pending":
        if status != "received":
            raise CommandAckConflict("command_must_be_received_first")
        command.status = "received"
        command.acknowledged_at = current
        session.flush()
        return CommandAckResult(status="received")

    if command.status == "received":
        if status == "received":
            return CommandAckResult(status="received")
        command.status = status
        command.acknowledged_at = current
        session.flush()
        return CommandAckResult(status=command.status)

    raise CommandAckConflict("invalid_command_state")
