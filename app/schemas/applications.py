"""Strict application identity and allow/block policy schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ApplicationRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    app_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
    process_name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,120}\.exe$", max_length=128)
    # Without a hash the rule matches the file name only, so renaming the file escapes it.
    sha256: str | None = Field(default=None, pattern=r"^[A-Fa-f0-9]{64}$")
    action: Literal["allow", "block"]
    group_id: Literal["study", "games"] | None = None

    @field_validator("process_name")
    @classmethod
    def normalize_process_name(cls, value: str) -> str:
        return value.casefold()

    @field_validator("sha256")
    @classmethod
    def normalize_sha256(cls, value: str | None) -> str | None:
        return value.lower() if value is not None else None


class ApplicationPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[ApplicationRule] = Field(default_factory=list, max_length=500)
    study_limit_minutes: int | None = Field(default=None, strict=True, ge=0, le=24 * 60)
    games_limit_minutes: int = Field(default=45, strict=True, ge=0, le=24 * 60)

    @model_validator(mode="after")
    def require_unique_applications_and_hashes(self) -> ApplicationPolicy:
        app_ids = [rule.app_id for rule in self.rules]
        hashes = [rule.sha256 for rule in self.rules if rule.sha256 is not None]
        names = [rule.process_name for rule in self.rules if rule.sha256 is None]
        if len(set(app_ids)) != len(app_ids):
            raise ValueError("application app_id values must be unique")
        if len(set(hashes)) != len(hashes):
            raise ValueError("application hashes must be unique")
        if len(set(names)) != len(names):
            raise ValueError("application names without a hash must be unique")
        return self


class CatalogApplicationHash(BaseModel):
    """A parent-approved executable version for an existing catalogue entry."""

    model_config = ConfigDict(extra="forbid", str_to_lower=True)

    process_name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,120}\.exe$", max_length=128)
    sha256: str = Field(pattern=r"^[A-Fa-f0-9]{64}$")


class ApplicationPolicyWriteRequest(ApplicationPolicy):
    catalog_hashes: list[CatalogApplicationHash] | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def require_unique_catalog_hashes(self) -> ApplicationPolicyWriteRequest:
        hashes = [item.sha256 for item in self.catalog_hashes or []]
        if len(set(hashes)) != len(hashes):
            raise ValueError("catalogue application hashes must be unique")
        return self
