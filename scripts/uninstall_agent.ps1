$ErrorActionPreference = 'Stop'
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Chạy PowerShell Administrator trong VM lab.'
}
if ((Get-CimInstance Win32_ComputerSystem).Model -ne 'Virtual Machine') {
    throw 'Script dành cho VM Hyper-V lab.'
}
$serviceName = 'OpenGuardKidsLearningService'
$dnsBackup = Join-Path $env:ProgramData 'OpenGuardKids\dns-ipv4-backup.json'
$service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
if ($service) {
    # Dừng trước: service đang chạy sẽ tự bật lại lọc web.
    if ($service.Status -ne 'Stopped') { Stop-Service -InputObject $service -ErrorAction Stop }
}
if (Test-Path -LiteralPath $dnsBackup) {
    & (Join-Path $PSScriptRoot 'lab_dns.ps1') -Mode Restore
}
if ($service) {
    & sc.exe delete $serviceName
    if ($LASTEXITCODE -ne 0) { throw 'Không gỡ được service khỏi Windows.' }
}
Get-ScheduledTask -TaskName 'OpenGuard Kids Tray' -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false
Remove-Item -LiteralPath 'HKLM:\SOFTWARE\Classes\AppUserModelId\OpenGuardKids.Tray' -Recurse -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath $dnsBackup) { throw 'Chưa trả được DNS cũ của Windows. Xem dns-ipv4-backup.json trong ProgramData\OpenGuardKids.' }
Write-Host 'DNS của Windows đã trở về cấu hình trước khi cài.'
Write-Host 'Service và tác vụ mở tray đã gỡ. Nếu từng chạy --enable-startup, dùng --disable-startup trong phiên đã đăng ký tray để gỡ tự khởi động.'
Write-Host 'Mã đã cài và kho ProgramData được giữ để kiểm tra hoặc cài lại có kiểm soát.'
