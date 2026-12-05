"""Request/response schemas for parent device-pairing code creation."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.services.pairing_codes import CONSENT_STATEMENT_VERSION


class PairingConsentResponse(BaseModel):
    version: str = CONSENT_STATEMENT_VERSION
    statement: str


class PairingCodeIssueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    child_id: str = Field(min_length=1, max_length=36)
    consent_confirmed: StrictBool
    consent_statement_version: str = Field(min_length=1, max_length=32)


class PairingCodeIssueResponse(BaseModel):
    pairing_code_id: str
    code: str
    created_at: datetime
    expires_at: datetime
    consent_statement_version: str
