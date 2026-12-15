"""Verify that the web filter switches Windows DNS on and off, with synthetic adapters only.

Every Windows DNS command is replaced by a PowerShell function, so this never
changes the DNS settings of the computer that runs it.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import winreg
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import dns_switch  # noqa: E402
from app.dns_filter import LocalDnsFilteringProxy  # noqa: E402
from app.dns_switch import BACKUP_NAME, DnsSwitch, NetworkDns  # noqa: E402
from app.schemas.domains import DomainFilterPolicy  # noqa: E402

GUID_A = "11111111-1111-4111-8111-111111111111"
GUID_B = "22222222-2222-4222-8222-222222222222"

HARNESS = r"""
$ErrorActionPreference = 'Stop'
$script:A = @{ ifIndex = 7; Name = 'Synthetic A'; InterfaceGuid = '{11111111-1111-4111-8111-111111111111}' }
$script:B = @{ ifIndex = 9; Name = 'Synthetic B'; InterfaceGuid = '{22222222-2222-4222-8222-222222222222}' }
$script:Static = @{ 7 = ''; 9 = '' }
$script:Static6 = @{ 7 = ''; 9 = '' }
$script:Has6 = $true
$script:Fail6 = $false
$script:Dhcp = @{ 7 = '192.0.2.1'; 9 = '198.51.100.1' }
$script:FailReset = $false
function Get-NetAdapter { param($InterfaceIndex)
    $all = @([pscustomobject]$script:A, [pscustomobject]$script:B)
    if ($InterfaceIndex) { $all | Where-Object ifIndex -eq $InterfaceIndex } else { $all } }
function Get-ItemProperty { param($LiteralPath)
    $index = if ($LiteralPath -like '*11111111*') { 7 } elseif ($LiteralPath -like '*22222222*') { 9 } else { throw "unexpected $LiteralPath" }
    [pscustomobject]@{ NameServer = if ($LiteralPath -like '*\Tcpip6\*') { $script:Static6[$index] } else { $script:Static[$index] } } }
function Get-DnsClientServerAddress { param($InterfaceIndex, $AddressFamily)
    $index = [int]$InterfaceIndex
    if ($AddressFamily -eq 'IPv6') {
        $value = if ($script:Static6[$index]) { $script:Static6[$index] } else { '2001:db8::53' }
        return [pscustomobject]@{ InterfaceIndex = $index; Family = 6; ServerAddresses = @($value -split ',') } }
    $value = if ($script:Static[$index]) { $script:Static[$index] } else { $script:Dhcp[$index] }
    [pscustomobject]@{ InterfaceIndex = $index; Family = 4; ServerAddresses = @($value -split ',') } }
function Set-DnsClientServerAddress { param($InputObject, [string[]]$ServerAddresses, [switch]$ResetServerAddresses, $Confirm)
    $index = [int]$InputObject.InterfaceIndex
    # The strictest reading of the cmdlet: a reset clears both families.
    if ($ResetServerAddresses) { $script:Static[$index] = ''; $script:Static6[$index] = ''; if ($script:FailReset) { throw 'interrupted' } }
    elseif ($InputObject.Family -eq 6) { if ($script:Fail6) { throw 'no IPv6' }; $script:Static6[$index] = $ServerAddresses -join ',' }
    else { $script:Static[$index] = $ServerAddresses -join ',' } }
function Clear-DnsClientCache { }
function Get-CimInstance { [pscustomobject]@{ State = 'Running'; ProcessId = 42 } }
function Get-NetUDPEndpoint { param($LocalAddress) if ($LocalAddress -eq '::1' -and -not $script:Has6) { return }; [pscustomobject]@{ OwningProcess = 42 } }
function Get-NetTCPConnection { param($LocalAddress) if ($LocalAddress -eq '::1' -and -not $script:Has6) { return }; [pscustomobject]@{ OwningProcess = 42 } }

