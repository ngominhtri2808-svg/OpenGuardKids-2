[CmdletBinding(DefaultParameterSetName = 'Manual')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Manual')][string]$ChildAccount,
    [Parameter(Mandatory = $true, ParameterSetName = 'Manual')][uri]$ServerOrigin,
    [Parameter(Mandatory = $true, ParameterSetName = 'Manual')][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$CertificatePin,
    [Parameter(Mandatory = $true, ParameterSetName = 'Manual')][string]$PolicyTrustFile,
    [string]$ServerCaFile,
    [string]$DnsUpstream,
    [Parameter(Mandatory = $true, ParameterSetName = 'Interactive')][switch]$InteractiveSetup,
    [Parameter(Mandatory = $true, ParameterSetName = 'Manual')][string]$PythonExecutable,
    [Parameter(Mandatory = $true, ParameterSetName = 'Prepared')][switch]$PreparedLab,
    [Parameter(Mandatory = $true, ParameterSetName = 'Standalone')][switch]$StandaloneSetup
)

$ErrorActionPreference = 'Stop'

function Update-PreparedApp([string]$PackageRoot, [string]$InstallRoot, [string]$ServiceName) {
    $suffix = [guid]::NewGuid().ToString('N')
    $pendingApp = Join-Path $InstallRoot "app-pending-$suffix"
    $previousApp = "app-before-$suffix"
    Copy-Item -LiteralPath (Join-Path $PackageRoot 'app') -Destination $pendingApp -Recurse
    if ((Get-Service -Name $ServiceName).Status -ne 'Stopped') {
        throw 'Service đã khởi động lại. Dừng service trước khi cập nhật.'
    }
    Rename-Item -LiteralPath (Join-Path $InstallRoot 'app') -NewName $previousApp
    try {
        Rename-Item -LiteralPath $pendingApp -NewName 'app'
    } catch {
        Rename-Item -LiteralPath (Join-Path $InstallRoot $previousApp) -NewName 'app'
        throw
    }
    return $previousApp
}

function Register-TrayAtSignIn([string]$Account, [string]$InstallRoot, [switch]$PackagedRuntime) {
    # Mở biểu tượng khay khi tài khoản của trẻ đăng nhập, với quyền thường.
    $user = (New-Object Security.Principal.NTAccount($Account)).Translate(
        [Security.Principal.SecurityIdentifier]).Translate([Security.Principal.NTAccount]).Value
    $windowless = if ($PackagedRuntime) { 'runtime\pythonw.exe' } else { '.venv\Scripts\pythonw.exe' }
    $action = New-ScheduledTaskAction -Execute (Join-Path $InstallRoot $windowless) `
        -Argument ('"{0}" --autostart' -f (Join-Path $InstallRoot 'app\tray_agent.py'))
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -Priority 4
    Register-ScheduledTask -TaskName 'OpenGuard Kids Tray' -Force -Action $action -Settings $settings `
        -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $user) `
        -Principal (New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited) `
        -Description 'Hiện biểu tượng OpenGuard Kids khi tài khoản của trẻ đăng nhập.' | Out-Null
    # Tên và biểu tượng Windows hiện trên thông báo của tray (APP_USER_MODEL_ID trong tray_agent.py).
    $identity = 'HKLM:\SOFTWARE\Classes\AppUserModelId\OpenGuardKids.Tray'
    New-Item -Path $identity -Force | Out-Null
    New-ItemProperty -Path $identity -Name 'DisplayName' -Value 'OpenGuard Kids' -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $identity -Name 'IconUri' -Value (Join-Path $InstallRoot 'app\openguard.ico') -PropertyType String -Force | Out-Null
}

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Chạy bộ cài bằng PowerShell Administrator trong VM lab.'
}
$sourceRoot = Split-Path -Parent $PSScriptRoot
if ($StandaloneSetup) {
    . (Join-Path $PSScriptRoot 'setup_questions.ps1')
    . (Join-Path $PSScriptRoot 'install_standalone.ps1')
    Install-StandaloneAgent -SourceRoot $sourceRoot
    return
}
if ((Get-CimInstance Win32_ComputerSystem).Model -ne 'Virtual Machine') {
    throw 'Bộ cài này dành cho VM Hyper-V lab.'
}
if ($PreparedLab) {
    $settings = Get-Content -LiteralPath (Join-Path $sourceRoot 'vm-lab/setup.json') -Raw | ConvertFrom-Json
    if ($settings.ComputerName -ne $env:COMPUTERNAME -or $settings.CertificatePin -notmatch '^[A-Fa-f0-9]{64}$') {
        throw 'Gói cấu hình này thuộc một máy ảo lab khác hoặc chứa mã chứng chỉ không hợp lệ.'
    }
    $ChildAccount = $settings.ChildAccount
    $ServerOrigin = [uri]$settings.ServerOrigin
    $CertificatePin = $settings.CertificatePin
    $PythonExecutable = Join-Path $env:ProgramFiles 'Python314\python.exe'
    $PolicyTrustFile = Join-Path $sourceRoot 'vm-lab/policy-trust.json'
    $ServerCaFile = Join-Path $sourceRoot 'vm-lab/server-cert.pem'
} elseif ($InteractiveSetup) {
    if (Test-Path -LiteralPath (Join-Path $env:ProgramData 'OpenGuardKids\device-enrollment.dpapi')) {
        throw 'Máy này đã cài và ghép đôi OpenGuard Kids. Bộ cài sạch không ghi đè: dùng gói cập nhật, hoặc gỡ bản cũ theo hướng dẫn trước.'
    }
    . (Join-Path $PSScriptRoot 'setup_questions.ps1')
    # AgentSetup.exe cho biết thư mục chứa nó, nơi thường để sẵn hai file công khai của máy chủ.
    $answers = Read-SetupAnswers @($env:OPENGUARD_SETUP_FOLDER, (Get-Location).ProviderPath)
    $ChildAccount = $answers.ChildAccount
    $ServerOrigin = $answers.ServerOrigin
    $CertificatePin = $answers.CertificatePin
    $PolicyTrustFile = $answers.PolicyTrustFile
    $PythonExecutable = $answers.PythonExecutable
    $ServerCaFile = $answers.ServerCaFile
    $DnsUpstream = $answers.DnsUpstream
}
if ($ServerOrigin.Scheme -ne 'https' -or $ServerOrigin.PathAndQuery -ne '/' -or
    $ServerOrigin.UserInfo -or $ServerOrigin.Fragment) {
    throw 'Chỉ định địa chỉ HTTPS gốc của máy chủ lab.'
}

