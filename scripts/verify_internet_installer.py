"""Check what the internet server offers for download, with temporary keys and a stand-in installer."""

from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import ssl
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from cryptography.hazmat.primitives.serialization import Encoding  # noqa: E402

import run_production  # noqa: E402
import verify_certificate_renewal as certificates  # noqa: E402
import verify_production_mode as server  # noqa: E402
import verify_server_backup as paired  # noqa: E402
from app.agent_runtime import AgentApi  # noqa: E402
from app.security.tls import public_key_sha256_pin  # noqa: E402
from app.services import installer_download  # noqa: E402
from app.services.installer_download import STANDALONE_MARK, public_root  # noqa: E402

ZIP_PATH = "/install/OpenGuardKids-Setup.zip"


def pem(certificate) -> str:
    return certificate.public_bytes(Encoding.PEM).decode("ascii").strip()


def download(port: int) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection(server.HOST, port, timeout=20)
    try:
        connection.request("GET", ZIP_PATH, headers={
            "Host": server.HOST, "X-Forwarded-For": "203.0.113.9", "X-Forwarded-Proto": "https"})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def parent_page(port: int, child_id: str) -> str:
    token, cookie = server.csrf(port, "198.51.100.40")
    _, headers, _ = server.call(port, "/auth/login", client="198.51.100.40", cookie=cookie, body={
        "email": server.EMAIL, "password": server.PASSWORD, "csrf_token": token})
    session = next(value.partition(";")[0] for value in headers.get_all("Set-Cookie") if "max-age=0" not in value.lower())
    status, _, page = server.call(port, f"/parent/children/{child_id}/install", client="198.51.100.40", cookie=session)
    assert status == 200, (status, page[:200])
    return page


def verify_pages(root: Path) -> None:
    state = root / "state"
    run_production.initialize(state)
    os.environ.update(run_production.load_keys(state))
    certificate = server.write_certificate(root / "server.pem")
    server.add_parent(state)
    child_id, *_ = paired.pair(state / run_production.DATABASE_NAME)

    with server.running(state, certificate) as (port, log):
        assert "Chưa tải được bộ cài" in server.call(port, "/install")[2] and download(port)[0] == 503
        assert "there is no installer" in log.read_text(encoding="utf-8")
    installer = state / run_production.INSTALLER_PATH
    installer.parent.mkdir()
    installer.write_bytes(b"MZ the Hyper-V installer")
    server.refused(lambda: run_production.check_installer(installer), "is not the x64 installer")
    print("Without the x64 installer nothing is offered, and the Hyper-V one is refused: PASS")

    content = b"MZ" + os.urandom(5000) + STANDALONE_MARK + b"end"
    installer.write_bytes(content)
    with server.running(state, certificate) as (port, _log):
        page = server.call(port, "/install")[2]
        assert "OpenGuardKids-Setup.exe" in page and "Hyper-V" not in page and "Agent-Lab" not in page
        status, body = download(port)
        assert status == 200 and download(port)[1] == body
        package = zipfile.ZipFile(io.BytesIO(body))
        assert sorted(package.namelist()) == ["OpenGuardKids-Setup.exe", "policy-trust.json", "server-cert.pem"]
        assert package.read("OpenGuardKids-Setup.exe") == content
        assert package.read("server-cert.pem").decode().split() == certificate.read_text().split()
        assert json.loads(package.read("policy-trust.json")) == json.loads((state / run_production.TRUST_NAME).read_text())
        page = parent_page(port, child_id)
        assert hashlib.sha256(content).hexdigest() in page and "Windows 10 22H2" in page
        assert "Hyper-V" not in page and "python.org" not in page and f"<code>{server.ORIGIN}/install</code>" in page
        # An update of the file is offered without a restart.
        installer.write_bytes(content + b"2")
        assert zipfile.ZipFile(io.BytesIO(download(port)[1])).read("OpenGuardKids-Setup.exe") == content + b"2"
    print("The download holds the x64 installer, the certificate and the policy key, and the pages describe it: PASS")


def verify_root(root: Path) -> None:
    """A renewal signed by another intermediate works on a computer that lacks the public root."""
    root_key, first_key, second_key, server_key = (certificates.new_key() for _ in range(4))
    make = certificates.certificate
    top = make("Public Root", root_key, "Public Root", root_key, ca=True)
    stranger = make("Public Root", first_key, "Public Root", first_key, ca=True)  # same name, another key
    first = make("Intermediate 1", first_key, "Public Root", root_key, ca=True)
    second = make("Intermediate 2", second_key, "Public Root", root_key, ca=True)
    leaf = make("server", server_key, "Intermediate 1", first_key)
    renewed = make("server", server_key, "Intermediate 2", second_key)
    chain_file = root / "fullchain.pem"
    chain_file.write_text(pem(leaf) + "\n" + pem(first) + "\n")
    environment = {"OGK_ENVIRONMENT": "production", installer_download.CERTIFICATE_FILE_ENV: str(chain_file)}
    with patch.object(installer_download, "_trusted_roots", lambda: [stranger, top]):
        public_root.cache_clear()
        with patch.dict(os.environ, environment):
            offered, pin = installer_download.server_certificate()
        assert offered.split() == f"{pem(leaf)}\n{pem(first)}\n{pem(top)}".split() and pin == certificates.pin_of(leaf)
        assert public_root(pem(top)) == "", "a self-signed certificate needs no root"
        with patch.dict(os.environ, {installer_download.CERTIFICATE_FILE_ENV: str(chain_file)}):
            assert installer_download.server_certificate()[0].split() == chain_file.read_text().split(), "the lab changed"
        public_root.cache_clear()

    original = ssl.SSLContext.load_cert_chain

    def load_with_intermediate(context, certfile, keyfile):
        Path(certfile).write_text(pem(renewed) + "\n" + pem(second) + "\n")
        original(context, certfile=certfile, keyfile=keyfile)

    stored_pin = public_key_sha256_pin(leaf.public_bytes(Encoding.DER))
    with_root, without_root = root / "with.pem", root / "without.pem"
    with_root.write_text(offered)
    without_root.write_text(chain_file.read_text())
    with patch.object(ssl.SSLContext, "load_cert_chain", load_with_intermediate), \
            certificates.serving(root, renewed, server_key) as origin:
        AgentApi(origin, stored_pin, with_root).post("/heartbeat", {})
        try:
            AgentApi(origin, stored_pin, without_root).post("/heartbeat", {})
        except URLError as exc:
            assert isinstance(exc.reason, ssl.SSLCertVerificationError), exc
        else:
            raise AssertionError("the root makes no difference; this check proves nothing")
    print("The download includes the public root, so a renewal from another intermediate is accepted: PASS")


def main() -> None:
    with patch.dict(os.environ, server.clean_environment(), clear=True), \
            tempfile.TemporaryDirectory(prefix="ogk-download-", ignore_cleanup_errors=True) as temp:
        verify_root(Path(temp))
        verify_pages(Path(temp))
    print("Internet installer verification: PASS (temporary keys and data removed)")


if __name__ == "__main__":
    main()
