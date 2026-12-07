"""Verify the VM can reach the TASK-078 lab API over authenticated HTTPS."""

from __future__ import annotations

import argparse
import json
import platform
import ssl
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.security.tls import (  # noqa: E402
    certificate_sha256_pin,
    connect_pinned,
    create_pinned_client_context,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", required=True, help="HTTPS URL of the API on the lab host")
    parser.add_argument("--cert", required=True, type=Path, help="Public server certificate copied from the host")
    args = parser.parse_args()
    parsed = urlsplit(args.api_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        parser.error("api-url must be an HTTPS URL without credentials")
    cert_pem = args.cert.read_text(encoding="ascii")
    pin = certificate_sha256_pin(ssl.PEM_cert_to_DER_cert(cert_pem))
    context = create_pinned_client_context(args.cert)
    port = parsed.port or 443
    with connect_pinned(parsed.hostname, port, pin, context=context, timeout=10) as connection:
        print(f"TLS {connection.version()} certificate and hostname verified: PASS")
    request = Request(args.api_url.rstrip("/") + "/health", headers={"Accept": "application/json"})
    with urlopen(request, context=context, timeout=10) as response:
        document = json.loads(response.read().decode("utf-8"))
        if response.status != 200 or document.get("status") != "ok":
            raise RuntimeError(f"API health check failed (HTTP {response.status})")
    print("Authenticated HTTPS /health (HTTP 200): PASS")
    print(f"Client OS: {platform.platform()}; Python: {platform.python_version()}")
    print("TASK-078 VM-to-API HTTPS link: PASS (no enrollment or policy change)")


if __name__ == "__main__":
    main()
