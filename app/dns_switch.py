"""Point Windows at the local DNS filter while the child uses the machine.

The switch only follows what the service sees: it is on once the visible tray
reports, and off when the child signs out, the service stops or Windows shuts down.
``lab_dns.ps1`` turns it on, keeps the backup and refuses to run outside the lab
guest. ``restore_quickly`` undoes exactly that change without starting PowerShell,
which is too slow while Windows starts or shuts down.
"""

from __future__ import annotations

import ctypes
import ipaddress
import json
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


AUTO_UPSTREAM = "auto"
LOOPBACK_DNS = "127.0.0.1"
BACKUP_NAME = "dns-ipv4-backup.json"
LOCK_NAME = "dns-ipv4.lock"
CHECK_SECONDS = 5.0
RETRY_SECONDS = 30.0
_INTERFACES = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"


@dataclass(frozen=True)
class NetworkDns:
    """IPv4 DNS of the adapter that carries the default route."""

    index: int
    guid: str
    static: tuple[str, ...]
    dhcp: tuple[str, ...]


def _servers(value: object) -> tuple[str, ...]:
    return tuple(str(value or "").replace(",", " ").split())


def usable_upstream(candidates: tuple[str, ...]) -> str | None:
    for candidate in candidates:
        try:
            address = ipaddress.IPv4Address(candidate)
        except ValueError:
            continue
        if not (address.is_loopback or address.is_unspecified or address.is_multicast or address.is_reserved):
            return str(address)
    return None


def current_network() -> NetworkDns | None:
    """Read the active adapter without sending a packet; None while offline."""
    if sys.platform != "win32":
        return None
    import winreg

    iphlpapi = ctypes.WinDLL("iphlpapi")
    index = ctypes.c_ulong()
    luid = ctypes.c_uint64()
    guid = (ctypes.c_ubyte * 16)()
    # A routing lookup for a documentation address picks the default route.
    destination = int.from_bytes(ipaddress.IPv4Address("203.0.113.1").packed, "little")
    if (
        iphlpapi.GetBestInterface(ctypes.c_ulong(destination), ctypes.byref(index))
        or iphlpapi.ConvertInterfaceIndexToLuid(index, ctypes.byref(luid))
        or iphlpapi.ConvertInterfaceLuidToGuid(ctypes.byref(luid), ctypes.byref(guid))
    ):
        return None
    name = str(uuid.UUID(bytes_le=bytes(guid)))
    values: dict[str, object] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{_INTERFACES}\{{{name}}}") as key:
            for value in ("NameServer", "DhcpNameServer"):
                try:
                    values[value] = winreg.QueryValueEx(key, value)[0]
                except FileNotFoundError:
                    pass
    except FileNotFoundError:
        return None
    return NetworkDns(index.value, name, _servers(values.get("NameServer")), _servers(values.get("DhcpNameServer")))


def _static_servers(guid: str) -> tuple[str, ...]:
    import winreg

    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{_INTERFACES}\{{{guid}}}") as key:
        try:
            return _servers(winreg.QueryValueEx(key, "NameServer")[0])
        except FileNotFoundError:
            return ()


class _Guid(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]


class _DnsInterfaceSettings(ctypes.Structure):
    """DNS_INTERFACE_SETTINGS, version 1."""

    _fields_ = [
        ("version", ctypes.c_ulong), ("flags", ctypes.c_uint64), ("domain", ctypes.c_wchar_p),
        ("name_server", ctypes.c_wchar_p), ("search_list", ctypes.c_wchar_p),
        ("registration_enabled", ctypes.c_ulong), ("register_adapter_name", ctypes.c_ulong),
        ("enable_llmnr", ctypes.c_ulong), ("query_adapter_name", ctypes.c_ulong),
        ("profile_name_server", ctypes.c_wchar_p),
    ]


def _write_servers(guid: str, servers: tuple[str, ...]) -> None:
    """Set the static IPv4 DNS of one adapter; no server means the DHCP ones."""
    write = ctypes.WinDLL("iphlpapi").SetInterfaceDnsSettings
    write.argtypes = [_Guid, ctypes.POINTER(_DnsInterfaceSettings)]
    write.restype = ctypes.c_ulong
    name_server_flag = 0x2
    settings = _DnsInterfaceSettings(version=1, flags=name_server_flag, name_server=",".join(servers))
    error = write(_Guid((ctypes.c_ubyte * 16)(*uuid.UUID(guid).bytes_le)), ctypes.byref(settings))
    if error:
        raise OSError(error, "SetInterfaceDnsSettings failed")
    ctypes.WinDLL("dnsapi").DnsFlushResolverCache()


