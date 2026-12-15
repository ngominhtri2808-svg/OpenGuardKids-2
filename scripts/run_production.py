"""Run the OpenGuard Kids server for real use, behind an HTTPS reverse proxy.

Works on Linux and Windows. The lab scripts and their profiles are not touched.

  python scripts/run_production.py init --state-dir /var/lib/openguard
  python scripts/run_production.py run  --state-dir /var/lib/openguard \\
      --public-origin https://kids.example.com --certificate /var/lib/openguard/server-cert.pem

  python scripts/run_production.py invite  --state-dir /var/lib/openguard --public-origin https://kids.example.com
  python scripts/run_production.py backup  --state-dir /var/lib/openguard
  python scripts/run_production.py restore --state-dir /var/lib/openguard --backup FILE [--check]

The state folder holds the keys and the database. Losing the keys makes the database and all
backups unreadable and forces every computer to be paired again, so keep a separate copy of them.
While the server runs, it saves an encrypted backup every 24 hours and keeps the last 14.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import stat
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from app.database import create_store  # noqa: E402
from app.deployment import public_host  # noqa: E402
from app.models import SignupInvite  # noqa: E402
from app.security.data_cipher import DataCipher  # noqa: E402
from app.services.installer_download import STANDALONE_FILE_ENV, STANDALONE_MARK  # noqa: E402
from app.services.server_backup import BackupError, backup_is_due, create_backup, read_backup, restore_backup  # noqa: E402
from app.services.signup_invites import INVITE_DAYS, create_invite  # noqa: E402

KEYS_NAME, TRUST_NAME, DATABASE_NAME = "server-keys.json", "policy-trust.json", "openguard.sqlite3"
BACKUPS_NAME = "backups"
INSTALLER_PATH = Path("installer") / "OpenGuardKids-Agent-Lab-x64-Setup.exe"
BACKUP_CHECK_SECONDS = 15 * 60
KEY_NAMES = (
    "OPENGUARD_DATA_KEY_B64", "OPENGUARD_DATA_KEY_ID", "OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64",
    "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64", "OPENGUARD_POLICY_SIGNING_KEY_ID",
)


def _state_folder(text: str) -> Path:
    folder = Path(text).expanduser().resolve()
    if folder == ROOT or ROOT in folder.parents:
        raise argparse.ArgumentTypeError("choose a folder outside the source code")
    return folder


def _public_trust(keys: dict[str, str]) -> dict[str, str]:
    signer = Ed25519PrivateKey.from_private_bytes(
        base64.b64decode(keys["OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"], validate=True))
    return {
        "key_id": keys["OPENGUARD_POLICY_SIGNING_KEY_ID"],
        "public_key_b64": base64.b64encode(signer.public_key().public_bytes_raw()).decode("ascii"),
    }


def initialize(folder: Path) -> None:
    """Create new keys once; never replace existing ones."""
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in (KEYS_NAME, TRUST_NAME, DATABASE_NAME):
        if (folder / name).exists():
            raise SystemExit(f"{folder / name} already exists; nothing was changed")
    key_id = f"server-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(4)}"
    keys = {
        "OPENGUARD_DATA_KEY_B64": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        "OPENGUARD_DATA_KEY_ID": key_id,
        "OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64": base64.b64encode(secrets.token_bytes(32)).decode("ascii"),
        "OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64": base64.b64encode(
            Ed25519PrivateKey.generate().private_bytes_raw()).decode("ascii"),
        "OPENGUARD_POLICY_SIGNING_KEY_ID": key_id,
    }
    descriptor = os.open(folder / KEYS_NAME, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump(keys, output, indent=2)
        output.flush()
        os.fsync(output.fileno())
    (folder / TRUST_NAME).write_text(json.dumps(_public_trust(keys), indent=2) + "\n", encoding="utf-8")
    print(f"Created {KEYS_NAME} and {TRUST_NAME} in {folder}. Keep a copy of both files somewhere safe, away from the backups.")
    if os.name == "nt":
        print("On Windows, limit this folder to the account that runs the server.")


def load_keys(folder: Path) -> dict[str, str]:
    """Read the keys; refuse a file other accounts can read or one that does not match its public half."""
    path = folder / KEYS_NAME
    try:
        if os.name != "nt" and stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise SystemExit(f"Other accounts can read {path}. Run: chmod 600 {path}")
        keys = json.loads(path.read_text(encoding="utf-8"))
        trust = json.loads((folder / TRUST_NAME).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing {exc.filename}; run init first or restore the backup") from None
    except ValueError:
        raise SystemExit(f"{path} or {TRUST_NAME} is not valid JSON; restore the backup") from None
    if not isinstance(keys, dict) or set(keys) != set(KEY_NAMES) or not all(isinstance(v, str) and v for v in keys.values()):
        raise SystemExit(f"{path} does not contain the expected keys; restore the backup")
    if _public_trust(keys) != trust:
        raise SystemExit(f"{TRUST_NAME} does not belong to {KEYS_NAME}; restore the backup")
    return keys


def check_certificate(path: Path, host: str) -> None:
    """The install page shows this certificate, so it must be the one the proxy serves for the address."""
    try:
        certificate = x509.load_pem_x509_certificates(path.read_bytes())[0]
        names = certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except (OSError, ValueError, x509.ExtensionNotFound) as exc:
        raise SystemExit(f"Cannot read the certificate {path} ({type(exc).__name__})") from None
    name = host.partition(":")[0]
    allowed = {item.lower() for item in names.get_values_for_type(x509.DNSName)}
    allowed |= {str(item) for item in names.get_values_for_type(x509.IPAddress)}
    if name not in allowed and f"*.{name.partition('.')[2]}" not in allowed:
        raise SystemExit(f"The certificate {path} is not for {name}")
    if certificate.not_valid_after_utc <= datetime.now(timezone.utc):
        raise SystemExit(f"The certificate {path} has expired")


def check_installer(path: Path) -> None:
    """The install page must never offer the Hyper-V installer, which stops on a real computer."""
    if not path.is_file():
        print(f"Warning: there is no installer at {path}, so the install page offers no download.", file=sys.stderr)
    elif STANDALONE_MARK not in path.read_bytes():
        raise SystemExit(f"{path} is not the x64 installer made by scripts/build-installer.ps1")


def settings(folder: Path, origin: str, certificate: Path) -> dict[str, str]:
    """Environment of the server process."""
    try:
        host = public_host(origin)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    check_certificate(certificate, host)
    return load_keys(folder) | {
        "OGK_ENVIRONMENT": "production",
        "OGK_PUBLIC_ORIGIN": f"https://{host}",
        "OPENGUARD_DB_PATH": str(folder / DATABASE_NAME),
        "OPENGUARD_TLS_CERT_FILE": str(certificate.resolve()),
    }


def back_up_daily(folder: Path, backup_folder: Path, cipher: DataCipher) -> None:
    """Background thread of the server: one backup a day, retried until it works."""
    pause = threading.Event()
    while True:
        try:
            if (folder / DATABASE_NAME).is_file() and backup_is_due(backup_folder):
                print(f"Backup saved: {create_backup(folder / DATABASE_NAME, backup_folder, cipher).name}", flush=True)
        except Exception as exc:  # the server must keep running
            print(f"WARNING: the backup failed ({type(exc).__name__}: {exc}); trying again in 15 minutes",
                  file=sys.stderr, flush=True)
        pause.wait(BACKUP_CHECK_SECONDS)


def restore(folder: Path, backup: Path, *, check_only: bool) -> None:
    keys = load_keys(folder)
    cipher = DataCipher.from_environment(keys)
    if check_only:
        read_backup(backup, cipher)
        print(f"{backup.name} is complete and can be restored with these keys. Nothing was changed.")
        return
    signer = Ed25519PrivateKey.from_private_bytes(base64.b64decode(keys["OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64"]))
    kept = restore_backup(backup, folder / DATABASE_NAME, cipher, signer, keys["OPENGUARD_POLICY_SIGNING_KEY_ID"])
    print(f"Restored {backup.name}. Start the server; parents must sign in again.")
    if kept is not None:
        print(f"The previous database is kept as {kept}. Delete it when you no longer need it.")


def invite(folder: Path, origin: str, days: int, *, cancel_all: bool) -> None:
    try:
        host = public_host(origin)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    load_keys(folder)
    engine, sessions = create_store(folder / DATABASE_NAME)
    try:
        with sessions() as session:
            if cancel_all:
                count = session.query(SignupInvite).delete()
                session.commit()
                print(f"Cancelled {count} unused invitation(s).")
                return
            code = create_invite(session, days=days)
            session.commit()
    finally:
        engine.dispose()
    print(f"Send this link to one parent. It works once, for {days} day(s), and is not shown again:")
    print(f"https://{host}/auth/register#invite/{code}")


def serve(port: int) -> None:
    import uvicorn

    # Only the reverse proxy on this machine can connect, and only its X-Forwarded-* headers count.
    # One process: request limits and command delivery are kept in memory.
    # No access log: it would keep visitors' addresses in plain text.
    uvicorn.run(
        "app.main:app", host="127.0.0.1", port=port, workers=1, log_level="info", access_log=False,
        proxy_headers=True, forwarded_allow_ips="127.0.0.1", server_header=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("init", "create the keys once"), ("run", "start the server"),
                       ("invite", "make a one-time sign-up link"), ("backup", "save a backup now"),
                       ("restore", "put a backup in place; stop the server first")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--state-dir", type=_state_folder, required=True)
        if name in {"run", "backup"}:
            command.add_argument("--backup-dir", type=_state_folder, help="default: backups inside the state folder")
        if name == "restore":
            command.add_argument("--backup", type=Path, required=True, help="the .ogkbackup file")
            command.add_argument("--check", action="store_true", help="only test the file, change nothing")
        if name == "invite":
            command.add_argument("--public-origin", required=True, help="for example https://kids.example.com")
            command.add_argument("--days", type=int, choices=range(1, 31), metavar="1-30", default=INVITE_DAYS)
            command.add_argument("--cancel-all", action="store_true", help="cancel every unused invitation instead")
        if name == "run":
            command.add_argument("--public-origin", required=True, help="for example https://kids.example.com")
            command.add_argument("--certificate", type=Path, required=True,
                                 help="public certificate (full chain) that the proxy serves")
            command.add_argument("--port", type=int, default=8000, help="loopback port for the proxy")
            command.add_argument("--installer", type=Path, help=f"default: {INSTALLER_PATH.as_posix()} in the state folder")
            command.add_argument("--open-sign-up", action="store_true", help="let anyone sign up without an invitation")
    args = parser.parse_args()
    if args.command == "init":
        initialize(args.state_dir)
        return
    if args.command == "invite":
        invite(args.state_dir, args.public_origin, args.days, cancel_all=args.cancel_all)
        return
    try:
        if args.command == "restore":
            restore(args.state_dir, args.backup, check_only=args.check)
            return
        backup_folder = args.backup_dir or args.state_dir / BACKUPS_NAME
        if args.command == "backup":
            cipher = DataCipher.from_environment(load_keys(args.state_dir))
            print(f"Backup saved: {create_backup(args.state_dir / DATABASE_NAME, backup_folder, cipher)}")
            return
    except BackupError as exc:
        raise SystemExit(str(exc)) from None
    os.environ.update(settings(args.state_dir, args.public_origin, args.certificate))
    os.environ["OGK_MAIL_ORIGIN"] = os.environ["OGK_PUBLIC_ORIGIN"]
    installer = (args.installer or args.state_dir / INSTALLER_PATH).resolve()
    check_installer(installer)
    os.environ[STANDALONE_FILE_ENV] = str(installer)
    os.environ["OGK_SIGNUP"] = "open" if args.open_sign_up else "invite"
    if not (os.environ.get("OGK_SMTP_HOST") and os.environ.get("OGK_SMTP_FROM")):
        print("Warning: email is not configured, so new parents cannot sign up and passwords cannot be reset.",
              file=sys.stderr)
    threading.Thread(target=back_up_daily, args=(args.state_dir, backup_folder, DataCipher.from_environment()),
                     name="openguard-backup", daemon=True).start()
    serve(args.port)


if __name__ == "__main__":
    main()
