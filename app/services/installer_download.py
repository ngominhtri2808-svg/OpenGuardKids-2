"""Public files a child's computer needs: the installer, the certificate, the policy key."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import ssl
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from app.config import policy_signing_key_from_environment
from app.security.tls import certificate_sha256_pin

INSTALLER_NAME = "OpenGuardKids-Agent-Lab-Setup.exe"
INSTALLER_FILE = Path(__file__).resolve().parents[2] / "dist" / INSTALLER_NAME
CERTIFICATE_FILE_ENV = "OPENGUARD_TLS_CERT_FILE"  # set by scripts/run_https.py
_CERTIFICATE = re.compile(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", re.DOTALL)


class InstallerUnavailable(RuntimeError):
    """The server lacks one of the files; the message is a short code."""


def server_certificate() -> tuple[str, str]:
    """Return (certificate PEM, SHA-256 pin). Anything else in the file, such as a key, is dropped."""
    try:
        text = Path(os.environ[CERTIFICATE_FILE_ENV]).read_text(encoding="ascii")
        certificates = _CERTIFICATE.findall(text)
        pin = certificate_sha256_pin(ssl.PEM_cert_to_DER_cert(certificates[0]))
    except (KeyError, OSError, ValueError, IndexError) as exc:
        raise InstallerUnavailable("certificate_unavailable") from exc
    return "\n".join(certificates) + "\n", pin


def _installer_bytes() -> bytes:
    try:
        return INSTALLER_FILE.read_bytes()
    except OSError as exc:
        raise InstallerUnavailable("installer_unavailable") from exc


def _policy_trust() -> str:
    try:
        key, key_id = policy_signing_key_from_environment()
    except (RuntimeError, ValueError) as exc:
        raise InstallerUnavailable("policy_key_unavailable") from exc
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode("ascii")
    return json.dumps({"key_id": key_id, "public_key_b64": public}, indent=2) + "\n"


def installer_details() -> dict[str, str]:
    """What the parent compares while installing. Raises when the download would fail too."""
    _policy_trust()
    pin = server_certificate()[1]
    return {
        # Same grouping as Format-Pin in scripts/setup_questions.ps1.
        "pin": " ".join(pin[start:start + 8] for start in range(0, 64, 8)),
        "sha256": hashlib.sha256(_installer_bytes()).hexdigest(),
    }


def build_installer_zip() -> bytes:
    """One download: the installer finds the two files placed beside it by itself."""
    certificate, trust, installer = server_certificate()[0], _policy_trust(), _installer_bytes()
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as package:
        package.writestr(INSTALLER_NAME, installer, ZIP_STORED)
        package.writestr("server-cert.pem", certificate)
        package.writestr("policy-trust.json", trust)
    return output.getvalue()