$installRoot = Join-Path $env:ProgramFiles 'OpenGuardKids'
$dataRoot = Join-Path $env:ProgramData 'OpenGuardKids'
$serviceName = 'OpenGuardKidsLearningService'
$basePython = (Resolve-Path -LiteralPath $PythonExecutable).Path
$protectedPrefix = [IO.Path]::GetFullPath($env:ProgramFiles).TrimEnd('\') + '\'
if (-not $basePython.StartsWith($protectedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Chọn Python x64 đã được cài cho mọi người dùng trong Program Files.'
}
$paired = Test-Path -LiteralPath (Join-Path $dataRoot 'device-enrollment.dpapi')
$serviceKey = "SYSTEM\CurrentControlSet\Services\$serviceName"
$serviceCommand = 'install'
if (Get-Service -Name $serviceName -ErrorAction SilentlyContinue) {
    $registered = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
    $pythonClass = (Get-Item -LiteralPath ("HKLM:\$serviceKey\PythonClass")).GetValue('')
    $knownClass = $pythonClass -eq 'app.windows_service.OpenGuardKidsService' -or
        $pythonClass -match '^[A-Za-z]:\\(?:[^\\]+\\)*app\\windows_service\.OpenGuardKidsService$'
    if ($registered.State -ne 'Stopped') {
        throw 'Dừng OpenGuard Kids Service trước khi chạy bộ cài.'
    }
    if ($registered.StartName -notin @('LocalSystem', 'NT AUTHORITY\SYSTEM')) {
        throw 'Service OpenGuard Kids đang dùng tài khoản khác LocalSystem.'
    }
    if (-not $knownClass) {
        throw 'Không nhận diện được lớp Python của service OpenGuard Kids cũ.'
    }
    $serviceCommand = 'update'
}
$trustPath = (Resolve-Path -LiteralPath $PolicyTrustFile).Path
if ($ServerCaFile) { $caPath = (Resolve-Path -LiteralPath $ServerCaFile).Path }
& $basePython -c 'import sys, tkinter; sys.exit(not (sys.version_info >= (3, 11) and sys.maxsize > 0xFFFFFFFF))'
if ($LASTEXITCODE -ne 0) { throw 'Cần Python 3.11+ x64 và Tkinter.' }

$agentPython = Join-Path $installRoot '.venv\Scripts\python.exe'
if ($paired) {
    if (-not $PreparedLab -or $serviceCommand -ne 'update' -or $DnsUpstream) {
        throw 'VM đã ghép đôi. Chỉ dùng gói chuẩn bị cho cùng máy chủ và tài khoản lab để cập nhật.'
    }
    $installedServiceHost = Join-Path $installRoot '.venv\Scripts\pythonservice.exe'
    if ($registered.PathName.Trim('"') -ne $installedServiceHost -or
        $pythonClass -ne 'app.windows_service.OpenGuardKidsService') {
        throw 'Service đang ghép đôi không trỏ đến bản cài tích hợp dự kiến.'
    }
    $installedRequirements = Get-FileHash -LiteralPath (Join-Path $installRoot 'requirements.txt')
    $incomingRequirements = Get-FileHash -LiteralPath (Join-Path $sourceRoot 'requirements.txt')
    if ($installedRequirements.Hash -ne $incomingRequirements.Hash) {
        throw 'Danh sách phụ thuộc đã thay đổi. Gói này không thể cập nhật môi trường đang cài.'
    }
    $installedSid = (Get-Content -LiteralPath (Join-Path $dataRoot 'child-account.sid') -Raw).Trim()
    $targetSid = (New-Object Security.Principal.NTAccount($ChildAccount)).Translate([Security.Principal.SecurityIdentifier]).Value
    if ($installedSid -ne $targetSid) { throw 'Gói cập nhật dùng tài khoản lab khác.' }
    & $agentPython (Join-Path $PSScriptRoot 'check_prepared_upgrade.py') $ServerOrigin.AbsoluteUri $CertificatePin $trustPath $caPath
    if ($LASTEXITCODE -ne 0) { throw 'Gói cập nhật không khớp thông tin ghép đôi hiện tại.' }

    $previousApp = Update-PreparedApp -PackageRoot $sourceRoot -InstallRoot $installRoot -ServiceName $serviceName
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'uninstall_agent.ps1') -Destination $installRoot -Force
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'lab_dns.ps1') -Destination $installRoot -Force
    Copy-Item -Path (Join-Path $sourceRoot 'catalogs/*.json') -Destination (Join-Path $installRoot 'catalogs') -Force
    Push-Location -LiteralPath $installRoot
    try {
        # Giữ nguyên nếu quản trị viên đã chọn off.
        & $agentPython -m app.windows_service set-dns-upstream default
        if ($LASTEXITCODE -ne 0) { throw 'Không bật được lọc web tự động cho thiết bị đã ghép.' }
        & $agentPython -m app.windows_service update
        if ($LASTEXITCODE -ne 0) { throw 'Không cập nhật được cấu hình khởi động lại của service.' }
    } finally {
        Pop-Location
    }
    Register-TrayAtSignIn -Account $ChildAccount -InstallRoot $installRoot
    Set-Service -Name $serviceName -StartupType Automatic
    Write-Host "Đã cập nhật agent và giữ phiên ghép đôi. Bản mã trước nằm tại $previousApp."
    Write-Host "Service tự khởi động cùng Windows, tray tự mở khi trẻ đăng nhập. Để dùng ngay, mở tray dưới tài khoản $ChildAccount rồi khởi động service."
    return
}

