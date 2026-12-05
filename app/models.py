"""SQLAlchemy schema for the server-side OpenGuard Kids store.

Sensitive values are represented by ciphertext/nonce columns. Encryption and
repository mapping are implemented in the later key-management task.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class Parent(Base):
    __tablename__ = "parents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email_lookup_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    email_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    email_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    email_key_id: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(255))
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    children: Mapped[list[Child]] = relationship(back_populates="parent")


class Child(Base):
    __tablename__ = "children"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    display_name_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    display_name_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    display_name_key_id: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    parent: Mapped[Parent] = relationship(back_populates="children")
    devices: Mapped[list[Device]] = relationship(back_populates="child")
    policies: Mapped[list[Policy]] = relationship(back_populates="child")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    # Only low-risk software metadata; never store serials or advertising IDs.
    fingerprint_minimal: Mapped[dict[str, str]] = mapped_column(JSON)
    device_secret_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    refresh_token_hash: Mapped[bytes | None] = mapped_column(LargeBinary(32), nullable=True)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    child: Mapped[Child] = relationship(back_populates="devices")


class DeviceHeartbeat(Base):
    """Latest minimal agent-reported state; one row per enrolled device."""

    __tablename__ = "device_heartbeats"
    __table_args__ = (
        CheckConstraint("agent_status IN ('running','degraded')", name="ck_heartbeat_status"),
        CheckConstraint("quota_used_seconds >= 0", name="ck_heartbeat_quota_nonnegative"),
        CheckConstraint("reported_policy_version >= 0", name="ck_heartbeat_version_nonnegative"),
    )

    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), primary_key=True)
    agent_status: Mapped[str] = mapped_column(String(16))
    quota_used_seconds: Mapped[int] = mapped_column(Integer)
    reported_policy_version: Mapped[int] = mapped_column(Integer)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Policy(Base):
    __tablename__ = "policies"
    __table_args__ = (UniqueConstraint("child_id", "version", name="uq_policy_child_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    payload_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    payload_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    payload_key_id: Mapped[str] = mapped_column(String(64))
    signature_algorithm: Mapped[str] = mapped_column(String(32))
    signature_key_id: Mapped[str] = mapped_column(String(64))
    signature: Mapped[bytes] = mapped_column(LargeBinary)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    child: Mapped[Child] = relationship(back_populates="policies")


class UsageEvent(Base):
    """Server row for the exact seven-field event payload plus an internal key."""

    __tablename__ = "usage_events"
    __table_args__ = (
        CheckConstraint(
            "type IN ('app_start','app_stop','domain_query','blocked_app',"
            "'blocked_domain','quota_warning','locked','unlock_request','override_granted')",
            name="ck_usage_event_type",
        ),
        CheckConstraint("duration_sec IS NULL OR duration_sec >= 0", name="ck_event_duration_nonnegative"),
        Index("ix_event_child_ts", "child_id", "ts"),
        Index("ix_event_device_ts", "device_id", "ts"),
    )

    # This surrogate key is internal storage metadata, not an eighth event field.
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"))
    event_type: Mapped[str] = mapped_column("type", String(32))
    subject_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    subject_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    subject_key_id: Mapped[str] = mapped_column(String(64))
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    policy_id: Mapped[str | None] = mapped_column(ForeignKey("policies.id"), nullable=True)


class EventBatchKey(Base):
    """Idempotency data stored outside the seven-field event record."""

    __tablename__ = "event_batch_keys"
    __table_args__ = (UniqueConstraint("device_id", "key_hash", name="uq_batch_device_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    key_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    batch_digest: Mapped[bytes] = mapped_column(LargeBinary(32))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuditRecord(Base):
    __tablename__ = "audit_records"
    __table_args__ = (
        Index("ix_audit_actor_time", "actor_id", "created_at"),
        Index("ix_audit_parent_time", "parent_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_type: Mapped[str] = mapped_column(String(24))
    actor_id: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(64))
    object_type: Mapped[str] = mapped_column(String(32))
    object_id: Mapped[str] = mapped_column(String(36))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("parents.id"), nullable=True)
    ip_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    ip_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    before_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    before_nonce: Mapped[bytes | None] = mapped_column(LargeBinary(12), nullable=True)
    after_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    after_nonce: Mapped[bytes | None] = mapped_column(LargeBinary(12), nullable=True)
    value_key_id: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Command(Base):
    __tablename__ = "commands"
    __table_args__ = (
        CheckConstraint("command_type IN ('lock','unlock','add_time_15m')", name="ck_command_type"),
        CheckConstraint("status IN ('pending','received','applied','failed','expired')", name="ck_command_status"),
        Index("ix_command_device_status", "device_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    command_type: Mapped[str] = mapped_column(String(24))
    payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PairingCode(Base):
    __tablename__ = "pairing_codes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    created_by_parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    code_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PairingConsent(Base):
    """Versioned parental confirmation evidence tied to one issued pairing code."""

    __tablename__ = "pairing_consents"
    __table_args__ = (UniqueConstraint("pairing_code_id", name="uq_pairing_consent_code"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    pairing_code_id: Mapped[str] = mapped_column(ForeignKey("pairing_codes.id"), index=True)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    statement_version: Mapped[str] = mapped_column(String(32))
    statement_sha256: Mapped[bytes] = mapped_column(LargeBinary(32))
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    session_token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    csrf_token_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
