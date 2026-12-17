"""Run the x64 uninstaller against temporary folders; every Windows command is synthetic."""

from __future__ import annotations

import os
import subprocess
import tempfile
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POWERSHELL = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
HARNESS = r"""
param([string]$Answer, [string]$Fail, [switch]$Rollback)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
# Windows resets these two for every new process, so they are redirected here.
$env:ProgramFiles = $env:OGK_PF
$env:ProgramData = $env:OGK_PD
if ($env:ProgramFiles -notlike '*\ogk-uninstall-*' -or $env:ProgramData -notlike '*\ogk-uninstall-*') { throw 'Not a temporary folder.' }
$install = Join-Path $env:ProgramFiles 'OpenGuardKids'
$source = [IO.File]::ReadAllText($env:OGK_SOURCE)
function Swap([string]$Old, [string]$New) {
    if (-not $script:source.Contains($Old)) { throw "Not found: $Old" }
    $script:source = $script:source.Replace($Old, $New)
}
Swap '$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)' '$true'
Swap 'HKLM:\SOFTWARE' $env:OGK_KEY
Swap "[Environment]::GetFolderPath('CommonPrograms')" '$env:OGK_LINKS'
Swap "[Environment]::GetFolderPath('CommonDesktopDirectory')" '$env:OGK_LINKS'
$target = Join-Path $install 'uninstall_agent.ps1'
[IO.File]::WriteAllText($target, $source, (New-Object Text.UTF8Encoding($true)))
[IO.File]::WriteAllText((Join-Path $install 'lab_dns.ps1'), @'
param($Mode, [switch]$Standalone, [switch]$RemoveBrowserPolicy)
if (-not $RemoveBrowserPolicy) { throw 'browser policies forgotten' }
Remove-Item (Join-Path $env:ProgramData 'OpenGuardKids\*-backup.json')
'@)
function global:Get-CimInstance { param($ClassName, $Filter)
    if ($ClassName -eq 'Win32_Service') { [pscustomobject]@{ PathName = (Join-Path $env:ProgramFiles 'OpenGuardKids\runtime\pythonservice.exe') } } }
function global:Get-Service { param($Name, $ErrorAction) [pscustomobject]@{ Status = 'Running' } }
function global:Stop-Service { param($InputObject, $ErrorAction) if ($env:OGK_FAIL) { throw 'service is busy' } }
function global:sc.exe { $global:LASTEXITCODE = 0 }
function global:Get-ScheduledTask { param($TaskName, $ErrorAction) }
$global:answers = New-Object System.Collections.Queue
@('x', $Answer) | ForEach-Object { $global:answers.Enqueue($_) }
function global:Read-Host($Prompt) {
    if ($Prompt -like 'Nh*Enter*') { Write-Host 'PAUSED'; return '' }
    if (-not $global:answers.Count) { throw "Unexpected question: $Prompt" }
    return $global:answers.Dequeue() }
$env:OGK_FAIL = $Fail
& $target -Standalone -Rollback:$Rollback
exit $LASTEXITCODE
"""


def uninstall(*arguments: str) -> tuple[subprocess.CompletedProcess, dict[str, bool]]:
    with tempfile.TemporaryDirectory(prefix="ogk-uninstall-") as temp:
        # Windows may give a short path such as RUNNER~1; PowerShell reports the long one.
        root = Path(temp).resolve()
        program, data, links = root / "pf/OpenGuardKids", root / "pd/OpenGuardKids", root / "links"
        for folder in (program / "runtime", data / "IPC", links):
            folder.mkdir(parents=True)
        (program / "runtime/pythonw.exe").write_text("synthetic")
        for name in ("device-enrollment.dpapi", "dns-ipv4-backup.json", "browser-dns-backup.json"):
            (data / name).write_text("{}")
        (links / "OpenGuard Kids.lnk").write_bytes(b"")
        harness = root / "harness.ps1"
        harness.write_text(HARNESS, encoding="utf-8-sig")
        key = f"Software\\OpenGuardKids-Uninstall-{os.getpid()}"
        entry = key + r"\Microsoft\Windows\CurrentVersion\Uninstall\OpenGuardKids"
        winreg.CreateKey(winreg.HKEY_CURRENT_USER, entry).Close()
        try:
            result = subprocess.run(
                [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(harness), *arguments],
                env={**os.environ, "OGK_PF": str(root / "pf"), "OGK_PD": str(root / "pd"),
                     "OGK_LINKS": str(links), "OGK_KEY": "HKCU:\\" + key,
                     "OGK_SOURCE": str(ROOT / "scripts/uninstall_agent.ps1")},
                capture_output=True, encoding="utf-8", errors="replace", timeout=90, stdin=subprocess.DEVNULL,
            )
            try:
                winreg.OpenKey(winreg.HKEY_CURRENT_USER, entry).Close()
                registered = True
            except FileNotFoundError:
                registered = False
        finally:
            subprocess.run(["reg.exe", "delete", "HKCU\\" + key, "/f"], check=True, capture_output=True)
        return result, {
            "program": program.exists(), "data": data.exists(), "pairing": (data / "device-enrollment.dpapi").exists(),
            "backups": any(data.glob("*-backup.json")), "link": any(links.iterdir()), "registered": registered,
        }


def main() -> None:
    nothing = dict.fromkeys(("program", "data", "pairing", "backups", "link", "registered"), False)
    result, left = uninstall("-Answer", "c")
    assert result.returncode == 0 and left == nothing, (left, result.stdout, result.stderr)
    assert "PAUSED" in result.stdout, "the result must stay on screen"
    print("Remove everything: program, data, shortcut and Windows entry are gone: PASS")
    result, left = uninstall("-Answer", "k")
    assert result.returncode == 0 and left == {**nothing, "data": True, "pairing": True}, (left, result.stdout, result.stderr)
    print("Keep data: only the pairing data stays, Windows network settings are restored first: PASS")
    result, left = uninstall("-Answer", "c", "-Fail", "1")
    assert result.returncode == 1 and all(left.values()), (left, result.stdout, result.stderr)
    assert "service is busy" in result.stdout and "PAUSED" in result.stdout, result.stdout
    print("A failure changes nothing further, is shown and keeps the window open: PASS")
    result, left = uninstall("-Answer", "c", "-Rollback")
    assert left == {**nothing, "data": True, "pairing": True} and "PAUSED" not in result.stdout, (left, result.stdout, result.stderr)
    print("An installer rollback asks nothing and never removes data: PASS")


if __name__ == "__main__":
    main()
