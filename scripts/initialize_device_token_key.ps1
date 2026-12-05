$ErrorActionPreference = 'Stop'
$keyName = 'OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64'
$key = [Environment]::GetEnvironmentVariable($keyName, 'User')

if (-not $key) {
    $bytes = New-Object byte[] 32
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $key = [Convert]::ToBase64String($bytes)
    [Environment]::SetEnvironmentVariable($keyName, $key, 'User')
    [Array]::Clear($bytes, 0, $bytes.Length)
    Write-Host 'Đã tạo device-token signing key cho môi trường lab và lưu ở biến môi trường User; không in khóa.'
} else {
    Write-Host 'Đã có device-token signing key; giữ nguyên khóa hiện tại.'
}

$env:OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64 = $key
$key = $null
Write-Host 'Đã nạp cấu hình vào PowerShell hiện tại. Khởi động API từ cửa sổ này để API nhận khóa.'
