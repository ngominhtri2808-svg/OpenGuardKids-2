"""Let a phone on the same home network open the lab parent pages for a limited time.

The lab backend listens only on the Hyper-V lab address. This relay passes encrypted
traffic to it unchanged, so it never sees passwords or page contents. It accepts only
devices of the same local network and stops by itself.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import ipaddress
import socket
import ssl
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def home_address() -> str:
    """Return the address of the adapter that has the default route; nothing is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))
        return probe.getsockname()[0]


def fingerprint(certificate: Path) -> str:
    digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(certificate.read_text(encoding="ascii"))).hexdigest().upper()
    return " ".join(digest[i:i + 4] for i in range(0, 64, 4))


async def copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def relay(reader, writer, network, target, seen) -> None:
    peer = writer.get_extra_info("peername")[0]
    if ipaddress.ip_address(peer) not in network:
        writer.close()
        return
    if peer not in seen:
        seen.add(peer)
        print(f"Thiết bị {peer} đã kết nối.", flush=True)
    try:
        up_reader, up_writer = await asyncio.wait_for(asyncio.open_connection(*target), 5)
    except (OSError, TimeoutError):
        print("Máy chủ lab không trả lời. Kiểm tra máy chủ rồi thử lại.", flush=True)
        writer.close()
        return
    await asyncio.gather(copy(reader, up_writer), copy(up_reader, writer))


async def serve(address: str, port: int, target: tuple[str, int], minutes: float) -> None:
    network = ipaddress.ip_network(f"{address}/24", strict=False)
    seen: set[str] = set()
    server = await asyncio.start_server(
        lambda reader, writer: relay(reader, writer, network, target, seen), address, port)
    print(f"\nTrên điện thoại (cùng Wi-Fi), mở:  https://{address}:{port}/\n", flush=True)
    print(f"Tự tắt sau {minutes:g} phút. Nhấn Ctrl+C để tắt ngay.", flush=True)
    try:
        await asyncio.sleep(minutes * 60)
    finally:
        server.close()
        server.close_clients()
    print("Đã hết giờ, cầu nối đã tắt.")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="vm-acceptance-20261211-002500")
    parser.add_argument("--address", type=ipaddress.IPv4Address, help="address of this computer on the home network")
    parser.add_argument("--port", type=int, default=18446)
    parser.add_argument("--target-address", type=ipaddress.IPv4Address, default=ipaddress.IPv4Address("172.30.80.1"))
    parser.add_argument("--target-port", type=int, default=18444)
    parser.add_argument("--minutes", type=float, default=60)
    args = parser.parse_args()
    address = str(args.address or home_address())
    if not ipaddress.ip_address(address).is_private or ipaddress.ip_address(address).is_unspecified:
        parser.error(f"{address} is not a home network address")
    if not 0 < args.minutes <= 240:
        parser.error("minutes must be between 0 and 240")
    print("Mã SHA-256 của chứng chỉ máy chủ (để so với điện thoại nếu cần):")
    print(" ", fingerprint(ROOT / ".local-certs" / args.profile / "server-cert.pem"))
    try:
        asyncio.run(serve(address, args.port, (str(args.target_address), args.target_port), args.minutes))
    except KeyboardInterrupt:
        print("Đã tắt cầu nối.")
    except OSError as exc:
        raise SystemExit(f"Không mở được cổng {args.port} trên {address}: {exc.strerror}") from None


if __name__ == "__main__":
    main()
