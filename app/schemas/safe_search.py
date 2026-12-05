"""Strict DNS SafeSearch configuration for approved providers."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


PROVIDER_HOSTS: dict[str, set[str]] = {
    "google": {"www.google.com", "www.google.com.vn"},
    "bing": {"www.bing.com"},
    "youtube": {
        "www.youtube.com",
        "m.youtube.com",
        "youtubei.googleapis.com",
        "youtube.googleapis.com",
        "www.youtube-nocookie.com",
    },
}

PROVIDER_TARGETS: dict[str, set[str]] = {
    "google": {"forcesafesearch.google.com"},
    "bing": {"strict.bing.com"},
    "youtube": {"restrict.youtube.com", "restrictmoderate.youtube.com"},
}


def _valid_hostname(value: str) -> str:
    if not value or value != value.lower() or value.endswith(".") or len(value) > 253 or not value.isascii():
        raise ValueError("SafeSearch hostnames must be lowercase canonical DNS names")
    labels = value.split(".")
    if any(
        not label
        or len(label) > 63
        or not label[0].isalnum()
        or not label[-1].isalnum()
        or any(not (char.isalnum() or char == "-") for char in label)
        for label in labels
    ):
        raise ValueError("invalid SafeSearch hostname")
    return value


class SafeSearchRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["google", "bing", "youtube"]
    query_hostname: str
    cname_target: str

    @field_validator("query_hostname", "cname_target")
    @classmethod
    def validate_hostnames(cls, value: str) -> str:
        return _valid_hostname(value)

    @model_validator(mode="after")
    def validate_provider_mapping(self) -> SafeSearchRule:
        if self.query_hostname not in PROVIDER_HOSTS[self.provider]:
            raise ValueError("query hostname is not an approved endpoint for this provider")
        if self.cname_target not in PROVIDER_TARGETS[self.provider]:
            raise ValueError("CNAME target does not enforce the approved provider restriction")
        return self


class SafeSearchPolicy(BaseModel):
    """Explicit CNAME rewrites; construction does not change system DNS."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    mode: Literal["strict"] = "strict"
    rules: list[SafeSearchRule] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_rules(self) -> SafeSearchPolicy:
        if len({rule.query_hostname for rule in self.rules}) != len(self.rules):
            raise ValueError("SafeSearch query hostnames must be unique")
        if self.enabled and not self.rules:
            raise ValueError("enabled SafeSearch policy requires at least one rule")
        return self
