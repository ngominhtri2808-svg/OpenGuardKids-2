[CmdletBinding()]
param([switch]$Standalone, [switch]$Rollback)

$ErrorActionPreference = 'Stop'
trap {
    if (-not $Standalone -or $Rollback) { break }
    # Cửa sổ gỡ cài đặt tự đóng khi xong, nên giữ lỗi trên màn hình.
    Write-Host "Chưa gỡ xong: $($_.Exception.Message)" -ForegroundColor Yellow
    $null = Read-Host 'Nhấn Enter để đóng'
    exit 1
}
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
function Set-VietnameseConsoleFont {
    # Cửa sổ PowerShell của Windows mặc định dùng Lucida Console, phông này thiếu chữ tiếng Việt.
    try {
        Add-Type -Namespace OpenGuard -Name ConsoleFont -MemberDefinition @'
[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
public struct Info {
    public uint Size; public uint Index; public short Width; public short Height; public int Family; public int Weight;
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string Face;
}
[DllImport("kernel32.dll")] static extern System.IntPtr GetStdHandle(int id);
[DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool GetCurrentConsoleFontEx(System.IntPtr h, bool max, ref Info info);
[DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool SetCurrentConsoleFontEx(System.IntPtr h, bool max, ref Info info);
public static string Use(string face) {
    var info = new Info(); info.Size = (uint)Marshal.SizeOf(info);
    var handle = GetStdHandle(-11);
    if (!GetCurrentConsoleFontEx(handle, false, ref info)) return null;
    info.Face = face; info.Family = 54; info.Width = 0;
    SetCurrentConsoleFontEx(handle, false, ref info);
    GetCurrentConsoleFontEx(handle, false, ref info);
    return info.Face;
}
'@
        [OpenGuard.ConsoleFont]::Use('Consolas') | Out-Null
    } catch { Write-Verbose $_.Exception.Message }
}

$dataRoot = Join-Path $env:ProgramData 'OpenGuardKids'
$removeData = $false
if ($Standalone -and -not $Rollback) {
    Set-VietnameseConsoleFont
    if (Test-Path -LiteralPath $dataRoot) {
        Write-Host 'Gỡ OpenGuard Kids. Dữ liệu trên máy này gồm thông tin ghép đôi, quy tắc đã nhận và thời gian chưa gửi.'
        Write-Host 'Giữ lại thì lần cài sau có thể dùng tiếp, không cần mã ghép mới. Tài khoản phụ huynh không bị ảnh hưởng.'
        do { $answer = "$(Read-Host 'Xóa luôn dữ liệu OpenGuard trên máy này? (c = xóa, k = giữ)')".Trim().ToLowerInvariant() }
        until ($answer -in 'c', 'k', 'có', 'co', 'không', 'khong')
        $removeData = $answer -in 'c', 'có', 'co'
    }
}
$dnsBackup = Join-Path $dataRoot 'dns-ipv4-backup.json'
$service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
if ($service) {
    # Dừng trước: service đang chạy sẽ tự bật lại lọc web.
    if ($service.Status -ne 'Stopped') { Stop-Service -InputObject $service -ErrorAction Stop }
}
$browserBackup = Join-Path $dataRoot 'browser-dns-backup.json'
if ((Test-Path -LiteralPath $dnsBackup) -or (Test-Path -LiteralPath $browserBackup)) {
    & (Join-Path $PSScriptRoot 'lab_dns.ps1') -Mode Restore -Standalone:$Standalone -RemoveBrowserPolicy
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
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Set-Location -LiteralPath $env:WINDIR
    for ($attempt = 1; ; $attempt++) {
        # Windows có thể giữ file của Tray vừa đóng thêm một lát.
        try { Remove-Item -LiteralPath $installRoot -Recurse -Force; break } catch {
            if ($attempt -ge 15) { throw }
            Start-Sleep -Seconds 1
        }
    }
    $link = Join-Path ([Environment]::GetFolderPath('CommonPrograms')) 'OpenGuard Kids.lnk'
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
    $desktopLink = Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'OpenGuard Kids.lnk'
    if (Test-Path -LiteralPath $desktopLink) {
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($desktopLink)
        if ($shortcut.TargetPath -eq $trayPath) { Remove-Item -LiteralPath $desktopLink }
    }
    $entry = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OpenGuardKids'
    if (Test-Path -LiteralPath $entry) { Remove-Item -LiteralPath $entry -Recurse }
    if ($Rollback) { return }
    if ($removeData) {
        if ((Get-Item -LiteralPath $dataRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Đã gỡ ứng dụng nhưng không xóa dữ liệu: ProgramData\OpenGuardKids là một liên kết.'
        }
        Remove-Item -LiteralPath $dataRoot -Recurse -Force
        Write-Host 'Đã gỡ OpenGuard Kids và xóa dữ liệu trên máy này.'
        Write-Host 'Trên trang phụ huynh, máy này vẫn còn trong danh sách. Bấm "Gỡ máy" nếu không dùng nữa.'
    } else {
        Write-Host 'Đã gỡ OpenGuard Kids. Dữ liệu ghép đôi được giữ để cài lại sau.'
    }
    $null = Read-Host 'Nhấn Enter để đóng'
    return
}
Write-Host 'DNS của Windows đã trở về cấu hình trước khi cài.'
Write-Host 'Service và tác vụ mở tray đã gỡ. Nếu từng chạy --enable-startup, dùng --disable-startup trong phiên đã đăng ký tray để gỡ tự khởi động.'
Write-Host 'Mã đã cài và kho ProgramData được giữ để kiểm tra hoặc cài lại có kiểm soát.'
