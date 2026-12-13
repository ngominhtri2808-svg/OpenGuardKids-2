[CmdletBinding()]
param([switch]$Standalone, [switch]$Rollback)

$ErrorActionPreference = 'Stop'
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    if ($Standalone -and -not $Rollback) {
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Standalone' -f $PSCommandPath
        $elevated = Start-Process -FilePath (Join-Path $PSHOME 'powershell.exe') -Verb RunAs -ArgumentList $arguments -PassThru -Wait
        exit $elevated.ExitCode
    }
    throw 'Chạy PowerShell Administrator trong VM lab.'
}
if (-not $Standalone -and (Get-CimInstance Win32_ComputerSystem).Model -ne 'Virtual Machine') {
    throw 'Script dành cho VM Hyper-V lab.'
}
$serviceName = 'OpenGuardKidsLearningService'
$installRoot = Join-Path $env:ProgramFiles 'OpenGuardKids'
if ($Standalone) {
    if ($PSScriptRoot -ne $installRoot -or
        ((Get-Item -LiteralPath $installRoot).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Chạy trình gỡ bản x64 từ thư mục cài đặt trong Program Files.'
    }
    $registered = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
    if ($registered -and $registered.PathName.Trim('"') -ne (Join-Path $installRoot 'runtime\pythonservice.exe')) {
        throw 'Service thuộc bản cài khác.'
    }
}
$dnsBackup = Join-Path $env:ProgramData 'OpenGuardKids\dns-ipv4-backup.json'
$service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
if ($service) {
    # Dừng trước: service đang chạy sẽ tự bật lại lọc web.
    if ($service.Status -ne 'Stopped') { Stop-Service -InputObject $service -ErrorAction Stop }
}
if (Test-Path -LiteralPath $dnsBackup) {
    & (Join-Path $PSScriptRoot 'lab_dns.ps1') -Mode Restore -Standalone:$Standalone
}
if (Test-Path -LiteralPath $dnsBackup) { throw 'Chưa trả được DNS cũ của Windows. Xem dns-ipv4-backup.json trong ProgramData\OpenGuardKids.' }
if ($service) {
    & sc.exe delete $serviceName
    if ($LASTEXITCODE -ne 0) { throw 'Không gỡ được service khỏi Windows.' }
}
Get-ScheduledTask -TaskName 'OpenGuard Kids Tray' -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false
Remove-Item -LiteralPath 'HKLM:\SOFTWARE\Classes\AppUserModelId\OpenGuardKids.Tray' -Recurse -ErrorAction SilentlyContinue
if ($Standalone) {
    $trayPath = Join-Path $installRoot 'runtime\pythonw.exe'
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
        Where-Object { $_.ExecutablePath -eq $trayPath } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
    Set-Location -LiteralPath $env:WINDIR
    Remove-Item -LiteralPath $installRoot -Recurse -Force
    $link = Join-Path ([Environment]::GetFolderPath('CommonPrograms')) 'OpenGuard Kids.lnk'
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
    $desktopLink = Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'OpenGuard Kids.lnk'
    if (Test-Path -LiteralPath $desktopLink) {
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($desktopLink)
        if ($shortcut.TargetPath -eq $trayPath) { Remove-Item -LiteralPath $desktopLink }
    }
    $entry = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OpenGuardKids'
    if (Test-Path -LiteralPath $entry) { Remove-Item -LiteralPath $entry -Recurse }
    if (-not $Rollback) { Write-Host 'Đã gỡ ứng dụng. Dữ liệu ghép đôi được giữ trong ProgramData.' }
    return
}
Write-Host 'DNS của Windows đã trở về cấu hình trước khi cài.'
Write-Host 'Service và tác vụ mở tray đã gỡ. Nếu từng chạy --enable-startup, dùng --disable-startup trong phiên đã đăng ký tray để gỡ tự khởi động.'
Write-Host 'Mã đã cài và kho ProgramData được giữ để kiểm tra hoặc cài lại có kiểm soát.'
