"""Verify that a prepared Windows Agent upgrade targets the existing enrollment."""

from __future__ import annotations

import ssl
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent_runtime import DeviceEnrollment
from app.local_store import data_directory
from app.policy_lab_agent import _load_trust
from app.security.tls import certificate_matches_pin


def check_target(
    enrollment: DeviceEnrollment, origin: str, pin: str, policy_trust: Path, certificate: Path,
) -> None:
    state = enrollment.read()
    if state.get("pending_deletion_id"):
        raise ValueError("A data deletion is in progress")
    installed_pin = state["certificate_pin"].lower()
    incoming = ssl.PEM_cert_to_DER_cert(certificate.read_text(encoding="ascii"))
    # The package names its certificate; the enrollment may hold the key of that certificate instead.
    same_server = installed_pin == pin.lower() or (
        certificate_matches_pin(incoming, installed_pin) and certificate_matches_pin(incoming, pin)
    )
    if state["base_url"].rstrip("/") != origin.rstrip("/") or not same_server:
        raise ValueError("Server origin or certificate pin differs from enrollment")
    installed_id, installed_key = _load_trust(enrollment.trust_file)
    target_id, target_key = _load_trust(policy_trust)
    if installed_id != target_id or installed_key.public_bytes_raw() != target_key.public_bytes_raw():
        raise ValueError("Policy verification key differs from enrollment")
    for path in (enrollment.ca_file, certificate):
        der = ssl.PEM_cert_to_DER_cert(path.read_text(encoding="ascii"))
        if not certificate_matches_pin(der, installed_pin):
            raise ValueError("Certificate file does not match the enrollment pin")


if __name__ == "__main__":
    origin, pin, trust_path, certificate_path = sys.argv[1:]
    try:
        check_target(DeviceEnrollment(data_directory()), origin, pin, Path(trust_path), Path(certificate_path))
    except (KeyError, OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(f"Prepared upgrade rejected: {exc}") from None
