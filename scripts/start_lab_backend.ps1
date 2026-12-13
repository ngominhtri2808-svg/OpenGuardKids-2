param(
    [Parameter(Mandatory = $true)][string]$Certificate,
    [Parameter(Mandatory = $true)][string]$PrivateKey,
    [string]$ListenAddress = '127.0.0.1',
    [ValidateRange(1, 65535)][int]$Port = 8443,
    [string]$DatabasePath,
    [string]$PythonExecutable
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $PythonExecutable) { $PythonExecutable = Join-Path $projectRoot '.venv\Scripts\python.exe' }
$certificatePath = (Resolve-Path -LiteralPath $Certificate).Path
$privateKeyPath = (Resolve-Path -LiteralPath $PrivateKey).Path
$pythonPath = (Resolve-Path -LiteralPath $PythonExecutable).Path
$keys = @(
    'OPENGUARD_DATA_KEY_B64', 'OPENGUARD_DATA_KEY_ID',
    'OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64',
    'OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64', 'OPENGUARD_POLICY_SIGNING_KEY_ID'
)
foreach ($name in $keys) {
    $value = [Environment]::GetEnvironmentVariable($name, 'Process')
    if (-not $value) { $value = [Environment]::GetEnvironmentVariable($name, 'User') }
    if (-not $value) { throw "Thiếu cấu hình lab $name. Xem README.md để khởi tạo khóa." }
    [Environment]::SetEnvironmentVariable($name, $value, 'Process')
}
if ($DatabasePath) { $env:OPENGUARD_DB_PATH = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DatabasePath) }
& $pythonPath (Join-Path $PSScriptRoot 'run_https.py') --cert $certificatePath --key $privateKeyPath --host $ListenAddress --port $Port
exit $LASTEXITCODE