$source = Get-Content -LiteralPath $env:OGK_DNS_SCRIPT -Raw
$guardStart = $source.IndexOf('$principal = ')
$guardEnd = $source.IndexOf('$machine = ')
if ($guardStart -lt 0 -or $guardEnd -le $guardStart) { throw 'Guard not found.' }
if ($source.Substring($guardStart, $guardEnd - $guardStart) -notmatch "Virtual Machine") { throw 'The VM guard is missing.' }
$source = $source.Remove($guardStart, $guardEnd - $guardStart)
$rootLine = "`$root = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'OpenGuardKids'"
if (-not $source.Contains($rootLine)) { throw 'Data folder line not found.' }
$source = $source.Replace($rootLine, '$root = $env:OGK_DNS_ROOT')
if (($source -split 'HKLM:\\SOFTWARE\\Policies').Count -ne 6) { throw 'Browser policy paths not found.' }
$source = $source.Replace('HKLM:\SOFTWARE\Policies', "$env:OGK_POLICY_KEY\Policies")
foreach ($name in 'Set-DnsClientServerAddress', 'Get-DnsClientServerAddress', 'Clear-DnsClientCache', 'Get-NetAdapter', 'Get-ItemProperty') {
    if ((Get-Command $name).CommandType -ne 'Function') { throw "$name is not synthetic." }
}
$script:Dns = [scriptblock]::Create($source)
$backup = Join-Path $env:OGK_DNS_ROOT 'dns-ipv4-backup.json'
function On([int]$Index) { & $script:Dns -Mode Apply -ExpectedGuestName ([Environment]::MachineName) -InterfaceIndex $Index }
function Off { & $script:Dns -Mode Restore }
function Check([bool]$Condition, [string]$Text) { if (-not $Condition) { throw "FAILED: $Text" } }

On 7
Check ($script:Static[7] -eq '127.0.0.1' -and (Test-Path $backup)) 'automatic DNS switches to loopback'
On 7
Check ($script:Static[7] -eq '127.0.0.1') 'a second Apply changes nothing'
$script:Dhcp[7] = '192.0.2.99'
Off
Check ($script:Static[7] -eq '' -and -not (Test-Path $backup)) 'automatic DNS returns after the DHCP address changed'
Off

$script:Static[7] = '192.0.2.10,192.0.2.11'
On 7; Off
Check ($script:Static[7] -eq '192.0.2.10,192.0.2.11') 'both static servers return in order'
$script:Static[7] = ''

On 7; On 9
Check ($script:Static[7] -eq '' -and $script:Static[9] -eq '127.0.0.1') 'a network change moves the filter to the new adapter'
Off
Check ($script:Static[9] -eq '') 'the new adapter returns'

On 7
$script:FailReset = $true
try { Off; throw 'missed' } catch { Check ($_.Exception.Message -eq 'interrupted') 'synthetic interruption' }
$script:FailReset = $false
Check (Test-Path $backup) 'an interrupted restore keeps its backup'
Off
Check ($script:Static[7] -eq '' -and -not (Test-Path $backup)) 'the next restore finishes the interrupted one'

On 7
$script:Static[7] = '203.0.113.53'
foreach ($action in { Off }, { On 7 }) {
    try { & $action; throw 'missed' } catch { Check ($_.Exception.Message -like '*changed after backup*') 'an administrator change is kept' }
}
Check ($script:Static[7] -eq '203.0.113.53') 'the administrator DNS stays'
$script:Static[7] = '127.0.0.1'
Off

# IPv6
On 7
Check ($script:Static6[7] -eq '::1') 'the IPv6 resolver of the network is replaced as well'
Off
Check ($script:Static[7] -eq '' -and $script:Static6[7] -eq '') 'both families return'
$script:Static6[7] = '2001:db8::a,2001:db8::b'
On 7; Off
Check ($script:Static[7] -eq '' -and $script:Static6[7] -eq '2001:db8::a,2001:db8::b') 'static IPv6 servers survive the IPv4 reset'
$script:Static6[7] = ''
On 7
$script:Static6[7] = '2001:db8::99'
try { Off; throw 'missed' } catch { Check ($_.Exception.Message -like '*IPv6 DNS settings changed after backup*') 'an administrator IPv6 change is kept' }
Check ($script:Static6[7] -eq '2001:db8::99' -and $script:Static[7] -eq '127.0.0.1') 'nothing is half restored'
$script:Static6[7] = '::1'; Off
$script:Fail6 = $true
try { On 7; throw 'missed' } catch { Check ($_.Exception.Message -eq 'no IPv6') 'synthetic IPv6 failure' }
$script:Fail6 = $false
Check ($script:Static[7] -eq '' -and -not (Test-Path $backup)) 'a failed IPv6 switch gives IPv4 back'
$script:Has6 = $false
On 7
Check ($script:Static[7] -eq '127.0.0.1' -and $script:Static6[7] -eq '') 'without an IPv6 listener only IPv4 is switched'
Off; $script:Has6 = $true
# A backup of an earlier version has no IPv6 entry.
On 7
$old = Get-Content $backup -Raw | ConvertFrom-Json; $old.PSObject.Properties.Remove('IPv6')
$old | ConvertTo-Json | Set-Content $backup -Encoding UTF8; $script:Static6[7] = ''
On 7
Check ($script:Static6[7] -eq '::1' -and (Get-Content $backup -Raw | ConvertFrom-Json).IPv6.Source -eq 'automatic') 'an older switch is renewed'
Off

