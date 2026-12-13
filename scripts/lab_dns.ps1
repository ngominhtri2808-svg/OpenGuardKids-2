[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Apply', 'Restore')]
    [string]$Mode,
    [string]$ExpectedGuestName,
    [uint32]$InterfaceIndex,
    [switch]$Standalone
)

$ErrorActionPreference = 'Stop'
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'This command requires Administrator privileges.'
}
if ($Standalone) {
    $root = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'OpenGuardKids'
    if ($PSScriptRoot -ne $root -or -not (Test-Path -LiteralPath (Join-Path $root 'runtime\pythonservice.exe') -PathType Leaf)) {
        throw 'The standalone DNS command must run from the installed OpenGuard Kids directory.'
    }
} elseif ((Get-CimInstance Win32_ComputerSystem).Model -ne 'Virtual Machine') {
    throw 'The legacy DNS command requires the Hyper-V lab guest.'
}
$machine = [Environment]::MachineName
$root = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'OpenGuardKids'
$backup = Join-Path $root 'dns-ipv4-backup.json'
$lockPath = Join-Path $root 'dns-ipv4.lock'
if ($Mode -eq 'Restore' -and -not (Test-Path -LiteralPath $backup) -and
    -not (Test-Path -LiteralPath $lockPath)) { return }
if ($Mode -eq 'Apply' -and ($ExpectedGuestName -ne $machine -or -not $InterfaceIndex)) {
    throw 'Specify the lab guest computer name and the exact network adapter index.'
}
if ($WhatIfPreference) {
    $null = $PSCmdlet.ShouldProcess($machine, "$Mode OpenGuard Kids IPv4 DNS")
    return
}

function Restore-Backup {
    param($Snapshot, $Ipv4)
    if ($Snapshot.Source -eq 'automatic') {
        Set-DnsClientServerAddress -InputObject $Ipv4 -ResetServerAddresses -Confirm:$false
    } elseif ($Snapshot.Source -eq 'static') {
        Set-DnsClientServerAddress -InputObject $Ipv4 -ServerAddresses ([string[]]$Snapshot.Servers) -Confirm:$false
    } else {
        throw 'Unrecognized DNS backup configuration.'
    }
    Remove-Item -LiteralPath $backup
    Clear-DnsClientCache
}

function Get-StaticServers([guid]$InterfaceGuid) {
    $settings = Get-ItemProperty -LiteralPath "HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\{$InterfaceGuid}"
    return @($settings.NameServer -split '[,\s]+' | Where-Object { $_ })
}

function Test-OriginalDns($Snapshot, [string[]]$StaticServers) {
    # True when Windows already uses the settings recorded in the backup.
    if ($Snapshot.Source -eq 'automatic') { return -not $StaticServers }
    return ($StaticServers -join ',') -eq (@($Snapshot.Servers) -join ',')
}

function Read-Backup {
    if (-not (Test-Path -LiteralPath $backup)) { return $null }
    $saved = Get-Content -LiteralPath $backup -Raw | ConvertFrom-Json
    if ($saved.Guest -ne $machine) { throw 'This backup belongs to another Windows guest.' }
    return $saved
}

function Restore-Adapter($Saved) {
    $guid = [guid]$Saved.InterfaceGuid
    $adapter = Get-NetAdapter | Where-Object { [guid]$_.InterfaceGuid -eq $guid }
    if (-not $adapter) { throw 'The saved network adapter is unavailable.' }
    $static = @(Get-StaticServers $guid)
    if (Test-OriginalDns $Saved $static) {
        Remove-Item -LiteralPath $backup
        return
    }
    if (($static -join ',') -ne '127.0.0.1') {
        throw 'The IPv4 DNS settings changed after backup. Inspect the saved configuration before restoring it.'
    }
    if ($PSCmdlet.ShouldProcess($adapter.Name, 'Restore original IPv4 DNS')) {
        Restore-Backup $Saved (Get-DnsClientServerAddress -InterfaceIndex $adapter.ifIndex -AddressFamily IPv4)
    }
}

$fileLock = $null
for ($attempt = 0; $attempt -lt 20 -and -not $fileLock; $attempt++) {
    try {
        $fileLock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
    } catch [IO.IOException] {
        Start-Sleep -Milliseconds 200
    }
}
if (-not $fileLock) { throw 'Another OpenGuard Kids DNS operation is in progress.' }
try {
    if ($Mode -eq 'Restore') {
        $saved = Read-Backup
        if ($saved) { Restore-Adapter $saved }
        return
    }

    $service = Get-CimInstance Win32_Service -Filter "Name='OpenGuardKidsLearningService'"
    $udp = Get-NetUDPEndpoint -LocalAddress '127.0.0.1' -LocalPort 53 -ErrorAction SilentlyContinue
    $tcp = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 53 -State Listen -ErrorAction SilentlyContinue
    if ($service.State -ne 'Running' -or $service.ProcessId -notin @($udp.OwningProcess) -or
        $service.ProcessId -notin @($tcp.OwningProcess)) {
        throw 'Start the tray and confirm the service owns both loopback DNS listeners before applying.'
    }
    $adapter = Get-NetAdapter -InterfaceIndex $InterfaceIndex
    $saved = Read-Backup
    if ($saved) {
        if ([guid]$saved.InterfaceGuid -eq [guid]$adapter.InterfaceGuid -and
            (@(Get-StaticServers $adapter.InterfaceGuid) -join ',') -eq '127.0.0.1') { return }
        # Another adapter, or an interrupted run: put the original settings back first.
        Restore-Adapter $saved
    }
    $ipv4 = Get-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -AddressFamily IPv4
    $guid = [guid]$adapter.InterfaceGuid
    $staticServers = @(Get-StaticServers $guid)
    $current = @($ipv4.ServerAddresses)
    if ($current -contains '127.0.0.1' -or ($staticServers.Count -and
        ($staticServers -join ',') -ne ($current -join ','))) {
        throw 'The current IPv4 DNS source could not be safely backed up.'
    }
    $saved = @{
        Guest = $machine
        InterfaceGuid = $guid.ToString()
        Source = if ($staticServers.Count) { 'static' } else { 'automatic' }
        Servers = [string[]]$current
    }
    if ($PSCmdlet.ShouldProcess($adapter.Name, 'Back up IPv4 DNS and use the lab loopback resolver')) {
        $saved | ConvertTo-Json | Set-Content -LiteralPath $backup -Encoding UTF8
        try {
            Set-DnsClientServerAddress -InputObject $ipv4 -ServerAddresses '127.0.0.1' -Confirm:$false
            $applied = Get-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -AddressFamily IPv4
            if (($applied.ServerAddresses -join ',') -ne '127.0.0.1') {
                throw 'Windows did not report the expected loopback resolver.'
            }
            Clear-DnsClientCache
        } catch {
            Restore-Backup $saved $ipv4
            throw
        }
    }
} finally {
    $fileLock.Dispose()
}
