"""Check the prepared setup payload on Windows PowerShell 5.1 without installing it."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import ssl
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from check_prepared_upgrade import DeviceEnrollment, check_target
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from verify_task018_certificate_pin import create_certificate

from app.security.tls import public_key_sha256_pin


ROOT = Path(__file__).resolve().parents[1]
SHELL_CHECK = r"""
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -ne 5) { throw 'Expected Windows PowerShell 5.1.' }
foreach ($file in (Get-ChildItem -LiteralPath $env:OGK_SETUP_CHECK -Recurse -Filter '*.ps1')) {
    $tokens = $null
    $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors) | Out-Null
    if ($errors) { throw ($errors | Out-String) }
}
$installer = Join-Path $env:OGK_SETUP_CHECK 'scripts\install_agent.ps1'
$tokens = $null
$errors = $null
$parsed = [System.Management.Automation.Language.Parser]::ParseFile($installer, [ref]$tokens, [ref]$errors)
$probe = $parsed.Find({
    param($node)
    $node -is [System.Management.Automation.Language.CommandAst] -and
        $node.Extent.Text.StartsWith('& $basePython -c ')
}, $true)
if (-not $probe) { throw 'Python installer probe was not found.' }
$basePython = $env:OGK_SETUP_PYTHON
& ([scriptblock]::Create($probe.Extent.Text))
if ($LASTEXITCODE -ne 0) { throw "The packaged Python check exited with $LASTEXITCODE." }
'PASS: packaged scripts parse and the native Python probe runs through Windows PowerShell 5.1.'

$swap = $parsed.Find({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Update-PreparedApp'
}, $true)
if (-not $swap) { throw 'Prepared upgrade function not found.' }
. ([scriptblock]::Create($swap.Extent.Text))
function Get-Service { param([string]$Name) [pscustomobject]@{ Status = 'Stopped' } }
$source = Join-Path $env:OGK_SETUP_CHECK 'swap-source'
$target = Join-Path $env:OGK_SETUP_CHECK 'swap-target'
New-Item -ItemType Directory -Path (Join-Path $source 'app'), (Join-Path $target 'app') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $source 'app\revision.txt') -Value 'new'
Set-Content -LiteralPath (Join-Path $target 'app\revision.txt') -Value 'old'
$backup = Update-PreparedApp -PackageRoot $source -InstallRoot $target -ServiceName 'Synthetic'
if ((Get-Content (Join-Path $target 'app\revision.txt')) -ne 'new' -or
    (Get-Content (Join-Path $target "$backup\revision.txt")) -ne 'old') { throw 'Prepared upgrade did not preserve the original code.' }

