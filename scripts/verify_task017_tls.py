"""Verify successful TLS 1.2+ and rejection of TLS 1.1 on a local test server."""

from __future__ import annotations

import socket
import ssl
import subprocess
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.security.tls import create_server_context


def handshake(server_context: ssl.SSLContext, version: ssl.TLSVersion) -> bool:
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    port = listener.getsockname()[1]
    accepted: list[bool] = []

    def serve_once() -> None:
        try:
            raw, _ = listener.accept()
            raw.settimeout(5)
            try:
                tls_socket = server_context.wrap_socket(raw, server_side=True)
                accepted.append(True)
                tls_socket.close()
            except (ssl.SSLError, OSError):
                accepted.append(False)
        finally:
            listener.close()

    thread = threading.Thread(target=serve_once, daemon=True)
    thread.start()
    client_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client_context.check_hostname = False
    client_context.verify_mode = ssl.CERT_NONE
    client_context.minimum_version = version
    client_context.maximum_version = version
    if version < ssl.TLSVersion.TLSv1_2:
        client_context.set_ciphers("DEFAULT:@SECLEVEL=0")

    client_ok = False
    expected_version = {
        ssl.TLSVersion.TLSv1_1: "TLSv1.1",
        ssl.TLSVersion.TLSv1_2: "TLSv1.2",
        ssl.TLSVersion.TLSv1_3: "TLSv1.3",
    }[version]
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with client_context.wrap_socket(raw, server_hostname="localhost") as tls:
                client_ok = tls.version() == expected_version
    except (ssl.SSLError, OSError):
        client_ok = False
    thread.join(timeout=6)
    if thread.is_alive():
        raise RuntimeError("TLS test server did not finish")
    # A successful client-side wrap proves the peer completed the TLS handshake;
    # TLS 1.3 may report a close alert after that handshake completes.
    return client_ok


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="openguard-task017-") as temp_dir:
        temp = Path(temp_dir)
        cert_path = temp / "server-cert.pem"
        key_path = temp / "server-key.pem"
        subprocess.run(
            [
                "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", str(key_path), "-out", str(cert_path), "-days", "1",
                "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        server_context = create_server_context(cert_path, key_path)
        if server_context.minimum_version != ssl.TLSVersion.TLSv1_2:
            raise RuntimeError("Server TLS minimum is not TLS 1.2")

        if not handshake(server_context, ssl.TLSVersion.TLSv1_2):
            raise RuntimeError("TLS 1.2 handshake failed")
        print("TLS 1.2 handshake: PASS")

        if not handshake(server_context, ssl.TLSVersion.TLSv1_3):
            raise RuntimeError("TLS 1.3 handshake failed")
        print("TLS 1.3 handshake: PASS")

        if handshake(server_context, ssl.TLSVersion.TLSv1_1):
            raise RuntimeError("Server unexpectedly accepted TLS 1.1")
        print("TLS 1.1 rejection: PASS")

    print("Temporary self-signed certificate: removed automatically")
    print("TASK-017 TLS verification: PASS")


if __name__ == "__main__":
    main()
