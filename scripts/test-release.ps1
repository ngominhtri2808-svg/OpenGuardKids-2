[CmdletBinding()]
param(
    [string]$OutputDirectory,
    [switch]$RequireInstaller,
    [switch]$WriteChecksums
)

$ErrorActionPreference = 'Stop'
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $PSScriptRoot '..\dist\release-x64' }
$artifacts = (Resolve-Path -LiteralPath $OutputDirectory).ProviderPath
$archive = Join-Path $artifacts 'OpenGuardKids-Agent-Lab-x64.zip'
$setup = Join-Path $artifacts 'OpenGuardKids-Agent-Lab-x64-Setup.exe'
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('ogk-release-smoke-' + [guid]::NewGuid().ToString('N'))
if ($RequireInstaller -and -not (Test-Path -LiteralPath $setup -PathType Leaf)) { throw 'Setup EXE is missing.' }
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Assert-X64Binary([string]$Path) {
    $reader = New-Object IO.BinaryReader([IO.File]::OpenRead($Path))
    try {
        if ($reader.ReadUInt16() -ne 0x5a4d) { throw "Invalid PE header: $Path" }
        $reader.BaseStream.Position = 0x3c
        $reader.BaseStream.Position = $reader.ReadInt32()
        if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0x8664) { throw "Expected PE x64: $Path" }
    } finally { $reader.Dispose() }
}

try {
    [IO.Compression.ZipFile]::ExtractToDirectory($archive, $scratch)
    foreach ($binary in 'python.exe', 'pythonw.exe', 'pythonservice.exe') {
        Assert-X64Binary (Join-Path $scratch "runtime\$binary")
    }
    Get-ChildItem -LiteralPath (Join-Path $scratch 'scripts') -Filter '*.ps1' | ForEach-Object {
        $tokens = $null
        $errors = $null
        $null = [Management.Automation.Language.Parser]::ParseFile($_.FullName, [ref]$tokens, [ref]$errors)
        if ($errors) { throw "PowerShell parse error in $($_.Name): $($errors.Message -join ', ')" }
    }
    & (Join-Path $scratch 'runtime\python.exe') -I -c 'import ssl, sqlite3, sys, tkinter, win32crypt, win32gui; from pathlib import Path; from app import windows_service, tray_agent; assert sys.prefix == sys.base_prefix; assert sys.flags.isolated and sys.flags.no_user_site; assert sys.dont_write_bytecode; assert all(Path(p).is_relative_to(Path(sys.prefix).parent) for p in sys.path); assert windows_service.prepare_service_runtime().is_file(); tcl=tkinter.Tcl(); assert Path(tcl.eval(''info library'')).resolve().is_relative_to(Path(sys.prefix)); print(sys.version.split()[0], tcl.eval(''info patchlevel''), ssl.OPENSSL_VERSION, sqlite3.sqlite_version)'
    if ($LASTEXITCODE -ne 0) { throw 'Packaged runtime did not load.' }
    if (Test-Path -LiteralPath $setup -PathType Leaf) {
        Assert-X64Binary $setup
        $setupAssembly = [Reflection.Assembly]::ReflectionOnlyLoad([IO.File]::ReadAllBytes($setup))
        $stream = $setupAssembly.GetManifestResourceStream('AgentPackage')
        if (-not $stream) { throw 'Setup payload is missing.' }
        $sha = [Security.Cryptography.SHA256]::Create()
        try { $embeddedHash = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
        finally { $stream.Dispose(); $sha.Dispose() }
        if ($embeddedHash -ne (Get-FileHash -LiteralPath $archive).Hash) { throw 'EXE and ZIP payloads differ.' }
    }
    if ($WriteChecksums) {
        @($setup, $archive) | ForEach-Object {
            '{0}  {1}' -f (Get-FileHash -LiteralPath $_).Hash.ToLowerInvariant(), (Split-Path -Leaf $_)
        } | Set-Content -LiteralPath (Join-Path $artifacts 'SHA256SUMS.txt') -Encoding ASCII
    }
    Write-Host 'PASS: standalone x64 artifact smoke checks.'
} finally {
    if (Test-Path -LiteralPath $scratch) { Remove-Item -LiteralPath $scratch -Recurse -Force }
}
