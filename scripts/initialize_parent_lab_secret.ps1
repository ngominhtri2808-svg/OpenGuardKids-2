param()

$ErrorActionPreference = 'Stop'
$keyName = 'OPENGUARD_DATA_KEY_B64'
$keyIdName = 'OPENGUARD_DATA_KEY_ID'

$dataKey = [Environment]::GetEnvironmentVariable($keyName, 'Process')
if (-not $dataKey) { $dataKey = [Environment]::GetEnvironmentVariable($keyName, 'User') }
$keyId = [Environment]::GetEnvironmentVariable($keyIdName, 'Process')
if (-not $keyId) { $keyId = [Environment]::GetEnvironmentVariable($keyIdName, 'User') }

if (-not $dataKey) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $dataKey = [Convert]::ToBase64String($bytes)
    [Environment]::SetEnvironmentVariable($keyName, $dataKey, 'User')
    $keyId = 'openguard-local-data-v1'
    [Environment]::SetEnvironmentVariable($keyIdName, $keyId, 'User')
    [Array]::Clear($bytes, 0, $bytes.Length)
    Write-Host 'Đã tạo khóa dữ liệu cục bộ và lưu ở biến môi trường người dùng. Không chia sẻ khóa.'
} elseif (-not $keyId) {
    throw "Đã có $keyName nhưng thiếu $keyIdName. Dừng để tránh tự gán nhầm nhãn cho khóa dữ liệu cũ."
}

if (-not [Environment]::GetEnvironmentVariable($keyName, 'User')) {
    [Environment]::SetEnvironmentVariable($keyName, $dataKey, 'User')
}
if (-not [Environment]::GetEnvironmentVariable($keyIdName, 'User')) {
    [Environment]::SetEnvironmentVariable($keyIdName, $keyId, 'User')
}

$env:OPENGUARD_DATA_KEY_B64 = $dataKey
$env:OPENGUARD_DATA_KEY_ID = $keyId
$dataKey = $null
$keyId = $null
Write-Host 'Đã nạp cấu hình khóa vào PowerShell hiện tại; giá trị bí mật không được in ra.'
