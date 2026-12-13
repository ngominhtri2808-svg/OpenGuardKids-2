"""Run the local FastAPI app with TLS 1.2 or newer."""

from __future__ import annotations

import argparse
import os
import ssl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn  # noqa: E402

from app.security.tls import create_server_context  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cert", required=True, help="PEM server certificate path")
    parser.add_argument("--key", required=True, help="PEM private key path")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: loopback only)")
    parser.add_argument("--port", type=int, default=8443)
    args = parser.parse_args()

    context = create_server_context(args.cert, args.key)
    # The install guide shows this certificate's code and puts the public part in the download.
    os.environ["OPENGUARD_TLS_CERT_FILE"] = str(Path(args.cert).resolve())
    config = uvicorn.Config(
        "app.main:app",
        host=args.host,
        port=args.port,
        log_level="info",
        ssl_context_factory=lambda _config, _default_factory: context,
    )
    uvicorn.Server(config).run()


if __name__ == "__main__":
    main()
