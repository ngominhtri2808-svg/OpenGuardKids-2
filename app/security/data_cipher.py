"""AES-256-GCM field encryption using an externally supplied key."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


KEY_ENV = "OPENGUARD_DATA_KEY_B64"
KEY_ID_ENV = "OPENGUARD_DATA_KEY_ID"
NONCE_BYTES = 12
KEY_BYTES = 32


class CiphertextIntegrityError(ValueError):
    """Ciphertext, nonce, key ID, or associated data failed verification."""


@dataclass(frozen=True)
class EncryptedValue:
    ciphertext: bytes
    nonce: bytes
    key_id: str


class DataCipher:
    """Encrypt/decrypt sensitive UTF-8 fields with AES-256-GCM and field AAD."""

    def __init__(self, key: bytes, key_id: str) -> None:
        if len(key) != KEY_BYTES:
            raise ValueError("AES-256-GCM key must be exactly 32 bytes")
        if not key_id or len(key_id) > 64:
            raise ValueError("key_id must contain 1 to 64 characters")
        self._lookup_key = hashlib.sha256(b"openguard:v1:parents.email_lookup\x00" + key).digest()
        self._aead = AESGCM(key)
        self.key_id = key_id

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> "DataCipher":
        values = os.environ if environ is None else environ
        encoded_key = values.get(KEY_ENV, "")
        key_id = values.get(KEY_ID_ENV, "")
        if not encoded_key or not key_id:
            raise RuntimeError(f"Set {KEY_ENV} and {KEY_ID_ENV} outside source control")
        try:
            key = base64.b64decode(encoded_key, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError(f"{KEY_ENV} must be valid base64") from exc
        return cls(key, key_id)

    @staticmethod
    def _aad(purpose: str) -> bytes:
        if not purpose or len(purpose) > 128:
            raise ValueError("purpose must contain 1 to 128 characters")
        return f"openguard:v1:{purpose}".encode("utf-8")

    def encrypt(self, plaintext: bytes, *, purpose: str) -> EncryptedValue:
        nonce = os.urandom(NONCE_BYTES)
        ciphertext = self._aead.encrypt(nonce, plaintext, self._aad(purpose))
        return EncryptedValue(ciphertext, nonce, self.key_id)

    def decrypt(self, value: EncryptedValue, *, purpose: str) -> bytes:
        if value.key_id != self.key_id:
            raise CiphertextIntegrityError("unknown_key_id")
        if len(value.nonce) != NONCE_BYTES:
            raise CiphertextIntegrityError("invalid_nonce")
        try:
            return self._aead.decrypt(value.nonce, value.ciphertext, self._aad(purpose))
        except InvalidTag as exc:
            raise CiphertextIntegrityError("ciphertext_integrity_failed") from exc

    def encrypt_text(self, plaintext: str, *, purpose: str) -> EncryptedValue:
        return self.encrypt(plaintext.encode("utf-8"), purpose=purpose)

    def decrypt_text(self, value: EncryptedValue, *, purpose: str) -> str:
        try:
            return self.decrypt(value, purpose=purpose).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise CiphertextIntegrityError("invalid_plaintext_encoding") from exc

    def encode_usage_subject(self, subject: str) -> tuple[bytes, bytes, str]:
        """Callback compatible with the event ingestion SubjectEncoder type."""
        value = self.encrypt_text(subject, purpose="usage_events.subject")
        return value.ciphertext, value.nonce, value.key_id

    def lookup_digest(self, normalized_value: str, *, purpose: str) -> bytes:
        """Return a deterministic keyed digest for equality lookup of encrypted fields."""
        if not purpose or len(purpose) > 128:
            raise ValueError("purpose must contain 1 to 128 characters")
        message = f"openguard:v1:{purpose}:".encode("utf-8") + normalized_value.encode("utf-8")
        return hmac.new(self._lookup_key, message, hashlib.sha256).digest()
