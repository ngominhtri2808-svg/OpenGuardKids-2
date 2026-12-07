"""Create a short-lived HTTPS certificate for one lab server IP.

Only copy the certificate to the VM. Keep the private key on the API host.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-ip", required=True, type=ipaddress.ip_address)
    parser.add_argument("--output-dir", type=Path, default=Path(".local-certs") / "task078")
    args = parser.parse_args()
    if args.host_ip.is_unspecified or args.host_ip.is_multicast:
        parser.error("host IP must identify this lab server")
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    cert_path = output_dir / "server-cert.pem"
    key_path = output_dir / "server-key.pem"
    if cert_path.exists() or key_path.exists():
        parser.error("certificate or key already exists; choose a new output directory")

    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=7)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "OpenGuardKids TASK-078 lab")])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(expires_at)
        .add_extension(
            x509.SubjectAlternativeName([
                x509.IPAddress(args.host_ip),
                x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                x509.DNSName("localhost"),
            ]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, key_encipherment=True, content_commitment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=False, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .sign(key, hashes.SHA256())
    )
    try:
        with key_path.open("xb") as private_file:
            private_file.write(key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption(),
            ))
        os.chmod(key_path, 0o600)
        with cert_path.open("xb") as public_file:
            public_file.write(certificate.public_bytes(serialization.Encoding.PEM))
    except Exception:
        key_path.unlink(missing_ok=True)
        cert_path.unlink(missing_ok=True)
        raise
    print(f"Certificate: {cert_path}")
    print(f"Private key (host only): {key_path}")
    print(f"Valid for IP {args.host_ip} until {expires_at.isoformat()}")


if __name__ == "__main__":
    main()