@contextmanager
def _script_lock(path: Path) -> Iterator[None]:
    """Hold the same exclusive file lock as ``lab_dns.ps1``."""
    import pywintypes
    import win32con
    import win32file

    try:
        handle = win32file.CreateFile(
            str(path), win32con.GENERIC_READ | win32con.GENERIC_WRITE, 0, None, win32con.OPEN_ALWAYS, 0, None,
        )
    except pywintypes.error as exc:
        raise OSError("another DNS operation is in progress") from exc
    try:
        yield
    finally:
        handle.Close()


def restore_quickly(
    data_root: Path,
    *,
    read: Callable[[str], tuple[str, ...]] = _static_servers,
    write: Callable[[str, tuple[str, ...]], None] = _write_servers,
) -> bool:
    """Undo our own loopback setting; False leaves any other situation to ``lab_dns.ps1``."""
    backup = data_root / BACKUP_NAME
    if not backup.is_file():
        return False
    try:
        with _script_lock(data_root / LOCK_NAME):
            saved = json.loads(backup.read_text(encoding="utf-8-sig"))
            if str(saved["Guest"]).casefold() != socket.gethostname().casefold():
                return False
            guid = str(uuid.UUID(str(saved["InterfaceGuid"])))
            if saved["Source"] == "automatic":
                servers: tuple[str, ...] = ()
            elif saved["Source"] == "static" and saved["Servers"]:
                servers = tuple(str(ipaddress.IPv4Address(server)) for server in saved["Servers"])
            else:
                return False
            if read(guid) != (LOOPBACK_DNS,):
                return False
            write(guid, servers)
            if read(guid) != servers:
                return False
            backup.unlink()
            return True
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


class DnsSwitch:
    """Keep Windows DNS and the proxy upstream in step with the network."""

    def __init__(
        self,
        data_root: Path,
        *,
        use_upstream: Callable[[str], None],
        run_script: Callable[..., None],
        log: Callable[[str], None],
        probe: Callable[[], NetworkDns | None] = current_network,
    ) -> None:
        self.backup = data_root / BACKUP_NAME
        self._use_upstream = use_upstream
        self._run_script = run_script
        self._log = log
        self._probe = probe
        self._upstream: str | None = None
        self._next_check = 0.0
        self._last_message = ""

    def _report(self, message: str) -> None:
        if message != self._last_message:
            self._last_message = message
            self._log(message)

    def _saved(self) -> dict[str, object] | None:
        try:
            saved = json.loads(self.backup.read_text(encoding="utf-8-sig"))
            return saved if isinstance(saved, dict) else None
        except (OSError, ValueError):
            return None

    def start(self) -> None:
        """Learn the network resolver before the first check, without changing Windows."""
        try:
            self._follow(self._probe())
        except (OSError, ValueError) as exc:
            self._report(f"Windows DNS switch requires attention ({type(exc).__name__})")

    def update(self, *, filtering: bool) -> None:
        """Call often; it checks every few seconds and waits longer after a failure."""
        now = time.monotonic()
        if now < self._next_check:
            return
        self._next_check = now + CHECK_SECONDS
        try:
            self._update(filtering)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self._next_check = now + RETRY_SECONDS
            self._report(f"Windows DNS switch requires attention ({type(exc).__name__})")

    def _follow(self, network: NetworkDns | None) -> bool:
        """Update the proxy upstream; return whether Windows already uses the filter here."""
        saved = self._saved()
        ours = saved is not None and network is not None and str(saved.get("InterfaceGuid", "")).lower() == network.guid
        on = ours and network.static == (LOOPBACK_DNS,)
        if network is not None:
            candidates = network.static
            if on and saved["Source"] == "static":
                candidates = tuple(str(server) for server in saved["Servers"])
            elif on or not candidates:
                candidates = network.dhcp
            upstream = usable_upstream(candidates)
            if upstream is not None and upstream != self._upstream:
                self._use_upstream(upstream)
                self._upstream = upstream
        return on

    def _update(self, filtering: bool) -> None:
        network = self._probe()
        on = self._follow(network)
        if not filtering:
            if self.backup.is_file():
                self._run_script("Restore")
                self._report("Web filter off: the original Windows DNS is back")
            return
        if network is None or on:
            return
        if usable_upstream(network.static or network.dhcp) is None:
            self._report("Web filter waiting: the current network provides no IPv4 DNS resolver")
            return
        self._run_script("Apply", network.index)
        self._report("Web filter on: Windows uses the local DNS resolver")