function Rename-Item {
    param([string]$LiteralPath, [string]$NewName)
    if ($NewName -eq 'app' -and (Split-Path $LiteralPath -Leaf) -like 'app-pending-*') {
        throw 'Synthetic replacement failure.'
    }
    Microsoft.PowerShell.Management\Rename-Item -LiteralPath $LiteralPath -NewName $NewName
}
Set-Content -LiteralPath (Join-Path $source 'app\revision.txt') -Value 'uncommitted'
try {
    Update-PreparedApp -PackageRoot $source -InstallRoot $target -ServiceName 'Synthetic'
    throw 'The synthetic replacement failure was missed.'
} catch {
    if ($_.Exception.Message -ne 'Synthetic replacement failure.') { throw }
}
if ((Get-Content (Join-Path $target 'app\revision.txt')) -ne 'new') { throw 'Prepared upgrade did not restore the previous code.' }
'PASS: prepared upgrade preserves the previous code and rolls back a failed replacement.'
"""


def check_upgrade_targets(folder: Path) -> None:
    enrollment = DeviceEnrollment(folder)
    certificate, _ = create_certificate(folder, "upgrade")
    enrollment.ca_file.write_bytes(certificate.read_bytes())
    pin = hashlib.sha256(ssl.PEM_cert_to_DER_cert(certificate.read_text())).hexdigest()
    origin = "https://127.0.0.1:18444"
    key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    trust = {"key_id": "upgrade-test", "public_key_b64": base64.b64encode(key).decode("ascii")}
    incoming_trust = folder / "incoming-trust.json"
    enrollment.trust_file.write_text(json.dumps(trust), encoding="utf-8")
    incoming_trust.write_text(json.dumps(trust, indent=2), encoding="utf-8")
    state = {"base_url": origin, "certificate_pin": pin}
    enrollment.write(state)
    check_target(enrollment, origin + "/", pin.upper(), incoming_trust, certificate)
    # A new pairing stores the key of that certificate; the package still names the certificate.
    enrollment.write(state | {"certificate_pin": public_key_sha256_pin(ssl.PEM_cert_to_DER_cert(certificate.read_text()))})
    check_target(enrollment, origin, pin, incoming_trust, certificate)
    stranger, _ = create_certificate(folder, "stranger")
    try:
        check_target(enrollment, origin, hashlib.sha256(ssl.PEM_cert_to_DER_cert(stranger.read_text())).hexdigest(),
                     incoming_trust, stranger)
    except ValueError as exc:
        assert "Server origin or certificate pin" in str(exc)
    else:
        raise AssertionError("Upgrade accepted a server with another key")
    enrollment.write(state)
    for wrong_origin, wrong_pin in (("https://127.0.0.1:18443", pin), (origin, "0" * 64)):
        try:
            check_target(enrollment, wrong_origin, wrong_pin, incoming_trust, certificate)
        except ValueError as exc:
            assert "Server origin or certificate pin" in str(exc)
        else:
            raise AssertionError("Upgrade accepted a different lab endpoint")
    other_certificate, _ = create_certificate(folder, "other-upgrade")
    try:
        check_target(enrollment, origin, pin, incoming_trust, other_certificate)
    except ValueError as exc:
        assert "Certificate file" in str(exc)
    else:
        raise AssertionError("Upgrade accepted a different TLS certificate")
    incoming_trust.write_text(json.dumps(trust | {"key_id": "wrong-key"}), encoding="utf-8")
    try:
        check_target(enrollment, origin, pin, incoming_trust, certificate)
    except ValueError as exc:
        assert "Policy verification key" in str(exc)
    else:
        raise AssertionError("Upgrade accepted a different policy verifier")
    assert enrollment.read() == state
    incoming_trust.write_text(json.dumps(trust), encoding="utf-8")
    enrollment.write(state | {"pending_deletion_id": "synthetic"})
    try:
        check_target(enrollment, origin, pin, incoming_trust, certificate)
    except ValueError as exc:
        assert "data deletion is in progress" in str(exc)
    else:
        raise AssertionError("Upgrade accepted an enrollment pending deletion")
    print("Prepared upgrade preserves matched DPAPI enrollment and rejects mismatched trust: PASS")


def build_package(folder: Path) -> Path:
    """Build a package from the current code with a synthetic certificate and policy key."""
    trust = folder / "trust"
    trust.mkdir()
    create_certificate(trust, "server")  # writes server-cert.pem
    key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    (trust / "policy-trust.json").write_text(json.dumps({
        "key_id": "synthetic", "public_key_b64": base64.b64encode(key).decode("ascii")}), encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "scripts/build_agent_package.py"), "--lab-origin", "https://127.0.0.1:18444",
                    "--lab-trust", str(trust), "--output-dir", str(folder)], check=True, stdout=subprocess.DEVNULL)
    return folder / "OpenGuardKids-Prepared-VM.zip"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, nargs="?",
                        help="Prepared ZIP; defaults to the latest one under dist/, or a temporary build if there is none")
    package = parser.parse_args().package
    if package is None:
        built = sorted((ROOT / "dist").rglob("OpenGuardKids-Prepared-VM.zip"), key=lambda item: item.stat().st_mtime)
        if built:
            package = built[-1]
            print(f"Checking latest prepared package: {package.relative_to(ROOT)}")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with tempfile.TemporaryDirectory(prefix="ogk-prepared-check-") as folder, \
            tempfile.TemporaryDirectory(prefix="ogk-prepared-build-") as build_folder:
        if package is None:
            package = build_package(Path(build_folder))
            print("Checking a temporary package built from the current code")
        with ZipFile(package) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Prepared archive failed its checksum")
            for name in archive.namelist():
                if name.endswith(".ps1"):
                    archive.extract(name, folder)
        env = {**os.environ, "OGK_SETUP_CHECK": folder, "OGK_SETUP_PYTHON": sys.executable}
        try:
            import tkinter  # noqa: F401
        except ImportError:
            # Some CI Python packages omit Tk. Isolate argument handling from that dependency.
            Path(folder, "tkinter.py").touch()
            env["PYTHONPATH"] = folder
            print("Using a Tk stub for the shell argument check only.", flush=True)
        subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-Command", SHELL_CHECK], env=env, check=True)
        check_upgrade_targets(Path(folder))


if __name__ == "__main__":
    main()
