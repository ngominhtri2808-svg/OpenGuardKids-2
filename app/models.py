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


class ParentEmailState(Base):
    __tablename__ = "parent_email_states"

    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id", ondelete="CASCADE"), primary_key=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ParentEmailToken(Base):
    __tablename__ = "parent_email_tokens"

    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id", ondelete="CASCADE"), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(16), primary_key=True)
    digest: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SignupInvite(Base):
    """Hash of an unused one-time sign-up invitation; the row is deleted when it is used."""

    __tablename__ = "signup_invites"

    digest: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ParentProfile(Base):
    __tablename__ = "parent_profiles"

    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id", ondelete="CASCADE"), primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    key_id: Mapped[str] = mapped_column(String(64))


class ParentTotp(Base):
    """Encrypted TOTP enrollment and replay/attempt state for one parent."""

    __tablename__ = "parent_totp"
    __table_args__ = (
        CheckConstraint("failed_attempts >= 0", name="ck_parent_totp_failures"),
    )

    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), primary_key=True)
    secret_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    secret_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    secret_key_id: Mapped[str] = mapped_column(String(64))
    pending_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ParentRecoveryCode(Base):
    __tablename__ = "parent_recovery_codes"

    parent_id: Mapped[str] = mapped_column(ForeignKey("parent_totp.parent_id", ondelete="CASCADE"), primary_key=True)
    digest: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)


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


class DeviceLabel(Base):
    """Parent-chosen, encrypted display name for a paired device ("Laptop của Minh Anh").

    A separate table so existing lab databases gain it through ``create_all``
    without altering ``devices``.
    """

    __tablename__ = "device_labels"

    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), primary_key=True)
    name_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    name_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    name_key_id: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ChildExitCode(Base):
    """Salted hash of the parent's code for leaving the tray; no row means no code."""

    __tablename__ = "child_exit_codes"

    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(128))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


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


class DeviceWebFilter(Base):
    """Latest web-filter state of a device; no row means the agent reported none.

    A separate table so existing databases gain it through ``create_all``.
    """

    __tablename__ = "device_web_filters"

    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), primary_key=True)
    state: Mapped[str] = mapped_column(String(16))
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


class FalseBlockReport(Base):
    """A child/device request to review a blocked registrable domain."""

    __tablename__ = "false_block_reports"
    __table_args__ = (
        CheckConstraint("status IN ('pending','approved','rejected')", name="ck_false_block_report_status"),
        Index("ix_false_block_child_created", "child_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    domain_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    domain_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    domain_key_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RequestDecision(Base):
    """Parent decision and child-delivery acknowledgement for a request."""

    __tablename__ = "request_decisions"
    __table_args__ = (
        CheckConstraint("request_type IN ('extra_time','false_block')", name="ck_request_decision_type"),
        CheckConstraint("decision IN ('approved','rejected')", name="ck_request_decision_value"),
        CheckConstraint(
            "(request_type='extra_time' AND unlock_request_event_id IS NOT NULL AND false_block_report_id IS NULL) OR "
            "(request_type='false_block' AND unlock_request_event_id IS NULL AND false_block_report_id IS NOT NULL)",
            name="ck_request_decision_source",
        ),
        UniqueConstraint("unlock_request_event_id", name="uq_decision_unlock_event"),
        UniqueConstraint("false_block_report_id", name="uq_decision_false_block"),
        Index("ix_request_decision_device_ack", "device_id", "child_acknowledged_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    request_type: Mapped[str] = mapped_column(String(24))
    unlock_request_event_id: Mapped[int | None] = mapped_column(
        ForeignKey("usage_events.id"), nullable=True
    )
    false_block_report_id: Mapped[str | None] = mapped_column(
        ForeignKey("false_block_reports.id"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    child_acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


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


class ChildViewSession(Base):
    """Short-lived, server-scoped read-only handoff session for one child view."""

    __tablename__ = "child_view_sessions"
    __table_args__ = (Index("ix_child_view_parent_child", "parent_id", "child_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    session_token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ChildDeletionRequest(Base):
    """Minimal deletion tombstone retained only until devices wipe/ack locally."""

    __tablename__ = "child_deletion_requests"
    __table_args__ = (Index("ix_child_deletion_parent_created", "parent_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    # Not an FK: the child row is physically removed when every device acknowledges.
    child_id: Mapped[str | None] = mapped_column(String(36), nullable=True, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ChildDeletionDevice(Base):
    """Per-device wipe receipt; stores only a hash of the device identifier."""

    __tablename__ = "child_deletion_devices"
    __table_args__ = (UniqueConstraint("deletion_id", "device_id_hash", name="uq_deletion_device"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    deletion_id: Mapped[str] = mapped_column(ForeignKey("child_deletion_requests.id", ondelete="CASCADE"), index=True)
    device_id_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DetachedDeletionTicket(Base):
    """Wipe ticket scoped to a device after its owning account has been erased."""

    __tablename__ = "detached_deletion_tickets"
    __table_args__ = (Index("ix_detached_deletion_device", "device_id_hash"),)

    deletion_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    device_id_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    child_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RewardTask(Base):
    """Parent-assigned task; one approval grants at most one reward."""

    __tablename__ = "reward_tasks"
    __table_args__ = (
        CheckConstraint("reward_minutes BETWEEN 1 AND 120", name="ck_reward_minutes"),
        CheckConstraint("status IN ('assigned','submitted','approved','rejected')", name="ck_reward_status"),
        Index("ix_reward_child_status", "child_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    parent_id: Mapped[str] = mapped_column(ForeignKey("parents.id"), index=True)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    title_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    title_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    title_key_id: Mapped[str] = mapped_column(String(64))
    reward_minutes: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="assigned")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RequestNote(Base):
    """Optional words one side wrote for a request; at most one note per author."""

    __tablename__ = "request_notes"
    __table_args__ = (
        CheckConstraint("kind IN ('extra_time','false_block','reward')", name="ck_request_note_kind"),
        CheckConstraint("author IN ('child','parent')", name="ck_request_note_author"),
        UniqueConstraint("kind", "ref_id", "author", name="uq_request_note"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    # usage_events.id, false_block_reports.id or reward_tasks.id, depending on ``kind``.
    ref_id: Mapped[str] = mapped_column(String(36))
    author: Mapped[str] = mapped_column(String(8))
    text_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    text_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    text_key_id: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class ChildOpinion(Base):
    """Something the child chose to tell the parent, not tied to a request."""

    __tablename__ = "child_opinions"
    __table_args__ = (
        CheckConstraint("topic IN ('time','content','rule','other')", name="ck_child_opinion_topic"),
        CheckConstraint("status IN ('new','seen','replied')", name="ck_child_opinion_status"),
        Index("ix_child_opinion_child_created", "child_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    child_id: Mapped[str] = mapped_column(ForeignKey("children.id"))
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    topic: Mapped[str] = mapped_column(String(16))
    text_ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    text_nonce: Mapped[bytes] = mapped_column(LargeBinary(12))
    text_key_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="new")
    reply_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    reply_nonce: Mapped[bytes | None] = mapped_column(LargeBinary(12), nullable=True)
    reply_key_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    child_acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
