$ErrorActionPreference = 'Stop'
$keyName = 'OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64'
$idName = 'OPENGUARD_POLICY_SIGNING_KEY_ID'
$privateKeyB64 = [Environment]::GetEnvironmentVariable($keyName, 'User')
$keyId = [Environment]::GetEnvironmentVariable($idName, 'User')

if (-not $privateKeyB64 -and -not $keyId) {
    $privateKeyB64 = (& .\.venv\Scripts\python.exe -c "import base64; from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey; from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption; key=Ed25519PrivateKey.generate(); print(base64.b64encode(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())).decode('ascii'))").Trim()
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($privateKeyB64)) { throw 'Không tạo được khóa Ed25519.' }
    $keyId = 'openguard-lab-ed25519-v1'
    [Environment]::SetEnvironmentVariable($keyName, $privateKeyB64, 'User')
    [Environment]::SetEnvironmentVariable($idName, $keyId, 'User')
    Write-Host 'Đã tạo khóa ký policy Ed25519 và lưu trong biến môi trường User; không in khóa ra.'
} elseif (-not $privateKeyB64 -or -not $keyId) {
    throw 'Chỉ có một trong hai biến khóa ký; dừng để tránh thay nhầm khóa hiện có.'
} else {
    Write-Host 'Đã có khóa ký policy; giữ nguyên, không tạo khóa mới.'
}

$privateKeyB64 = $null
$keyId = $null