# Browser policies
function Policy([string]$Key, [string]$Name) {
    $item = Get-Item -LiteralPath "$env:OGK_POLICY_KEY\Policies\$Key" -ErrorAction SilentlyContinue
    if ($item) { $item.GetValue($Name) } }
$edge = 'Microsoft\Edge'; $chrome = 'Google\Chrome'; $firefox = 'Mozilla\Firefox\DNSOverHTTPS'
Check ((Policy $edge DnsOverHttpsMode) -eq 'off' -and (Policy $chrome DnsOverHttpsMode) -eq 'off' -and
    (Policy $firefox Enabled) -eq 0 -and (Policy $firefox Locked) -eq 1) 'encrypted browser DNS is off and stays off after sign-out'
& $script:Dns -Mode Restore -RemoveBrowserPolicy
Check (-not (Get-ChildItem "$env:OGK_POLICY_KEY\Policies")) 'uninstall leaves no policy key behind'
New-Item "$env:OGK_POLICY_KEY\Policies\$chrome" -Force | Out-Null
New-ItemProperty "$env:OGK_POLICY_KEY\Policies\$chrome" -Name DnsOverHttpsMode -Value automatic | Out-Null
New-ItemProperty "$env:OGK_POLICY_KEY\Policies\$chrome" -Name HomepageLocation -Value about:blank | Out-Null
On 7
Check ((Policy $chrome DnsOverHttpsMode) -eq 'off') 'an existing policy is replaced'
Set-ItemProperty "$env:OGK_POLICY_KEY\Policies\$edge" -Name DnsOverHttpsMode -Value secure
On 7
Check ((Policy $edge DnsOverHttpsMode) -eq 'secure') 'a later administrator change is not fought'
& $script:Dns -Mode Restore -RemoveBrowserPolicy
Check ((Policy $chrome DnsOverHttpsMode) -eq 'automatic' -and (Policy $chrome HomepageLocation) -eq 'about:blank' -and
    (Policy $edge DnsOverHttpsMode) -eq 'secure') 'uninstall returns earlier policies only'
