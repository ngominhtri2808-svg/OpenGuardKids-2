param(
    [switch]$WithoutGuestPassword,
    [switch]$PrepareInstall,
    [switch]$PreparedVmSetup,
    [switch]$StandaloneSetup,
    [ValidatePattern('^vm-acceptance-\d{8}-\d{6}$')][string]$PreparedVmProfile,
    [ValidatePattern('^[a-f0-9]{8}$')][string]$TrustForTransfer
)

$ErrorActionPreference = 'Stop'
$vmName = 'OpenGuardKids-Lab'
$project = Split-Path -Parent $PSScriptRoot
$sourceDirectory = Join-Path $project 'dist'
$files = @('OpenGuardKids-Agent-Lab-Setup.exe', 'OpenGuardKids-Agent-Lab.zip')
$label = 'both packages'
$addTrust = $PrepareInstall -or $TrustForTransfer
if ($PreparedVmProfile -and -not $PreparedVmSetup) { throw 'Use -PreparedVmProfile with -PreparedVmSetup.' }
if ($StandaloneSetup -and ($PreparedVmSetup -or $TrustForTransfer)) {
    throw 'Use -StandaloneSetup with optional -PrepareInstall.'
}
if ($StandaloneSetup) {
    $sourceDirectory = Join-Path $sourceDirectory 'release-x64'
    $files = @('OpenGuardKids-Agent-Lab-x64-Setup.exe', 'SHA256SUMS.txt')
    $WithoutGuestPassword = $true
    $label = 'standalone x64 setup and SHA-256 manifest'
}
if ($PreparedVmSetup) {
    if ($addTrust) { throw 'Use -PreparedVmSetup on its own.' }
    if ($PreparedVmProfile) { $sourceDirectory = Join-Path $sourceDirectory $PreparedVmProfile }
    # Each build sits in its own folder; stage the most recent one.
    $latest = Get-ChildItem -LiteralPath $sourceDirectory -Filter 'OpenGuardKids-Prepared-VM-Setup.exe' -File -Recurse |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $latest) { throw "No prepared VM setup under $sourceDirectory. Build one first." }
    $sourceDirectory = $latest.DirectoryName
    $WithoutGuestPassword = $true
    $files = @('OpenGuardKids-Prepared-VM-Setup.exe')
    $label = 'prepared VM setup'
}
if ($addTrust) {
    $WithoutGuestPassword = $true
    $labDirectory = Join-Path $project '.local-certs'
    $runId = (Get-Content -LiteralPath (Join-Path $labDirectory 'current-vm-acceptance.txt') -Raw).Trim()
    if ($runId -notmatch '^vm-acceptance-\d{8}-\d{6}$') { throw 'Unexpected lab server run identifier.' }
    $publicDirectory = Join-Path $labDirectory $runId
    if ($PrepareInstall) {
        $label += ' and public lab trust files'
    } else {
        $files = @()
        $label = 'public lab trust files'
    }
}

# Check host permissions before requesting the guest account.
$vm = Get-VM -Name $vmName -ErrorAction Stop
if ($vm.State -ne 'Running') { throw "Start $vmName before staging the package." }
$sources = @(foreach ($file in $files) {
    $path = Join-Path $sourceDirectory $file
    Get-Item -LiteralPath $path -ErrorAction Stop
})
if ($addTrust) {
    foreach ($file in @('server-cert.pem', 'policy-trust.json')) {
        $sources += Get-Item -LiteralPath (Join-Path $publicDirectory $file) -ErrorAction Stop
    }
}

if ($WithoutGuestPassword) {
    $serviceName = 'Guest Service Interface'
    $service = Get-VMIntegrationService -VMName $vmName -Name $serviceName
    $enableForCopy = -not $service.Enabled
    $transferId = $TrustForTransfer
    if (-not $transferId) { $transferId = [guid]::NewGuid().ToString('N').Substring(0, 8) }
    $destination = "C:\Users\Public\Documents\OpenGuardKids-LabSetup\$transferId"
    try {
        if ($enableForCopy) {
            Enable-VMIntegrationService -VMName $vmName -Name $serviceName
        }
        foreach ($source in $sources) {
            Copy-VMFile -Name $vmName -SourcePath $source.FullName -DestinationPath "$destination\$($source.Name)" `
                -FileSource Host -CreateFullPath
        }
        Write-Host "Copied $label to $vmName at $destination"
    } finally {
        if ($enableForCopy) {
            Disable-VMIntegrationService -VMName $vmName -Name $serviceName
        }
    }
    return
}

$setupHash = (Get-FileHash -LiteralPath $sources[0].FullName -Algorithm SHA256).Hash
$credential = Get-Credential -Message "Enter the Windows credentials for the authorized guest $vmName"
if (-not $credential) { throw 'No guest credentials were provided.' }

$session = New-PSSession -VMName $vmName -Credential $credential
try {
    $destination = Invoke-Command -Session $session -ArgumentList ($setupHash.Substring(0, 12)) -ScriptBlock {
        param([string]$BuildId)
        $base = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'OpenGuardKids-LabSetup'
        $path = Join-Path $base $BuildId
        New-Item -ItemType Directory -Path $path -Force | Out-Null
        $path
    }
    foreach ($source in $sources) {
        Copy-Item -LiteralPath $source.FullName -Destination $destination -ToSession $session
        $expected = (Get-FileHash -LiteralPath $source.FullName -Algorithm SHA256).Hash
        $actual = Invoke-Command -Session $session -ArgumentList $destination, $source.Name -ScriptBlock {
            param([string]$Destination, [string]$FileName)
            (Get-FileHash -LiteralPath (Join-Path $Destination $FileName) -Algorithm SHA256).Hash
        }
        if ($actual -ne $expected) { throw "Guest checksum mismatch for $($source.Name)." }
    }
    Write-Host "Verified both packages in $vmName at $destination"
} finally {
    Remove-PSSession -Session $session
}
