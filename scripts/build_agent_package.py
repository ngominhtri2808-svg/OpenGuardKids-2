"""Build a Windows lab package with an explicit source and script allowlist."""

import argparse
import base64
import hashlib
import json
import os
import ssl
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "app/openguard.ico",
    "README.md",
    "PRIVACY.md",
    "LAB_WINDOWS_VM.md",
    "requirements.txt",
    "catalogs/safe_search_policy_strict.json",
    "catalogs/classification_catalog_seed_240.json",
    "catalogs/age_inappropriate_seed_v1.json",
    "scripts/install_agent.ps1",
    "scripts/setup_questions.ps1",
    "scripts/check_prepared_upgrade.py",
    "scripts/uninstall_agent.ps1",
    "scripts/lab_dns.ps1",
    "scripts/provision_task030_acl.ps1",
    "scripts/verify_task031_service_store.py",
)


def write_lab_settings(package: ZipFile, args: argparse.Namespace) -> None:
    origin = urlsplit(args.lab_origin)
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.path not in {"", "/"} or origin.query or origin.fragment):
        raise ValueError("Prepared lab setup requires an HTTPS origin without credentials")
    certificate = ssl.PEM_cert_to_DER_cert((args.lab_trust / "server-cert.pem").read_text(encoding="ascii"))
    trust = json.loads((args.lab_trust / "policy-trust.json").read_text(encoding="utf-8"))
    verification_key = base64.b64decode(trust["public_key_b64"], validate=True)
    if len(verification_key) != 32 or not isinstance(trust["key_id"], str) or not trust["key_id"]:
        raise ValueError("Expected an Ed25519 public verification key")
    package.writestr("vm-lab/server-cert.pem", ssl.DER_cert_to_PEM_cert(certificate))
    package.writestr("vm-lab/policy-trust.json", json.dumps({
        "key_id": trust["key_id"],
        "public_key_b64": base64.b64encode(verification_key).decode("ascii"),
    }))
    package.writestr("vm-lab/setup.json", json.dumps({
        "ComputerName": args.guest_name,
        "ChildAccount": args.lab_child,
        "ServerOrigin": args.lab_origin,
        "CertificatePin": hashlib.sha256(certificate).hexdigest(),
    }))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", action="store_true", help="Also compile the self-extracting Windows setup")
    parser.add_argument("--lab-origin", help="HTTPS origin for an optional prepared VM setup")
    parser.add_argument("--lab-trust", type=Path, help="Directory with server-cert.pem and policy-trust.json")
    parser.add_argument("--guest-name", default="OpenGuardKids")
    parser.add_argument("--lab-child", default="OpenGuardLab")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if bool(args.lab_origin) != bool(args.lab_trust):
        parser.error("--lab-origin and --lab-trust must be used together")
    basename = "OpenGuardKids-Prepared-VM" if args.lab_origin else "OpenGuardKids-Agent-Lab"
    target = args.output_dir.resolve() / f"{basename}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    sources = sorted((ROOT / "app").rglob("*.py")) + [ROOT / file for file in FILES]
    with ZipFile(target, "w", ZIP_DEFLATED) as package:
        for source in sources:
            archive_path = source.relative_to(ROOT).as_posix()
            if source.suffix == ".ps1":
                # Windows PowerShell 5.1 interprets UTF-8 without a BOM using the system code page.
                script = source.read_text(encoding="utf-8-sig")
                package.writestr(archive_path, script.encode("utf-8-sig"))
            else:
                package.write(source, archive_path)
        if args.lab_origin:
            write_lab_settings(package, args)
    with ZipFile(target) as package:
        broken_entry = package.testzip()
        if broken_entry is not None:
            raise RuntimeError(f"Package integrity check failed: {broken_entry}")
    print(f"Package built and verified: {target}")
    if args.exe:
        framework = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319"
        executable = target.with_name(f"{basename}-Setup.exe")
        subprocess.run([
            str(framework / "csc.exe"),
            "/nologo", "/codepage:65001", "/target:exe", "/platform:x64",
            f"/reference:{framework / 'System.IO.Compression.FileSystem.dll'}",
            "/reference:System.Windows.Forms.dll",
            f"/win32manifest:{ROOT / 'scripts' / 'AgentSetup.manifest'}",
            f"/resource:{target},AgentPackage",
            f"/out:{executable}",
            str(ROOT / "scripts" / "AgentSetup.cs"),
        ], check=True)
        print(f"Setup EXE built: {executable}")


if __name__ == "__main__":
    main()