& $script:Dns -Mode Restore -RemoveBrowserPolicy
'PASS'
"""


def verify_script() -> None:
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with tempfile.TemporaryDirectory(prefix="ogk-dns-") as temp:
        harness = Path(temp) / "harness.ps1"
        harness.write_text(HARNESS, encoding="utf-8-sig")
        policy_key = f"Software\\OpenGuardKids-Test-{os.getpid()}"
        winreg.CreateKey(winreg.HKEY_CURRENT_USER, policy_key + "\\Policies").Close()
        try:
            result = subprocess.run(
                [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(harness)],
                env={**os.environ, "OGK_DNS_ROOT": temp, "OGK_DNS_SCRIPT": str(ROOT / "scripts/lab_dns.ps1"),
                     "OGK_POLICY_KEY": "HKCU:\\" + policy_key},
                capture_output=True, text=True, timeout=90,
            )
        finally:
            subprocess.run(["reg.exe", "delete", "HKCU\\" + policy_key, "/f"], check=True, capture_output=True)
    assert result.returncode == 0 and result.stdout.strip().endswith("PASS"), result.stdout + result.stderr
    print("DNS script: apply, repeat, network change, interruption, administrator change and restore: PASS")


def verify_switch() -> None:
    with tempfile.TemporaryDirectory(prefix="ogk-switch-") as temp:
        root = Path(temp)
        now = 0.0
        network: NetworkDns | None = None
        calls: list[tuple] = []
        upstreams: list[str] = []
        logs: list[str] = []
        fail = False

        def run_script(mode: str, index: int | None = None) -> None:
            nonlocal network
            calls.append((mode, index))
            if fail:
                raise subprocess.CalledProcessError(1, "lab_dns.ps1")
            if mode == "Apply":
                (root / BACKUP_NAME).write_text(json.dumps({
                    "Guest": "SYNTHETIC", "InterfaceGuid": network.guid,
                    "Source": "static" if network.static else "automatic",
                    "Servers": list(network.static or network.dhcp),
                    "IPv6": {"Source": "automatic", "Servers": []},
                }), encoding="utf-8-sig")
                network = NetworkDns(network.index, network.guid, ("127.0.0.1",), network.dhcp, ("::1",))
            else:
                (root / BACKUP_NAME).unlink()
                network = NetworkDns(network.index, network.guid, (), network.dhcp)

        switch = DnsSwitch(
            root, use_upstream=upstreams.append, run_script=run_script, log=logs.append, probe=lambda: network,
        )

        def tick(filtering: bool, seconds: float = 6) -> None:
            nonlocal now
            now += seconds
            switch.update(filtering=filtering)

        with patch.object(dns_switch, "time", SimpleNamespace(monotonic=lambda: now)):
            tick(True)
            assert not calls, "offline must not touch Windows DNS"
            assert switch.state is None, "no network is not a filter fault"
            network = NetworkDns(7, GUID_A, (), ("192.0.2.1",))
            switch.start()
            assert not calls and upstreams == ["192.0.2.1"], "start learns the upstream at once"
            tick(False)
            assert not calls and upstreams == ["192.0.2.1"], "nobody signed in: only the upstream is known"
            tick(True)
            tick(True)
            assert calls == [("Apply", 7)] and switch.state == "on"
            network = NetworkDns(7, GUID_A, ("127.0.0.1",), ("192.0.2.200",), ("::1",))
            tick(True)
            assert upstreams[-1] == "192.0.2.200" and len(calls) == 1, "a new DHCP resolver is followed in place"
            network = NetworkDns(9, GUID_B, (), ("198.51.100.1",))
            tick(True)
            assert calls[-1] == ("Apply", 9) and upstreams[-1] == "198.51.100.1"
            tick(False)
            tick(False)
            assert calls[2:] == [("Restore", None)], "sign-out restores once"
            assert switch.state is None

            network = NetworkDns(7, GUID_A, ("203.0.113.53",), ("192.0.2.1",))
            tick(True)
            tick(True)
            assert upstreams[-1] == "203.0.113.53", "a static resolver stays the upstream after the switch"
            tick(False)

            network = NetworkDns(7, GUID_A, (), ())
            before = len(calls)
            tick(True)
            assert len(calls) == before, "without a resolver the switch must stay off"
            assert switch.state == "unavailable"

            network, fail = NetworkDns(7, GUID_A, (), ("192.0.2.1",)), True
            tick(True)
            tick(True, 10)
            assert len(calls) == before + 1, "a failure waits before it retries"
            assert switch.state == "unavailable", "a failure must be visible"
            fail = False
            tick(True, 30)
            assert len(calls) == before + 2 and "127.0.0.1" not in upstreams
            assert switch.state == "on", "a later success clears the fault"
        assert sum("requires attention" in line for line in logs) == 1
        assert not any(part in " ".join(logs) for part in ("192.0.2", "198.51", "203.0.113")), "logs hold no addresses"
    print("Service switch: offline, sign-in, new network, sign-out, static DNS, missing DNS and retry: PASS")


def verify_upstream() -> None:
    proxy = LocalDnsFilteringProxy(policy=DomainFilterPolicy(), upstream_ip=None, bind_port=45953)
    try:
        query = b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03com\x00\x00\x01\x00\x01"
        for tcp in (False, True):
            answer = proxy.resolve_dns(query, tcp=tcp)
            assert answer[:2] == query[:2] and answer[3] & 0x0F == 2, "unknown upstream must answer SERVFAIL"
        proxy.use_upstream("192.0.2.1")
        assert proxy.upstream == ("192.0.2.1", 53)
        for bad in ("127.0.0.1", "0.0.0.0", "::1"):
            try:
                proxy.use_upstream(bad)
            except ValueError:
                continue
            raise AssertionError(f"{bad} must be refused")
        blocked = b"\x56\x78\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03net\x00\x00\x1c\x00\x01"
        proxy.policy = DomainFilterPolicy(blocked_domains=["example.net"])
        udp6, tcp6 = proxy.ipv6_listeners()
        for listener in (udp6, tcp6):
            threading.Thread(target=listener.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        try:
            assert udp6.server_address[0] == tcp6.server_address[0] == "::1", "only loopback may be served"
            with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as client:
                client.settimeout(3)
                client.sendto(blocked, ("::1", 45953))
                assert client.recv(512)[3] & 0x0F == 5, "IPv6 UDP must be filtered"
            with socket.create_connection(("::1", 45953), timeout=3) as client:
                client.sendall(len(blocked).to_bytes(2, "big") + blocked)
                assert client.recv(512)[5] & 0x0F == 5, "IPv6 TCP must be filtered"
        finally:
            for listener in (udp6, tcp6):
                listener.shutdown()
                listener.server_close()
    finally:
        proxy.server_close()
    print("Proxy waits for an upstream and never forwards to itself: PASS")


def verify_settings() -> None:
    from app import agent_runtime

    state: dict[str, str] = {}
    enrollment = Mock()
    enrollment.read.side_effect = lambda: dict(state)
    enrollment.write.side_effect = lambda value: (state.clear(), state.update(value))
    with (
        patch.object(agent_runtime, "DeviceEnrollment", return_value=enrollment),
        patch("win32com.shell.shell.IsUserAnAdmin", return_value=True),
    ):
        for before, asked, after in (
            ("", "default", "auto"), ("192.0.2.1", "default", "auto"), ("off", "default", "off"),
            ("off", "auto", "auto"), ("auto", "OFF", "off"), ("auto", "192.0.2.5", "192.0.2.5"),
        ):
            state["dns_upstream"] = before
            assert agent_runtime.set_dns_upstream(asked) == after == state["dns_upstream"], (before, asked)
        try:
            agent_runtime.set_dns_upstream("127.0.0.1")
        except ValueError:
            pass
        else:
            raise AssertionError("a loopback upstream must be refused")
    print("An update turns the web filter on and respects an administrator's off: PASS")


def verify_failed_start() -> None:
    """A service that cannot run its filter must give Windows its DNS back."""
    from app import windows_service

    service = object.__new__(windows_service.OpenGuardKidsService)
    service.stop_event = object()
    service.ReportServiceStatus = Mock()
    with tempfile.TemporaryDirectory(prefix="ogk-start-") as temp:
        root = Path(temp)
        (root / BACKUP_NAME).write_text("{}", encoding="utf-8")
        with patch.object(windows_service, "data_directory", return_value=root), \
                patch.object(windows_service, "servicemanager", Mock()), \
                patch.object(windows_service, "DeviceEnrollment"), \
                patch.object(windows_service, "run_lab_dns") as script, \
                patch.object(windows_service, "LocalControlChannel"), \
                patch.object(windows_service, "AgentRuntime", side_effect=RuntimeError("synthetic")):
            try:
                service.SvcDoRun()
            except RuntimeError as exc:
                assert str(exc) == "synthetic"
            else:
                raise AssertionError("a failed start must reach SCM")
            script.assert_called_once_with("Restore")

        runtime = Mock(dns_server=None, state={"dns_upstream": "auto"})
        with patch.object(windows_service, "data_directory", return_value=root), \
                patch.object(windows_service, "servicemanager", Mock()), \
                patch.object(windows_service, "DeviceEnrollment"), \
                patch.object(windows_service, "LocalControlChannel") as channel, \
                patch.object(windows_service, "AgentRuntime", return_value=runtime), \
                patch.object(windows_service, "DnsSwitch") as switch, \
                patch.object(windows_service, "run_lab_dns") as script, \
                patch.object(windows_service.win32event, "WaitForSingleObject", return_value=0):
            channel.return_value.port = 0
            service.SvcDoRun()
            switch.assert_not_called()
            assert script.call_args_list[0].args == ("Restore",)
    assert windows_service.RECOVERY_ACTIONS[-1][1] <= 60_000
    print("A failed start or a busy DNS port returns the original DNS; SCM restarts within a minute: PASS")


def verify_quick_restore() -> None:
    """The path used while Windows starts or shuts down, with a synthetic registry."""
    import ctypes
    import socket

    from app import windows_service

    assert ctypes.sizeof(dns_switch._DnsInterfaceSettings) == 64, "the Windows structure has another layout"
    service = windows_service.OpenGuardKidsService
    accepted = service.GetAcceptedControls(object.__new__(service))
    assert accepted & windows_service.win32service.SERVICE_ACCEPT_SHUTDOWN, "Windows would not announce a shutdown"

    with tempfile.TemporaryDirectory(prefix="ogk-quick-") as temp:
        root = Path(temp)
        backup = root / BACKUP_NAME
        static = {(GUID_A, 4): ("127.0.0.1",), (GUID_A, 6): ()}
        broken = False

        def save(**changes: object) -> None:
            backup.write_text(json.dumps({"Guest": socket.gethostname(), "InterfaceGuid": GUID_A,
                                          "Source": "automatic", "Servers": ["192.0.2.1"], **changes}),
                              encoding="utf-8-sig")
            static[GUID_A, 4] = ("127.0.0.1",)
            static[GUID_A, 6] = ("::1",) if changes.get("IPv6") else ()

        def write(guid: str, servers: tuple[str, ...], family: int) -> None:
            if broken:
                raise OSError("synthetic")
            static[guid, family] = servers

        def restore() -> bool:
            return dns_switch.restore_quickly(root, read=lambda guid, family: static[guid, family], write=write)

        assert not restore(), "nothing to undo"
        save()
        assert restore() and static[GUID_A, 4] == () and not backup.exists()
        save(Source="static", Servers=["192.0.2.10", "192.0.2.11"])
        assert restore() and static[GUID_A, 4] == ("192.0.2.10", "192.0.2.11") and not backup.exists()
        save(IPv6={"Source": "automatic", "Servers": []})
        assert restore() and static[GUID_A, 4] == static[GUID_A, 6] == () and not backup.exists()
        save(IPv6={"Source": "static", "Servers": ["2001:db8::a"]})
        assert restore() and static[GUID_A, 6] == ("2001:db8::a",)
        save(IPv6={"Source": "automatic", "Servers": []})
        static[GUID_A, 6] = ("2001:db8::99",)
        assert not restore() and static[GUID_A, 4] == ("127.0.0.1",) and backup.exists(), "changed IPv6 DNS stays"
        for changes in ({"Guest": "ANOTHER"}, {"Source": "other"}, {"Source": "static", "Servers": ["bad"]},
                        {"InterfaceGuid": GUID_B}, {"InterfaceGuid": "bad"}):
            save(**changes)
            assert not restore() and static[GUID_A, 4] == ("127.0.0.1",) and backup.exists(), changes
        save()
        static[GUID_A, 4] = ("203.0.113.53",)
        assert not restore() and static[GUID_A, 4] == ("203.0.113.53",) and backup.exists(), "administrator DNS must stay"
        save()
        broken = True
        assert not restore() and backup.exists(), "a failed write must keep the backup"
        broken = False
        with dns_switch._script_lock(root / dns_switch.LOCK_NAME):
            assert not restore() and backup.exists(), "the script lock must be respected"
        assert restore()

        order: list[str] = []
        running = object.__new__(service)
        running.SvcStop = lambda: order.append("stop")
        with patch.object(windows_service, "data_directory", return_value=root), \
                patch.object(windows_service, "restore_quickly", side_effect=lambda _root: order.append("dns")):
            running.SvcShutdown()
        assert order == ["stop", "dns"]
    print("Windows shutdown and start: DNS returns without PowerShell; foreign or changed settings stay: PASS")


def verify_packaged_scripts() -> None:
    uninstall = (ROOT / "scripts/uninstall_agent.ps1").read_text(encoding="utf-8-sig")
    assert uninstall.index("Stop-Service") < uninstall.index("-Mode Restore") < uninstall.index("sc.exe delete")
    assert "-RemoveBrowserPolicy" in uninstall, "uninstall must give the browsers their settings back"
    install = (ROOT / "scripts/install_agent.ps1").read_text(encoding="utf-8-sig")
    assert install.count("'lab_dns.ps1') -Destination $installRoot") == 2 and "set-dns-upstream default" in install
    print("Uninstall stops the service before restoring DNS; install and update ship the DNS script: PASS")


if __name__ == "__main__":
    verify_script()
    verify_switch()
    verify_upstream()
    verify_settings()
    verify_failed_start()
    verify_quick_restore()
    verify_packaged_scripts()
    print("DNS switch verification: PASS (no Windows DNS setting was changed)")
