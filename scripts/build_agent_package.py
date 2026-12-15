"""Build a Windows lab package with an explicit source and script allowlist."""

import argparse
import base64
import hashlib
import importlib.metadata
import json
import os
import platform
import ssl
import subprocess
import sys
import tkinter
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "app/openguard.ico",
    "app/activity-icons.png",
    "app/tray_page.html",
    "app/webview2/WebView2Loader.dll",
    "app/webview2/LICENSE.txt",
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
STANDALONE_FILES = (
    "scripts/install_standalone.ps1",
)
RUNTIME_EXCLUDED = {"__pycache__", "site-packages", "test", "tests", "idlelib", "ensurepip", "venv", "tkinter.test",
                    "demos", "nmake"}


def write_runtime(package: ZipFile) -> None:
    if (sys.platform, platform.machine().upper()) != ("win32", "AMD64") or "MSC" not in sys.version:
        raise RuntimeError("Build the private runtime with native CPython x64 on Windows.")
    base = Path(sys.base_prefix).resolve()
    dll = f"python{sys.version_info.major}{sys.version_info.minor}"
    for name in ("python.exe", "pythonw.exe", "python3.dll", f"{dll}.dll", "vcruntime140.dll",
                 "vcruntime140_1.dll", "LICENSE.txt"):
        package.write(base / name, f"runtime/{name}")
    for family in ("Lib", "DLLs", "tcl"):
        paths = sorted((base / family).rglob("*"))
        if not paths:
            raise RuntimeError(f"CPython installation lacks {family}; install the Tcl/Tk component.")
        for source in paths:
            relative = source.relative_to(base)
            if source.is_file() and not RUNTIME_EXCLUDED.intersection(relative.parts) and source.suffix != ".pyc":
                if family == "tcl":
                    if source.suffix in {".lib", ".sh"}:
                        continue
                    if source.suffix == ".zip" and source.name.startswith(("libtcl", "libtk")):
                        write_tcl_library(package, source)
                        continue
                    relative = Path("Lib", *relative.parts[1:])
                package.write(source, "runtime/" + relative.as_posix())

    site = Path(sys.prefix) / "Lib" / "site-packages"
    inventory = []
    archived = set()
    for line in (ROOT / "scripts" / "agent-runtime.lock").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        name, expected = line.split("==", 1)
        distribution = importlib.metadata.distribution(name)
        if distribution.version != expected:
            raise RuntimeError(f"{name}: expected {expected}, found {distribution.version}")
        inventory.append(line)
        for entry in distribution.files or ():
            source = Path(str(distribution.locate_file(entry))).resolve()
            if (not source.is_relative_to(site) or not source.is_file()
                    or source.suffix == ".pyc" or "__pycache__" in source.parts):
                continue
            archive_name = source.relative_to(site).as_posix()
            if archive_name not in archived:
                package.write(source, f"runtime/Lib/site-packages/{archive_name}")
                archived.add(archive_name)
    package.write(site / "win32" / "pythonservice.exe", "runtime/pythonservice.exe")
    package.write(site / "pywin32_system32" / ("pywintypes" + dll[6:] + ".dll"),
                  "runtime/pywintypes" + dll[6:] + ".dll")
    package.writestr(f"runtime/{dll}._pth", ".\nLib\nDLLs\nLib/site-packages\n..\nimport site\n")
    runtime_setup = (
        "import os, sys; sys.dont_write_bytecode = True; "
        f"os.environ['TCL_LIBRARY'] = os.path.join(sys.prefix, 'Lib', 'tcl{tkinter.TclVersion}'); "
        f"os.environ['TK_LIBRARY'] = os.path.join(sys.prefix, 'Lib', 'tk{tkinter.TkVersion}')\n"
    )
    package.writestr("runtime/Lib/site-packages/openguard-runtime.pth", runtime_setup)
    package.writestr("runtime/COMPONENTS.txt", "\n".join([f"CPython {platform.python_version()}", *inventory]) + "\n")


def write_tcl_library(package: ZipFile, source: Path) -> None:
    """Place Tcl/Tk 9 scripts in the executable-relative fallback directories."""
    library = "tcl" if source.name.startswith("libtcl") else "tk"
    version = source.stem.removeprefix("lib" + library).rsplit(".", 1)[0]
    with ZipFile(source) as bundled:
        for entry in bundled.infolist():
            path = PurePosixPath(entry.filename)
            if (entry.is_dir() or path.parts[:1] != (library + "_library",)
                    or ".." in path.parts or "\\" in entry.filename):
                continue
            relative = PurePosixPath(*path.parts[1:])
            if not RUNTIME_EXCLUDED.intersection(relative.parts):
                package.writestr(f"runtime/Lib/{library}{version}/{relative}", bundled.read(entry))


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
    parser.add_argument("--standalone", action="store_true", help="Include private CPython and pinned dependencies")
    parser.add_argument("--lab-origin", help="HTTPS origin for an optional prepared VM setup")
    parser.add_argument("--lab-trust", type=Path, help="Directory with server-cert.pem and policy-trust.json")
    parser.add_argument("--guest-name", default="OpenGuardKids")
    parser.add_argument("--lab-child", default="OpenGuardLab")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if bool(args.lab_origin) != bool(args.lab_trust):
        parser.error("--lab-origin and --lab-trust must be used together")
    if args.standalone and args.lab_origin:
        parser.error("The standalone setup uses interactive enrollment.")
    basename = ("OpenGuardKids-Agent-Lab-x64" if args.standalone else
                "OpenGuardKids-Prepared-VM" if args.lab_origin else "OpenGuardKids-Agent-Lab")
    target = args.output_dir.resolve() / f"{basename}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    files = FILES + STANDALONE_FILES if args.standalone else FILES
    sources = sorted((ROOT / "app").rglob("*.py")) + [ROOT / file for file in files]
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
        if args.standalone:
            write_runtime(package)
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
            *(["/define:STANDALONE"] if args.standalone else []),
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
