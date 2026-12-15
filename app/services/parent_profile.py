"""Encrypted display preferences for the parent portal and child recipient label."""

from unicodedata import category

from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy.orm import Session

from app.models import ParentProfile
from app.security.data_cipher import CiphertextIntegrityError, DataCipher, EncryptedValue


class ParentProfileNames(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = ""
    child_label: str = ""

    @field_validator("display_name", "child_label")
    @classmethod
    def clean_name(cls, value, info):
        if any(category(char).startswith("C") for char in value):
            raise ValueError("invalid_name")
        name = " ".join(value.split())
        if len(name) > (30 if info.field_name == "child_label" else 60):
            raise ValueError("name_too_long")
        return name


def read_profile(db: Session, parent_id: str, cipher: DataCipher) -> ParentProfileNames:
    profile = db.get(ParentProfile, parent_id)
    if profile is None:
        return ParentProfileNames()
    value = EncryptedValue(profile.ciphertext, profile.nonce, profile.key_id)
    return ParentProfileNames.model_validate_json(cipher.decrypt_text(value, purpose="parent_profiles.names"))


def child_recipient(db: Session, parent_id: str) -> str:
    if db.get(ParentProfile, parent_id) is None:
        return "Bố mẹ"
    try:
        return read_profile(db, parent_id, DataCipher.from_environment()).child_label or "Bố mẹ"
    except (RuntimeError, ValueError, CiphertextIntegrityError):
        return "Bố mẹ"
