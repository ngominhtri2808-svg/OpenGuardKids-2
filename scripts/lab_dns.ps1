[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Apply', 'Restore')]
    [string]$Mode,
    [string]$ExpectedGuestName,
    [uint32]$InterfaceIndex,
    [switch]$Standalone,
    [switch]$RemoveBrowserPolicy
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
if ($Mode -eq 'Restore' -and -not $RemoveBrowserPolicy -and -not (Test-Path -LiteralPath $backup) -and
    -not (Test-Path -LiteralPath $lockPath)) { return }
if ($Mode -eq 'Apply' -and ($ExpectedGuestName -ne $machine -or -not $InterfaceIndex)) {
    throw 'Specify the lab guest computer name and the exact network adapter index.'
}
if ($WhatIfPreference) {
    $null = $PSCmdlet.ShouldProcess($machine, "$Mode OpenGuard Kids DNS")
    return
}

# Each address family is recorded and restored on its own.
$families = [ordered]@{
    IPv4 = @{ Stack = 'Tcpip'; Loopback = '127.0.0.1' }
    IPv6 = @{ Stack = 'Tcpip6'; Loopback = '::1' }
}

function Get-StaticServers([guid]$InterfaceGuid, [string]$Family) {
    $path = "HKLM:\SYSTEM\CurrentControlSet\Services\$($families[$Family].Stack)\Parameters\Interfaces\{$InterfaceGuid}"
    $settings = Get-ItemProperty -LiteralPath $path -ErrorAction $(if ($Family -eq 'IPv6') { 'SilentlyContinue' } else { 'Stop' })
    return @($settings.NameServer -split '[,\s]+' | Where-Object { $_ })
}

function Get-Recorded($Saved, [string]$Family) {
    # The IPv4 values stay at the top level, where earlier versions wrote them.
    $recorded = if ($Family -eq 'IPv4') { $Saved } else { $Saved.IPv6 }
    if ($recorded -and $recorded.Source -notin 'automatic', 'static') { throw 'Unrecognized DNS backup configuration.' }
    return $recorded
}

function Test-OriginalDns($Recorded, [string[]]$StaticServers) {
    # True when Windows already uses the settings recorded in the backup.
    if ($Recorded.Source -eq 'automatic') { return -not $StaticServers }
    return ($StaticServers -join ',') -eq (@($Recorded.Servers) -join ',')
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
    $used = @($families.Keys | Where-Object { Get-Recorded $Saved $_ })
    $pending = @()
    foreach ($family in $used) {
        $static = @(Get-StaticServers $guid $family)
        if (Test-OriginalDns (Get-Recorded $Saved $family) $static) { continue }
        if (($static -join ',') -ne $families[$family].Loopback) {
            throw "The $family DNS settings changed after backup. Inspect the saved configuration before restoring it."
        }
        $pending += $family
    }
    if ($pending -and -not $PSCmdlet.ShouldProcess($adapter.Name, 'Restore original DNS')) { return }
    # A reset may clear both families, so static servers are written afterwards.
    if ($pending | Where-Object { (Get-Recorded $Saved $_).Source -eq 'automatic' }) {
        foreach ($family in $pending) {
            if ((Get-Recorded $Saved $family).Source -ne 'automatic') { continue }
            $current = Get-DnsClientServerAddress -InterfaceIndex $adapter.ifIndex -AddressFamily $family
            Set-DnsClientServerAddress -InputObject $current -ResetServerAddresses -Confirm:$false
        }
    }
    foreach ($family in $used) {
        $recorded = Get-Recorded $Saved $family
        if (Test-OriginalDns $recorded @(Get-StaticServers $guid $family)) { continue }
        if ($recorded.Source -ne 'static') { throw "Windows kept the $family loopback resolver." }
        $current = Get-DnsClientServerAddress -InterfaceIndex $adapter.ifIndex -AddressFamily $family
        Set-DnsClientServerAddress -InputObject $current -ServerAddresses ([string[]]$recorded.Servers) -Confirm:$false
    }
    Remove-Item -LiteralPath $backup
    Clear-DnsClientCache
}

# Browsers with their own encrypted DNS would not ask the filter. These are documented policies.
$browserBackup = Join-Path $root 'browser-dns-backup.json'
$browserPolicies = @(
    @{ Key = 'HKLM:\SOFTWARE\Policies\Microsoft\Edge'; Name = 'DnsOverHttpsMode'; Value = 'off'; Type = 'String' }
    @{ Key = 'HKLM:\SOFTWARE\Policies\Google\Chrome'; Name = 'DnsOverHttpsMode'; Value = 'off'; Type = 'String' }
    @{ Key = 'HKLM:\SOFTWARE\Policies\BraveSoftware\Brave'; Name = 'DnsOverHttpsMode'; Value = 'off'; Type = 'String' }
    @{ Key = 'HKLM:\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS'; Name = 'Enabled'; Value = 0; Type = 'DWord' }
    @{ Key = 'HKLM:\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS'; Name = 'Locked'; Value = 1; Type = 'DWord' }
)

function Get-PolicyValue($Policy) {
    $key = Get-Item -LiteralPath $Policy.Key -ErrorAction SilentlyContinue
    if (-not $key -or $Policy.Name -notin $key.GetValueNames()) { return $null }
    return @{ Value = $key.GetValue($Policy.Name); Type = $key.GetValueKind($Policy.Name).ToString() }
}

function Set-BrowserPolicy {
    # Written once; a later change by an administrator is left alone.
    if (Test-Path -LiteralPath $browserBackup) { return }
    $saved = @(foreach ($policy in $browserPolicies) {
        @{ Key = $policy.Key; Name = $policy.Name; Before = Get-PolicyValue $policy }
    })
    ConvertTo-Json -InputObject $saved -Depth 4 | Set-Content -LiteralPath $browserBackup -Encoding UTF8
    try {
        foreach ($policy in $browserPolicies) {
            if (-not (Test-Path -LiteralPath $policy.Key)) { New-Item -Path $policy.Key -Force | Out-Null }
            New-ItemProperty -LiteralPath $policy.Key -Name $policy.Name -Value $policy.Value -PropertyType $policy.Type -Force | Out-Null
        }
    } catch {
        Restore-BrowserPolicy
        throw
    }
}

function Restore-BrowserPolicy {
    if (-not (Test-Path -LiteralPath $browserBackup)) { return }
    $saved = Get-Content -LiteralPath $browserBackup -Raw | ConvertFrom-Json
    foreach ($entry in $saved) {
        $policy = $browserPolicies | Where-Object { $_.Key -eq $entry.Key -and $_.Name -eq $entry.Name }
        if (-not $policy) { continue }
        $now = Get-PolicyValue $policy
        if (-not $now -or "$($now.Value)" -ne "$($policy.Value)") { continue }
        if ($entry.Before) {
            New-ItemProperty -LiteralPath $policy.Key -Name $policy.Name -Value $entry.Before.Value -PropertyType $entry.Before.Type -Force | Out-Null
            continue
        }
        Remove-ItemProperty -LiteralPath $policy.Key -Name $policy.Name
        # An empty policy key would still make the browser say that it is managed.
        $path = $policy.Key
        while ((Split-Path $path -Leaf) -ne 'Policies') {
            $key = Get-Item -LiteralPath $path
            if ($key.GetValueNames() -or $key.GetSubKeyNames()) { break }
            Remove-Item -LiteralPath $path
            $path = Split-Path $path -Parent
        }
    }
    Remove-Item -LiteralPath $browserBackup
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
        if ($RemoveBrowserPolicy) { Restore-BrowserPolicy }
        return
    }

    $service = Get-CimInstance Win32_Service -Filter "Name='OpenGuardKidsLearningService'"
    $udp = Get-NetUDPEndpoint -LocalAddress '127.0.0.1' -LocalPort 53 -ErrorAction SilentlyContinue
    $tcp = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 53 -State Listen -ErrorAction SilentlyContinue
    if ($service.State -ne 'Running' -or $service.ProcessId -notin @($udp.OwningProcess) -or
        $service.ProcessId -notin @($tcp.OwningProcess)) {
        throw 'Start the tray and confirm the service owns both loopback DNS listeners before applying.'
    }
    # Without IPv6 in Windows the service has no IPv6 listener, and there is no IPv6 resolver to replace.
    $udp6 = Get-NetUDPEndpoint -LocalAddress '::1' -LocalPort 53 -ErrorAction SilentlyContinue
    $tcp6 = Get-NetTCPConnection -LocalAddress '::1' -LocalPort 53 -State Listen -ErrorAction SilentlyContinue
    $useIpv6 = $service.ProcessId -in @($udp6.OwningProcess) -and $service.ProcessId -in @($tcp6.OwningProcess)
    $adapter = Get-NetAdapter -InterfaceIndex $InterfaceIndex
    $guid = [guid]$adapter.InterfaceGuid
    $ipv6 = if ($useIpv6) { Get-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -AddressFamily IPv6 -ErrorAction SilentlyContinue }
    $saved = Read-Backup
    if ($saved) {
        if ([guid]$saved.InterfaceGuid -eq $guid -and
            (@(Get-StaticServers $guid IPv4) -join ',') -eq '127.0.0.1' -and
            [bool]$saved.IPv6 -eq [bool]$ipv6 -and $saved.PSObject.Properties['IPv6'] -and
            (-not $ipv6 -or (@(Get-StaticServers $guid IPv6) -join ',') -eq '::1')) {
            Set-BrowserPolicy
            return
        }
        # Another adapter, an older backup or an interrupted run: put the original settings back first.
        Restore-Adapter $saved
    }
    $ipv4 = Get-DnsClientServerAddress -InterfaceIndex $InterfaceIndex -AddressFamily IPv4
    $staticServers = @(Get-StaticServers $guid IPv4)
    $staticServers6 = @(if ($ipv6) { Get-StaticServers $guid IPv6 })
    $current = @($ipv4.ServerAddresses)
    if ($current -contains '127.0.0.1' -or $staticServers6 -contains '::1' -or ($staticServers.Count -and
        ($staticServers -join ',') -ne ($current -join ','))) {
        throw 'The current DNS source could not be safely backed up.'
    }
    $record = @{
        Guest = $machine
        InterfaceGuid = $guid.ToString()
        Source = if ($staticServers.Count) { 'static' } else { 'automatic' }
        Servers = [string[]]$current
        IPv6 = if ($ipv6) {
            @{ Source = if ($staticServers6.Count) { 'static' } else { 'automatic' }; Servers = [string[]]$staticServers6 }
        } else { $null }
    }
    if ($PSCmdlet.ShouldProcess($adapter.Name, 'Back up DNS and use the lab loopback resolver')) {
        $record | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $backup -Encoding UTF8
        try {
            Set-DnsClientServerAddress -InputObject $ipv4 -ServerAddresses '127.0.0.1' -Confirm:$false
            if ($ipv6) { Set-DnsClientServerAddress -InputObject $ipv6 -ServerAddresses '::1' -Confirm:$false }
            if ((@(Get-StaticServers $guid IPv4) -join ',') -ne '127.0.0.1' -or
                ($ipv6 -and (@(Get-StaticServers $guid IPv6) -join ',') -ne '::1')) {
                throw 'Windows did not report the expected loopback resolver.'
            }
            Clear-DnsClientCache
        } catch {
            Restore-Adapter (Read-Backup)
            throw
        }
        Set-BrowserPolicy
    }
} finally {
    $fileLock.Dispose()
}
