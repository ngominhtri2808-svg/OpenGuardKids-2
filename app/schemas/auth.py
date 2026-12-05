"""Request and response contracts for parent browser authentication."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ParentLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    csrf_token: str = Field(min_length=32, max_length=128)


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
