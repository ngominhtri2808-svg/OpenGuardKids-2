"""Verify CA/hostname validation and SHA-256 certificate pinning."""

from __future__ import annotations

import ssl
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.security.tls import (  # noqa: E402
    certificate_sha256_pin,
    connect_pinned,
    create_pinned_client_context,
    create_server_context,
)


def create_certificate(directory: Path, label: str) -> tuple[Path, Path]:
    cert = directory / f"{label}-cert.pem"
    key = directory / f"{label}-key.pem"
    subprocess.run(
        [
            "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", str(key), "-out", str(cert), "-days", "1",
            "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return cert, key


def start_one_shot_server(context: ssl.SSLContext) -> tuple[int, threading.Thread]:
    import socket

    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]

    def serve() -> None:
        try:
            raw, _ = listener.accept()
            try:
                tls_socket = context.wrap_socket(raw, server_side=True)
                tls_socket.close()
            except (ssl.SSLError, OSError):
                raw.close()
        finally:
            listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return port, thread


def expect_pin_rejected(cert_path: Path, key_path: Path, context: ssl.SSLContext, pin: str) -> None:
    port, thread = start_one_shot_server(create_server_context(cert_path, key_path))
    try:
        client = connect_pinned("localhost", port, pin, context=context)
    except ssl.SSLCertVerificationError as exc:
        if "pin mismatch" not in str(exc).lower():
            raise
    else:
        client.close()
        raise RuntimeError("Unexpected certificate pin was accepted")
    thread.join(timeout=5)
    if thread.is_alive():
        raise RuntimeError("Test TLS server did not finish")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="openguard-task018-") as temp_dir:
        temp = Path(temp_dir)
        cert_a, key_a = create_certificate(temp, "server-a")
        cert_b, key_b = create_certificate(temp, "server-b")
        trust_bundle = temp / "lab-trust.pem"
        trust_bundle.write_bytes(cert_a.read_bytes() + b"\n" + cert_b.read_bytes())
        pin_a = certificate_sha256_pin(ssl.PEM_cert_to_DER_cert(cert_a.read_text()))

        context = create_pinned_client_context(trust_bundle)
        port, thread = start_one_shot_server(create_server_context(cert_a, key_a))
        with connect_pinned("localhost", port, pin_a, context=context) as connection:
            if connection.version() not in {"TLSv1.2", "TLSv1.3"}:
                raise RuntimeError(f"Unexpected TLS version {connection.version()}")
        thread.join(timeout=5)
        if thread.is_alive():
            raise RuntimeError("Test TLS server did not finish")
        print("Trusted server with matching pin: PASS")

        expect_pin_rejected(cert_a, key_a, context, "0" * 64)
        print("Correct certificate with wrong configured pin: PASS (rejected)")

        expect_pin_rejected(cert_b, key_b, context, pin_a)
        print("Replacement certificate with old pin: PASS (rejected)")

    print("Temporary certificates and trust bundle: removed automatically")
    print("TASK-018 certificate-pin verification: PASS")


if __name__ == "__main__":
    main()
