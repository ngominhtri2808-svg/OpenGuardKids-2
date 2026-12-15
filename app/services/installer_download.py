"""Public files a child's computer needs: the installer, the certificate, the policy key."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import ssl
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import Encoding

from app.config import policy_signing_key_from_environment
from app.deployment import is_lab
from app.security.tls import certificate_sha256_pin

INSTALLER_NAME = "OpenGuardKids-Agent-Lab-Setup.exe"
INSTALLER_FILE = Path(__file__).resolve().parents[2] / "dist" / INSTALLER_NAME
# The internet server offers the x64 installer, which brings its own runtime; never the Hyper-V one.
STANDALONE_INSTALLER_NAME = "OpenGuardKids-Setup.exe"
STANDALONE_FILE_ENV = "OGK_INSTALLER_FILE"  # set by scripts/run_production.py
STANDALONE_MARK = "OpenGuard Kids x64 Lab Setup".encode("utf-16-le")  # AssemblyTitle in scripts/AgentSetup.cs
_LINUX_ROOTS = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")
CERTIFICATE_FILE_ENV = "OPENGUARD_TLS_CERT_FILE"  # set by scripts/run_https.py
_CERTIFICATE = re.compile(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", re.DOTALL)


class InstallerUnavailable(RuntimeError):
    """The server lacks one of the files; the message is a short code."""


def installer_name() -> str:
    return INSTALLER_NAME if is_lab() else STANDALONE_INSTALLER_NAME


def _trusted_roots() -> list[x509.Certificate]:
    for bundle in _LINUX_ROOTS:
        if Path(bundle).is_file():
            found = _CERTIFICATE.findall(Path(bundle).read_text(encoding="utf-8", errors="replace"))
            return [x509.load_pem_x509_certificate(text.encode("ascii")) for text in found]
    roots = ssl.create_default_context().get_ca_certs(binary_form=True)
    return [x509.load_der_x509_certificate(root) for root in roots]


@lru_cache(maxsize=4)
def public_root(last_pem: str) -> str:
    """PEM of the public root that signed the last certificate of the chain, or an empty string.

    Windows fetches roots only when needed, so a new computer may lack it. Without the root the
    agent would lose the server once a renewal comes from another intermediate.
    """
    last = x509.load_pem_x509_certificate(last_pem.encode("ascii"))
    if last.issuer == last.subject:
        return ""
    for root in _trusted_roots():
        try:
            last.verify_directly_issued_by(root)
        except (ValueError, TypeError, InvalidSignature):
            continue
        return root.public_bytes(Encoding.PEM).decode("ascii").strip()
    return ""


def server_certificate() -> tuple[str, str]:
    """Return (certificate PEM, SHA-256 pin). Anything else in the file, such as a key, is dropped."""
    try:
        text = Path(os.environ[CERTIFICATE_FILE_ENV]).read_text(encoding="ascii")
        certificates = _CERTIFICATE.findall(text)
        pin = certificate_sha256_pin(ssl.PEM_cert_to_DER_cert(certificates[0]))
        if not is_lab() and (root := public_root(certificates[-1])):
            certificates.append(root)
    except (KeyError, OSError, ValueError, IndexError) as exc:
        raise InstallerUnavailable("certificate_unavailable") from exc
    return "\n".join(certificates) + "\n", pin


@lru_cache(maxsize=1)
def _read_installer(path: str, _modified: int, _size: int, standalone: bool) -> tuple[bytes, str]:
    """Contents and SHA-256, read again only when the file changes (the x64 one is about 35 MB)."""
    content = Path(path).read_bytes()
    if standalone and STANDALONE_MARK not in content:
        raise InstallerUnavailable("wrong_installer")
    return content, hashlib.sha256(content).hexdigest()


def _installer() -> tuple[bytes, str]:
    standalone = not is_lab()
    try:
        path = Path(os.environ[STANDALONE_FILE_ENV]) if standalone else INSTALLER_FILE
        state = path.stat()
        return _read_installer(str(path), state.st_mtime_ns, state.st_size, standalone)
    except (KeyError, OSError) as exc:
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
        "sha256": _installer()[1],
    }


def build_installer_zip() -> bytes:
    """One download: the installer finds the two files placed beside it by itself."""
    return _build_zip(installer_name(), _installer()[0], server_certificate()[0], _policy_trust())


@lru_cache(maxsize=1)
def _build_zip(name: str, installer: bytes, certificate: str, trust: str) -> bytes:
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as package:
        package.writestr(name, installer, ZIP_STORED)
        package.writestr("server-cert.pem", certificate)
        package.writestr("policy-trust.json", trust)
    return output.getvalue()
