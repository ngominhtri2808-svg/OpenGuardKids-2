"""Privacy-minimal usage event schema (F3-01)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


EventType = Literal[
    "app_start",
    "app_stop",
    "domain_query",
    "blocked_app",
    "blocked_domain",
    "quota_warning",
    "locked",
    "unlock_request",
    "override_granted",
]

# A small v1 public-suffix set supports common multi-label suffixes without
# adding an external PSL dependency. Reconcile it with the approved test/data
# domains in TASK-051 before broad deployment.
_MULTI_LABEL_PUBLIC_SUFFIXES = {
    "ac.jp",
    "ac.nz",
    "ac.uk",
    "com.au",
    "com.br",
    "com.cn",
    "com.hk",
    "com.jp",
    "com.sg",
    "com.vn",
    "edu.au",
    "edu.vn",
    "gov.au",
    "gov.uk",
    "gov.vn",
    "net.au",
    "net.uk",
    "net.vn",
    "org.au",
    "org.uk",
    "org.vn",
    "co.jp",
    "co.nz",
    "co.uk",
}
_DOMAIN_LABEL = re.compile(r"\A[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_APP_NAME = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9 _+().'-]{0,119}\Z")
_ID = re.compile(r"\A[A-Za-z0-9_-]{1,64}\Z")


def is_second_level_domain(subject: str) -> bool:
    if len(subject) > 253 or not subject.isascii() or subject != subject.lower():
        return False
    labels = subject.split(".")
    if len(labels) < 2 or any(not _DOMAIN_LABEL.fullmatch(label) for label in labels):
        return False
    if len(labels) == 2:
        return len(labels[-1]) >= 2
    suffix = ".".join(labels[-2:])
    return suffix in _MULTI_LABEL_PUBLIC_SUFFIXES and len(labels) == 3


def registrable_domain(hostname: str) -> str | None:
    labels = hostname.split(".")
    return next((
        ".".join(labels[index:]) for index in range(len(labels) - 1)
        if is_second_level_domain(".".join(labels[index:]))
    ), None)


def is_application_name(subject: str) -> bool:
    return bool(_APP_NAME.fullmatch(subject.strip())) and subject == subject.strip()


class UsageEventPayload(BaseModel):
    """Exactly seven event fields; any additional field is rejected."""

    model_config = ConfigDict(extra="forbid")

    ts: datetime
    device_id: str = Field(min_length=1, max_length=64)
    child_id: str = Field(min_length=1, max_length=64)
    type: EventType
    subject: str = Field(min_length=1, max_length=253)
    duration_sec: Annotated[int, Field(strict=True, ge=0)] | None
    policy_id: str | None = Field(max_length=64)

    @field_validator("ts")
    @classmethod
    def require_aware_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("ts must include a timezone")
        return value.astimezone(timezone.utc)

    @field_validator("device_id", "child_id")
    @classmethod
    def validate_ids(cls, value: str) -> str:
        if not _ID.fullmatch(value):
            raise ValueError("ID must contain only letters, digits, underscore, or hyphen")
        return value

    @field_validator("policy_id")
    @classmethod
    def validate_policy_id(cls, value: str | None) -> str | None:
        if value is not None and not _ID.fullmatch(value):
            raise ValueError("policy_id has an invalid format")
        return value

    @model_validator(mode="after")
    def validate_subject_semantics(self) -> UsageEventPayload:
        if self.type in {"domain_query", "blocked_domain"}:
            if not is_second_level_domain(self.subject):
                raise ValueError(
                    "domain events require a lowercase canonical registrable domain "
                    "without scheme, path, query, or subdomain"
                )
        elif self.type in {"app_start", "app_stop", "blocked_app"}:
            if not is_application_name(self.subject):
                raise ValueError("application events require an application name, not a path or URL")
        elif not (
            is_application_name(self.subject)
            or is_second_level_domain(self.subject)
        ):
            raise ValueError("subject must be an application name or canonical second-level domain")
        return self
