"""Request and response contracts for parent browser authentication."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ParentLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    csrf_token: str = Field(min_length=32, max_length=128)
    totp_code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^[0-9]{6}$")


class ParentRegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=256)
    password_confirmation: str = Field(min_length=10, max_length=256)
    csrf_token: str = Field(min_length=32, max_length=128)


class ParentRegistrationResponse(BaseModel):
    accepted: bool = True
    message: str


class ParentLoginResponse(BaseModel):
    authenticated: bool = True
    parent_id: str
    csrf_token: str


class ParentSessionResponse(BaseModel):
    authenticated: bool = True
    parent_id: str
    csrf_token: str


class LoginCsrfResponse(BaseModel):
    csrf_token: str
