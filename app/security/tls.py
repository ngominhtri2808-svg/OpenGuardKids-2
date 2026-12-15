"""TLS configuration helpers for the lab HTTPS server."""

from __future__ import annotations

import ssl
import hashlib
import hmac
import socket
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def create_server_context(certfile: str | Path, keyfile: str | Path) -> ssl.SSLContext:
    """Create an HTTPS server context that refuses protocol versions below TLS 1.2."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=str(certfile), keyfile=str(keyfile))
    return context


def create_pinned_client_context(cafile: str | Path | None = None) -> ssl.SSLContext:
    """Create a normal CA/hostname-verifying client context with TLS 1.2 minimum."""
    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if cafile is not None:
        context.load_verify_locations(cafile=str(cafile))
    return context


def certificate_sha256_pin(certificate_der: bytes) -> str:
    """Return a lowercase SHA-256 hex pin for the complete DER certificate."""
    return hashlib.sha256(certificate_der).hexdigest()


def public_key_sha256_pin(certificate_der: bytes) -> str:
    """Return the SHA-256 pin of the certificate's public key (SPKI).

    It stays the same when the certificate is renewed with the same private key.
    """
    key = x509.load_der_x509_certificate(certificate_der).public_key()
    return hashlib.sha256(key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)).hexdigest()


def certificate_matches_pin(certificate_der: bytes | None, expected_pin: str) -> bool:
    """Accept a pin of this exact certificate or of its public key."""
    if not certificate_der:
        return False
    expected_pin = expected_pin.lower()
    if hmac.compare_digest(certificate_sha256_pin(certificate_der), expected_pin):
        return True
    try:
        return hmac.compare_digest(public_key_sha256_pin(certificate_der), expected_pin)
    except ValueError:
        return False


def pinned_client_context(
    expected_pin: str, cafile: str | Path | None = None
) -> ssl.SSLContext:
    """Check the pin on each HTTPS/WSS socket before sending application data.

    After an accepted handshake ``context.server_key_pin`` holds the public-key pin.
    """
    if len(expected_pin) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in expected_pin):
        raise ValueError("Certificate pin must be a 64-character SHA-256 hex digest")
    expected_pin = expected_pin.lower()

    class PinnedSocket(ssl.SSLSocket):
        def do_handshake(self, block: bool = False) -> None:
            super().do_handshake(block)
            certificate = self.getpeercert(binary_form=True)
            if not certificate_matches_pin(certificate, expected_pin):
                raise ssl.SSLCertVerificationError("Server certificate pin mismatch")
            context.server_key_pin = public_key_sha256_pin(certificate)

    context = create_pinned_client_context(cafile)
    context.server_key_pin = None
    context.sslsocket_class = PinnedSocket
    return context


def connect_pinned(
    host: str,
    port: int,
    expected_sha256_pin: str,
    *,
    context: ssl.SSLContext | None = None,
    timeout: float = 10.0,
) -> ssl.SSLSocket:
    """Connect with CA/hostname verification, then enforce the certificate pin."""
    if len(expected_sha256_pin) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in expected_sha256_pin):
        raise ValueError("Certificate pin must be a 64-character SHA-256 hex digest")

    client_context = context or create_pinned_client_context()
    if client_context.minimum_version < ssl.TLSVersion.TLSv1_2:
        raise ValueError("TLS client minimum version must be TLS 1.2 or newer")
    if not client_context.check_hostname or client_context.verify_mode != ssl.CERT_REQUIRED:
        raise ValueError("TLS client must verify the certificate chain and hostname")
    raw_socket = socket.create_connection((host, port), timeout=timeout)
    try:
        tls_socket = client_context.wrap_socket(raw_socket, server_hostname=host)
        if not certificate_matches_pin(tls_socket.getpeercert(binary_form=True), expected_sha256_pin):
            tls_socket.close()
            raise ssl.SSLCertVerificationError("Server certificate pin mismatch")
        return tls_socket
    except Exception:
        raw_socket.close()
        raise