New-Item -ItemType Directory -Path $installRoot -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $sourceRoot 'app') -Destination $installRoot -Recurse -Force
Copy-Item -LiteralPath (Join-Path $sourceRoot 'requirements.txt') -Destination $installRoot -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'uninstall_agent.ps1') -Destination $installRoot -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'lab_dns.ps1') -Destination $installRoot -Force
New-Item -ItemType Directory -Path (Join-Path $installRoot 'catalogs') -Force | Out-Null
Copy-Item -Path (Join-Path $sourceRoot 'catalogs/*.json') -Destination (Join-Path $installRoot 'catalogs') -Force
& $basePython -m venv (Join-Path $installRoot '.venv')
if ($LASTEXITCODE -ne 0) { throw 'Không tạo được môi trường Python cho agent.' }
& $agentPython -m pip install -r (Join-Path $installRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Không cài được dependency của agent.' }
& (Join-Path $PSScriptRoot 'provision_task030_acl.ps1') -ChildAccount $ChildAccount
if ($serviceCommand -eq 'update') {
    $backup = Join-Path $dataRoot 'service-before-upgrade.reg'
    if (-not (Test-Path -LiteralPath $backup)) {
        & reg.exe export "HKLM\$serviceKey" $backup
        if ($LASTEXITCODE -ne 0) { throw 'Không sao lưu được đăng ký service trước khi nâng cấp.' }
    }
}
Copy-Item -LiteralPath $trustPath -Destination (Join-Path $dataRoot 'policy-trust.json') -Force
if ($ServerCaFile) { Copy-Item -LiteralPath $caPath -Destination (Join-Path $dataRoot 'server-ca.pem') -Force }
Push-Location -LiteralPath $installRoot
try {
    & $agentPython -m app.windows_service $serviceCommand
    if ($LASTEXITCODE -ne 0) { throw 'Cài Windows Service thất bại.' }
    $pairArguments = @('-m', 'app.windows_service', 'pair', $ServerOrigin.AbsoluteUri, $CertificatePin)
    if ($DnsUpstream) { $pairArguments += $DnsUpstream }
    & $agentPython @pairArguments
    if ($LASTEXITCODE -ne 0) {
        throw 'Ghép đôi thất bại. Service vẫn dừng; tạo mã mới trên dashboard rồi chạy lại bộ cài.'
    }
} finally {
    Pop-Location
}
Register-TrayAtSignIn -Account $ChildAccount -InstallRoot $installRoot
if ($DnsUpstream -in @('', 'auto')) {
    Write-Host 'Lọc web tự bật khi trẻ đăng nhập và có biểu tượng khay. DNS cũ của Windows được trả lại khi trẻ đăng xuất, khi service dừng và khi gỡ.'
}
Write-Host "Service đã cài và tự khởi động cùng Windows, tray tự mở khi trẻ đăng nhập. Để dùng ngay, mở tray dưới tài khoản $ChildAccount rồi khởi động service."
