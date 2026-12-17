"""Verify the install guide over real HTTPS: parent page, public page and download.
Temporary database, keys and certificate; synthetic data only."""

from __future__ import annotations

import base64
import hashlib
import http.cookiejar
import io
import json
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(ok: object, message: str) -> None:
    if not ok:
        raise AssertionError(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def browser(context: ssl.SSLContext):
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context),
                                       urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), NoRedirect)


def call(opener, url: str, body: dict | None = None, headers: dict | None = None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with opener.open(request, timeout=10) as answer:
            return answer.status, answer.headers, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def ensure_installer() -> None:
    """A clean checkout has no build output, so build the lab installer the server offers."""
    if not (ROOT / "dist/OpenGuardKids-Agent-Lab-Setup.exe").is_file():
        subprocess.run([sys.executable, str(ROOT / "scripts/build_agent_package.py"), "--exe"],
                       check=True, stdout=subprocess.DEVNULL)


def main() -> None:
    ensure_installer()
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        subprocess.run([sys.executable, str(ROOT / "scripts/create_task078_lab_certificate.py"), "--host-ip", "127.0.0.1",
                        "--output-dir", str(folder)], check=True, stdout=subprocess.DEVNULL)
        cert, key = folder / "server-cert.pem", folder / "server-key.pem"
        # A combined file is common; its private half must never reach the download.
        combined = folder / "combined.pem"
        combined.write_text(key.read_text() + cert.read_text(), encoding="ascii")
        signer = Ed25519PrivateKey.generate()
        encode = lambda value: base64.b64encode(value).decode("ascii")
        settings = {
            "OPENGUARD_DATA_KEY_B64": encode(secrets.token_bytes(32)), "OPENGUARD_DATA_KEY_ID": "verify",
            "OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64": encode(secrets.token_bytes(32)),
            "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": encode(signer.private_bytes_raw()),
            "OPENGUARD_POLICY_SIGNING_KEY_ID": "verify", "OPENGUARD_DB_PATH": str(folder / "lab.sqlite3"),
        }
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"https://127.0.0.1:{port}"
        server = subprocess.Popen([sys.executable, str(ROOT / "scripts/run_https.py"), "--cert", str(combined), "--key", str(key),
                                   "--port", str(port)], cwd=ROOT, env=os.environ | settings,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            context = ssl.create_default_context(cafile=str(cert))
            visitor, parent, other = browser(context), browser(context), browser(context)
            for _ in range(60):
                try:
                    if call(visitor, base + "/health")[0] == 200:
                        break
                except OSError:
                    time.sleep(0.25)
            else:
                raise AssertionError("the HTTPS server did not start")
            run(base, visitor, parent, other, cert, key, signer)
        finally:
            server.terminate()
            server.wait(10)
            # The venv launcher ends first; its child frees the database a moment later.
            for _ in range(40):
                try:
                    (folder / "lab.sqlite3").unlink(missing_ok=True)
                    break
                except PermissionError:
                    time.sleep(0.25)


def sign_in(opener, base: str, email: str) -> str:
    """Register and sign in; return the id of a new child profile."""
    origin, password = {"Origin": base}, secrets.token_urlsafe(16)
    page = json.loads(call(opener, base + "/auth/csrf")[2])
    status, _, body = call(opener, base + "/auth/register", {"email": email, "password": password, "password_confirmation": password,
                                                                 "csrf_token": page["csrf_token"]}, origin)
    check(status == 202, f"registration: HTTP {status} {body[:200]}")
    page = json.loads(call(opener, base + "/auth/csrf")[2])
    status, _, body = call(opener, base + "/auth/login", {"email": email, "password": password, "csrf_token": page["csrf_token"]}, origin)
    check(status == 200, f"sign-in: HTTP {status} {body[:200]}")
    status, _, body = call(opener, base + "/parent/children", {"display_name": "Be thu"}, origin | {"X-CSRF-Token": dashboard_token(opener, base)})
    check(status in (200, 201), f"profile: HTTP {status} {body[:200]}")
    return re.search(r'href="/parent/children/([^/"]+)/install"', call(opener, base + "/parent/dashboard")[2].decode()).group(1)


def dashboard_token(opener, base: str) -> str:
    return json.loads(re.search(r"OGK_CSRF = (\"[^\"]+\")", call(opener, base + "/parent/dashboard")[2].decode()).group(1))


def run(base, visitor, parent, other, cert, key, signer) -> None:
    status, _, body = call(visitor, base + "/install")
    public = body.decode()
    pin = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    shown = " ".join(pin[i:i + 8] for i in range(0, 64, 8))
    check(status == 200 and 'href="/install/OpenGuardKids-Setup.zip"' in public, "public page lacks the download")
    check(shown not in public and "pair-button" not in public, "the code to compare must stay on the parent's own page")

    status, headers, body = call(visitor, base + "/install/OpenGuardKids-Setup.zip")
    check(status == 200 and "attachment" in headers["Content-Disposition"], f"download: HTTP {status}")
    package = zipfile.ZipFile(io.BytesIO(body))
    check(sorted(package.namelist()) == ["OpenGuardKids-Agent-Lab-Setup.exe", "policy-trust.json", "server-cert.pem"],
          f"unexpected files: {package.namelist()}")
    check(package.read("OpenGuardKids-Agent-Lab-Setup.exe") == (ROOT / "dist/OpenGuardKids-Agent-Lab-Setup.exe").read_bytes(), "installer changed")
    pem = package.read("server-cert.pem").decode()
    check("PRIVATE" not in pem and hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem.strip())).hexdigest() == pin, "wrong certificate, or a private key")
    check(json.loads(package.read("policy-trust.json")) == {
        "key_id": "verify", "public_key_b64": base64.b64encode(signer.public_key().public_bytes_raw()).decode()}, "wrong policy key")
    secret_lines = [line for line in key.read_text().splitlines() if len(line) == 64 and "-" not in line]
    check(secret_lines and not any(line.encode() in body for line in secret_lines), "private key material in the download")
    print("Public page and three-file download without private keys: PASS")

    child = sign_in(parent, base, "parent.install@example.test")
    stranger_child = sign_in(other, base, "other.install@example.test")
    page_url = f"{base}/parent/children/{child}/install"
    status, headers, _ = call(visitor, page_url)
    check(status == 303 and headers["Location"] == "/auth/login", "the parent page opened without signing in")
    check(call(parent, f"{base}/parent/children/{stranger_child}/install")[0] == 404, "another family's profile opened")
    status, _, body = call(parent, page_url)
    html = body.decode()
    check(status == 200 and shown in html and f"<code>{base}/install</code>" in html and f"<code>{base}</code>" in html,
          "parent page lacks the address or certificate code")
    print("Parent page needs its own session and shows the running server's code: PASS")

    token = json.loads(re.search(r"OGK_CSRF = (\"[^\"]+\")", html).group(1))
    consent = json.loads(call(parent, base + "/enroll/consent")[2])
    status, _, body = call(parent, base + "/enroll/codes", {"child_id": child, "consent_confirmed": True,
                           "consent_statement_version": consent["version"]}, {"Origin": base, "X-CSRF-Token": token})
    check(status == 201 and json.loads(body)["code"], f"pairing code: HTTP {status}")
    print("Pairing code issued with the install page's own token: PASS")

    from app.services import installer_download
    saved = os.environ.pop(installer_download.CERTIFICATE_FILE_ENV, None)
    try:
        installer_download.server_certificate()
        raise AssertionError("a missing certificate was accepted")
    except installer_download.InstallerUnavailable:
        pass
    finally:
        if saved is not None:
            os.environ[installer_download.CERTIFICATE_FILE_ENV] = saved
    print("Missing certificate is reported instead of offering a broken download: PASS")


if __name__ == "__main__":
    main()
