"""Verify that a paired agent survives a certificate renewal and still refuses other servers."""

from __future__ import annotations

import getpass
import ipaddress
import json
import ssl
import sys
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from urllib.request import Request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

from app import agent_runtime  # noqa: E402
from app.agent_runtime import AgentApi, DeviceEnrollment  # noqa: E402
from app.security.tls import (  # noqa: E402
    certificate_sha256_pin, connect_pinned, create_pinned_client_context, create_server_context, public_key_sha256_pin,
)


def new_key():
    return ec.generate_private_key(ec.SECP256R1())


def name(text: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, text)])


def certificate(subject: str, key, issuer: str, issuer_key, *, ca: bool = False, host: str = "127.0.0.1",
                expired: bool = False) -> x509.Certificate:
    now = datetime.now(timezone.utc)
    start, end = (now - timedelta(days=9), now - timedelta(days=2)) if expired else (
        now - timedelta(minutes=5), now + timedelta(days=1))
    builder = (
        x509.CertificateBuilder().subject_name(name(subject)).issuer_name(name(issuer)).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(start).not_valid_after(end)
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer_key.public_key()), critical=False)
    )
    if ca:
        builder = builder.add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)
    else:
        builder = builder.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False)
    return builder.sign(issuer_key, hashes.SHA256())


class Handler(BaseHTTPRequestHandler):
    enrolled = {"device_id": "d", "child_id": "c", "access_token": "a", "refresh_token": "r", "access_expires_at": "x"}
    requests: list[str] = []

    def _reply(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.requests.append(self.path)
        body = json.dumps(self.enrolled).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = _reply

    def log_message(self, *_args) -> None:
        pass


@contextmanager
def serving(folder: Path, cert: x509.Certificate, key):
    cert_file, key_file = folder / "served.pem", folder / "served.key"
    cert_file.write_bytes(cert.public_bytes(Encoding.PEM))
    key_file.write_bytes(key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    context = create_server_context(cert_file, key_file)

    class Server(ThreadingHTTPServer):
        def handle_error(self, *_args) -> None:
            pass  # Refused handshakes are expected here.

    with Server(("127.0.0.1", 0), Handler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"https://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join(5)


def pin_of(cert: x509.Certificate) -> str:
    return certificate_sha256_pin(cert.public_bytes(Encoding.DER))


def pair(folder: Path, origin: str, pin: str) -> dict:
    """Run the real pairing code; only administrator rights, the prompt and the policy key are replaced."""
    import win32com.shell.shell as shell

    with (
        patch.object(shell, "IsUserAnAdmin", lambda: True), patch.object(agent_runtime, "_load_trust", lambda _p: {}),
        patch.object(agent_runtime, "data_directory", lambda: folder),
        patch.object(getpass, "getpass", lambda _p: "ABCD2345"),
    ):
        agent_runtime.pair_device(origin, pin)
    return DeviceEnrollment(folder).read()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-renewal-") as temp:
        folder = Path(temp)
        ca_key, server_key, other_key, rogue_key = new_key(), new_key(), new_key(), new_key()
        ca = certificate("Test CA", ca_key, "Test CA", ca_key, ca=True)
        first = certificate("server", server_key, "Test CA", ca_key)
        renewed = certificate("server", server_key, "Test CA", ca_key)
        enrollment = DeviceEnrollment(folder)
        # As the installer leaves it: the certificate that was compared, followed by its CA.
        enrollment.ca_file.write_bytes(first.public_bytes(Encoding.PEM) + ca.public_bytes(Encoding.PEM))

        with serving(folder, renewed, server_key) as origin:
            Handler.requests.clear()
            try:
                pair(folder, origin, pin_of(first))
            except URLError as exc:
                assert "pin mismatch" in str(exc), exc
            else:
                raise AssertionError("pairing accepted a certificate that was not the confirmed one")
            assert not Handler.requests and not enrollment.path.exists()
        print("Pairing needs the exact certificate that was confirmed, and sends no code otherwise: PASS")

        with serving(folder, first, server_key) as origin:
            state = pair(folder, origin, pin_of(first))
        saved = state["certificate_pin"]
        assert saved == public_key_sha256_pin(first.public_bytes(Encoding.DER)) != pin_of(first)

        def attempt(cert: x509.Certificate, key, pin: str = saved) -> str | None:
            """None when the request went through, otherwise why TLS refused it."""
            with serving(folder, cert, key) as origin:
                Handler.requests.clear()
                api = AgentApi(origin, pin, enrollment.ca_file)
                try:
                    with api.open(Request(origin + "/health")) as response:
                        assert response.status == 200
                    reason = None
                except URLError as exc:
                    assert isinstance(exc.reason, ssl.SSLCertVerificationError), exc
                    reason = str(exc.reason)
                assert bool(Handler.requests) == (reason is None), "a refused server still received a request"
                # The installer's own connection check must agree with the agent.
                try:
                    connect_pinned("127.0.0.1", int(origin.rsplit(":", 1)[1]), pin,
                                   context=create_pinned_client_context(enrollment.ca_file)).close()
                    assert reason is None
                except ssl.SSLCertVerificationError:
                    assert reason is not None
                return reason

        assert attempt(first, server_key) is None
        assert attempt(renewed, server_key) is None
        print("Paired agent connects before and after a renewal with the same key: PASS")

        assert attempt(first, server_key, pin_of(first)) is None
        assert "pin mismatch" in attempt(renewed, server_key, pin_of(first))
        print("Computers paired earlier keep their exact certificate pin: PASS")

        for label, cert, key, expected in (
            ("another key from the same CA", certificate("server", other_key, "Test CA", ca_key), other_key, "pin mismatch"),
            ("right key, unknown CA", certificate("server", server_key, "Rogue CA", rogue_key), server_key, "verify failed"),
            ("right key, other address", certificate("server", server_key, "Test CA", ca_key, host="127.0.0.9"),
             server_key, "verify failed"),
            ("right key, expired", certificate("server", server_key, "Test CA", ca_key, expired=True),
             server_key, "verify failed"),
        ):
            reason = attempt(cert, key)
            assert reason and expected in reason, (label, reason)
            print(f"Refused, {label}: PASS")
    print("Certificate renewal verification: PASS")


if __name__ == "__main__":
    main()
