"""Ownership-scoped queries for parent, child, and device records."""

from __future__ import annotations

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import (
    AuditRecord,
    Child,
    ChildDeletionRequest,
    Command,
    Device,
    EventBatchKey,
    PairingCode,
    Policy,
    UsageEvent,
)


def get_child_for_parent(session: Session, parent_id: str, child_id: str) -> Child | None:
    """Return a child only when it belongs to the authenticated parent.

    Returning None for both unknown and foreign child IDs avoids exposing
    whether another parent's child exists.
    """
    statement = select(Child).where(
        Child.id == child_id,
        Child.parent_id == parent_id,
        ~exists(
            select(ChildDeletionRequest.id).where(
                ChildDeletionRequest.child_id == Child.id,
                ChildDeletionRequest.completed_at.is_(None),
            )
        ),
    )
    return session.scalar(statement)


def get_device_for_parent(session: Session, parent_id: str, device_id: str) -> Device | None:
    statement = (
        select(Device)
        .join(Child, Device.child_id == Child.id)
        .where(
            Device.id == device_id,
            Child.parent_id == parent_id,
            ~exists(
                select(ChildDeletionRequest.id).where(
                    ChildDeletionRequest.child_id == Child.id,
                    ChildDeletionRequest.completed_at.is_(None),
                )
            ),
        )
    )
    return session.scalar(statement)


def list_children_for_parent(session: Session, parent_id: str) -> list[Child]:
    statement = (
        select(Child)
        .where(
            Child.parent_id == parent_id,
            ~exists(
                select(ChildDeletionRequest.id).where(
                    ChildDeletionRequest.child_id == Child.id,
                    ChildDeletionRequest.completed_at.is_(None),
                )
            ),
        )
        .order_by(Child.created_at)
    )
    return list(session.scalars(statement))


def list_devices_for_parent(
    session: Session,
    parent_id: str,
    *,
    child_id: str | None = None,
) -> list[Device]:
    """List devices through the owning child, never by device ID alone."""
    statement = (
        select(Device)
        .join(Child, Device.child_id == Child.id)
        .where(
            Child.parent_id == parent_id,
            ~exists(
                select(ChildDeletionRequest.id).where(
                    ChildDeletionRequest.child_id == Child.id,
                    ChildDeletionRequest.completed_at.is_(None),
                )
            ),
        )
        .order_by(Device.enrolled_at, Device.id)
    )
    if child_id is not None:
        statement = statement.where(Child.id == child_id)
    return list(session.scalars(statement))


def get_policy_for_parent(session: Session, parent_id: str, policy_id: str) -> Policy | None:
    statement = (
        select(Policy)
        .join(Child, Policy.child_id == Child.id)
        .where(Policy.id == policy_id, Child.parent_id == parent_id)
    )
    return session.scalar(statement)


def list_policies_for_parent(
    session: Session,
    parent_id: str,
    *,
    child_id: str | None = None,
) -> list[Policy]:
    statement = (
        select(Policy)
        .join(Child, Policy.child_id == Child.id)
        .where(Child.parent_id == parent_id)
        .order_by(Policy.child_id, Policy.version, Policy.id)
    )
    if child_id is not None:
        statement = statement.where(Child.id == child_id)
    return list(session.scalars(statement))


def get_usage_event_for_parent(
    session: Session,
    parent_id: str,
    event_id: int,
) -> UsageEvent | None:
    statement = (
        select(UsageEvent)
        .join(Child, UsageEvent.child_id == Child.id)
        .join(Device, (Device.id == UsageEvent.device_id) & (Device.child_id == UsageEvent.child_id))
        .where(UsageEvent.id == event_id, Child.parent_id == parent_id)
    )
    return session.scalar(statement)


def list_usage_events_for_parent(
    session: Session,
    parent_id: str,
    *,
    child_id: str | None = None,
    device_id: str | None = None,
) -> list[UsageEvent]:
    statement = (
        select(UsageEvent)
        .join(Child, UsageEvent.child_id == Child.id)
        .join(Device, (Device.id == UsageEvent.device_id) & (Device.child_id == UsageEvent.child_id))
        .where(Child.parent_id == parent_id)
        .order_by(UsageEvent.ts, UsageEvent.id)
    )
    if child_id is not None:
        statement = statement.where(UsageEvent.child_id == child_id)
    if device_id is not None:
        statement = statement.where(UsageEvent.device_id == device_id)
    return list(session.scalars(statement))


def get_command_for_parent(session: Session, parent_id: str, command_id: str) -> Command | None:
    statement = (
        select(Command)
        .join(Child, Command.child_id == Child.id)
        .join(Device, (Device.id == Command.device_id) & (Device.child_id == Command.child_id))
        .where(Command.id == command_id, Child.parent_id == parent_id)
    )
    return session.scalar(statement)


def list_commands_for_parent(
    session: Session,
    parent_id: str,
    *,
    child_id: str | None = None,
    device_id: str | None = None,
) -> list[Command]:
    statement = (
        select(Command)
        .join(Child, Command.child_id == Child.id)
        .join(Device, (Device.id == Command.device_id) & (Device.child_id == Command.child_id))
        .where(Child.parent_id == parent_id)
        .order_by(Command.created_at, Command.id)
    )
    if child_id is not None:
        statement = statement.where(Command.child_id == child_id)
    if device_id is not None:
        statement = statement.where(Command.device_id == device_id)
    return list(session.scalars(statement))


def list_audit_for_parent(session: Session, parent_id: str) -> list[AuditRecord]:
    """Return only audit rows explicitly scoped to this parent; null scope fails closed."""
    statement = (
        select(AuditRecord)
        .where(AuditRecord.parent_id == parent_id)
        .order_by(AuditRecord.created_at, AuditRecord.id)
    )
    return list(session.scalars(statement))


def get_pairing_code_for_parent(
    session: Session,
    parent_id: str,
    pairing_code_id: str,
) -> PairingCode | None:
    statement = select(PairingCode).where(
        PairingCode.id == pairing_code_id,
        PairingCode.created_by_parent_id == parent_id,
    ).join(Child, PairingCode.child_id == Child.id).where(Child.parent_id == parent_id)
    return session.scalar(statement)


def list_pairing_codes_for_parent(session: Session, parent_id: str) -> list[PairingCode]:
    statement = (
        select(PairingCode)
        .join(Child, PairingCode.child_id == Child.id)
        .where(PairingCode.created_by_parent_id == parent_id)
        .where(Child.parent_id == parent_id)
        .order_by(PairingCode.created_at, PairingCode.id)
    )
    return list(session.scalars(statement))


def list_event_batch_keys_for_parent(session: Session, parent_id: str) -> list[EventBatchKey]:
    statement = (
        select(EventBatchKey)
        .join(Device, EventBatchKey.device_id == Device.id)
        .join(Child, Device.child_id == Child.id)
        .where(Child.parent_id == parent_id)
        .order_by(EventBatchKey.accepted_at, EventBatchKey.id)
    )
    return list(session.scalars(statement))
