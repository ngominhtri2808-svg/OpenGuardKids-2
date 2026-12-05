"""Canonicalization and keyed lookup helpers for parent account identifiers."""

from __future__ import annotations

import re

from app.security.data_cipher import DataCipher


_EMAIL = re.compile(r"\A[^\s@]{1,64}@[^\s@.]{1,63}(?:\.[^\s@.]{1,63})+\Z")


def normalize_parent_email(email: str) -> str:
    """Normalize a simple email identifier; full deliverability is out of scope."""
    if not isinstance(email, str):
        raise ValueError("invalid_email")
    normalized = email.strip().casefold()
    if len(normalized) > 254 or not normalized.isascii() or not _EMAIL.fullmatch(normalized):
        raise ValueError("invalid_email")
    return normalized


def parent_email_lookup_hash(data_cipher: DataCipher, email: str) -> bytes:
    normalized = normalize_parent_email(email)
    return data_cipher.lookup_digest(normalized, purpose="parents.email_lookup")
