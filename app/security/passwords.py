"""Parent password hashing and verification using Argon2id."""

from __future__ import annotations

from passlib.context import CryptContext


MIN_PASSWORD_CHARACTERS = 10

_PASSWORD_CONTEXT = CryptContext(
    schemes=["argon2"],
    deprecated="auto",
    argon2__type="ID",
    argon2__rounds=3,
    argon2__memory_cost=65536,
    argon2__parallelism=4,
)


def hash_parent_password(password: str) -> str:
    """Return an Argon2id encoded hash; never return/store the input password."""
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    if len(password) < MIN_PASSWORD_CHARACTERS:
        raise ValueError(f"password must contain at least {MIN_PASSWORD_CHARACTERS} characters")
    return _PASSWORD_CONTEXT.hash(password)


def verify_parent_password(password: str, password_hash: str) -> bool:
    """Constant-time library verification; invalid or malformed hashes fail closed."""
    if not isinstance(password, str) or not isinstance(password_hash, str):
        return False
    try:
        return _PASSWORD_CONTEXT.verify(password, password_hash)
    except (TypeError, ValueError):
        return False
