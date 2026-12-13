[CmdletBinding()]
param(
    [string]$Python,
    [string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
if (-not $Python) { $Python = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe' }
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $PSScriptRoot '..\dist\release-x64' }
$output = New-Item -ItemType Directory -Path $OutputDirectory -Force
$pending = Join-Path $output.FullName ('.pending-' + [guid]::NewGuid().ToString('N'))
try {
    & $Python (Join-Path $PSScriptRoot 'build_agent_package.py') --standalone --exe --output-dir $pending
    if ($LASTEXITCODE -ne 0) { throw 'Standalone x64 installer build failed.' }
    & (Join-Path $PSScriptRoot 'test-release.ps1') -OutputDirectory $pending -RequireInstaller -WriteChecksums
    foreach ($name in 'OpenGuardKids-Agent-Lab-x64.zip', 'OpenGuardKids-Agent-Lab-x64-Setup.exe', 'SHA256SUMS.txt') {
        Move-Item -LiteralPath (Join-Path $pending $name) -Destination (Join-Path $output.FullName $name) -Force
    }
    Write-Host "Verified artifacts: $($output.FullName)"
} finally {
    if (Test-Path -LiteralPath $pending) { Remove-Item -LiteralPath $pending -Recurse -Force }
}
