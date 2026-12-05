"""Print the SHA-256 certificate pin for a PEM certificate."""

from __future__ import annotations

import argparse
import ssl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.security.tls import certificate_sha256_pin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("certificate", type=Path, help="PEM certificate file")
    args = parser.parse_args()
    certificate_pem = args.certificate.read_text(encoding="ascii")
    certificate_der = ssl.PEM_cert_to_DER_cert(certificate_pem)
    print(certificate_sha256_pin(certificate_der))


if __name__ == "__main__":
    main()
