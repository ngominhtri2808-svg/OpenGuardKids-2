[CmdletBinding()]
param(
    [string]$Python,
    [string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
if (-not $Python) { $Python = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe' }
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $PSScriptRoot '..\dist\release-payload-x64' }
& $Python (Join-Path $PSScriptRoot 'build_agent_package.py') --standalone --output-dir $OutputDirectory
if ($LASTEXITCODE -ne 0) { throw 'Standalone x64 build failed.' }
& (Join-Path $PSScriptRoot 'test-release.ps1') -OutputDirectory $OutputDirectory
