[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Không tìm thấy Python của dự án trong .venv.' }

$email = (Read-Host 'Địa chỉ Gmail dùng để gửi thư').Trim()
if ($email -notmatch '^[A-Za-z0-9._+%-]+@gmail\.com$') { throw 'Hãy nhập địa chỉ Gmail cá nhân.' }
$port = 18446
$profile = 'vm-acceptance-' + (Get-Date -Format yyyyMMdd-HHmmss)
$certFolder = Join-Path $root ".local-certs\$profile"
$runner = Join-Path $PSScriptRoot 'run_vm_acceptance_backend.py'
$certBuilder = Join-Path $PSScriptRoot 'create_task078_lab_certificate.py'
$password = Read-Host 'Dán mật khẩu ứng dụng Google rồi nhấn Enter (mã được ẩn)' -AsSecureString
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($password)
try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer) -replace '\s', ''
    if ($plain -notmatch '^[a-zA-Z0-9]{16}$') { throw 'Mật khẩu ứng dụng cần đủ 16 ký tự.' }
    $env:OGK_MAIL_ORIGIN = "https://127.0.0.1:$port"
    $env:OGK_SMTP_HOST = 'smtp.gmail.com'
    $env:OGK_SMTP_PORT = '465'
    $env:OGK_SMTP_FROM = $email
    $env:OGK_SMTP_USERNAME = $email
    $env:OGK_SMTP_PASSWORD = $plain
    $plain = $null
    Push-Location -LiteralPath $root
    try {
        & $python $runner --profile $profile --initialize
        if ($LASTEXITCODE) { throw 'Không tạo được hồ sơ kiểm thử.' }
        & $python $certBuilder --host-ip 127.0.0.1 --output-dir $certFolder
        if ($LASTEXITCODE) { throw 'Không tạo được chứng chỉ HTTPS lab.' }
        Write-Host "Trang đăng ký: $env:OGK_MAIL_ORIGIN/auth/register"
        Write-Host 'Giữ cửa sổ này mở trong suốt lượt thử. Nhấn Ctrl+C để kết thúc.'
        & $python $runner --profile $profile --listen-address 127.0.0.1 --port $port
        if ($LASTEXITCODE) { throw 'Backend Gmail lab không khởi động được hoặc đã dừng do lỗi.' }
    } finally {
        Pop-Location
    }
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
    $password.Dispose()
    Remove-Item Env:OGK_SMTP_PASSWORD, Env:OGK_SMTP_USERNAME, Env:OGK_SMTP_FROM, Env:OGK_SMTP_PORT, Env:OGK_SMTP_HOST, Env:OGK_MAIL_ORIGIN -ErrorAction SilentlyContinue
}
