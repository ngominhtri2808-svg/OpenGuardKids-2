# Loaded from the protected setup staging directory by install_agent.ps1.
function Invoke-AgentCommand([string]$Python, [string[]]$Arguments) {
    & $Python -m app.windows_service @Arguments
    if ($LASTEXITCODE -ne 0) { throw "OpenGuard Kids: thao tác $($Arguments[0]) thất bại (mã $LASTEXITCODE)." }
}

function Start-StandaloneService([string]$Name) {
    Start-Service -Name $Name
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        $registered = Get-CimInstance Win32_Service -Filter "Name='$Name'"
        $listener = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort 45731 -State Listen -ErrorAction SilentlyContinue
        if ($registered.State -eq 'Running' -and $registered.ProcessId -in $listener.OwningProcess) { return }
        if ($registered.State -eq 'Stopped') { break }
        Start-Sleep -Seconds 1
    }
    throw 'Service chưa mở kênh cục bộ. Xem sự kiện OpenGuard Kids trong Event Viewer.'
}

function Get-KeptAccount([string]$DataRoot) {
    # Trả về tài khoản của trẻ nếu dữ liệu để lại còn đủ để dùng tiếp.
    foreach ($name in 'device-enrollment.dpapi', 'policy-trust.json', 'child-account.sid') {
        if (-not (Test-Path -LiteralPath (Join-Path $DataRoot $name) -PathType Leaf)) { return }
    }
    try {
        $sid = New-Object Security.Principal.SecurityIdentifier ([IO.File]::ReadAllText((Join-Path $DataRoot 'child-account.sid')).Trim())
        $account = $sid.Translate([Security.Principal.NTAccount]).Value
    } catch { return }
    if (-not (Get-ChildAccountProblem $account)) { return $account }
}

function Read-KeptData([string]$DataRoot) {
    # Dữ liệu của lần cài trước: trả về tài khoản để dùng tiếp, hoặc xóa để ghép mới.
    if ((Get-Item -LiteralPath $DataRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'ProgramData\OpenGuardKids là một liên kết. Không cài để tránh ghi nhầm chỗ.'
    }
    foreach ($name in 'dns-ipv4-backup.json', 'browser-dns-backup.json') {
        if (Test-Path -LiteralPath (Join-Path $DataRoot $name)) {
            throw "Lần gỡ trước chưa trả xong cài đặt mạng của Windows ($name). Chưa cài để không mất bản ghi này."
        }
    }
    $account = Get-KeptAccount $DataRoot
    if ($account) {
        Write-Host "Máy này còn dữ liệu OpenGuard của lần cài trước, cho tài khoản $account."
        Write-Host 'Dùng tiếp thì không cần mã ghép mới. Nếu đã bấm "Gỡ máy" trên trang phụ huynh, hãy chọn k để ghép lại.'
        if (Read-SetupYesNo 'Dùng tiếp dữ liệu cũ?') { return $account }
    } else {
        Write-Host 'Máy này còn dữ liệu OpenGuard của lần cài trước nhưng không đủ để dùng tiếp.'
    }
    if (-not (Read-SetupYesNo 'Xóa dữ liệu cũ trên máy này để cài và ghép mới? Không khôi phục được.')) { throw 'Đã hủy cài đặt.' }
    Remove-Item -LiteralPath $DataRoot -Recurse -Force
}

function Install-StandaloneAgent([string]$SourceRoot) {
    if ([int](Get-CimInstance Win32_OperatingSystem).BuildNumber -lt 19045 -or
        @(Get-CimInstance Win32_Processor | Where-Object Architecture -ne 9).Count) {
        throw 'Bản cài này yêu cầu Windows 10 22H2 hoặc Windows 11 trên Intel/AMD x64.'
    }
    $serviceName = 'OpenGuardKidsLearningService'
    $installRoot = Join-Path $env:ProgramFiles 'OpenGuardKids'
    $dataRoot = Join-Path $env:ProgramData 'OpenGuardKids'
    $python = Join-Path $installRoot 'runtime\python.exe'
    $serviceHost = Join-Path $installRoot 'runtime\pythonservice.exe'
    $uninstall = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OpenGuardKids'
    $programs = [Environment]::GetFolderPath('CommonPrograms')
    $linkFile = Join-Path $programs 'OpenGuard Kids.lnk'
    $desktopLink = Join-Path ([Environment]::GetFolderPath('CommonDesktopDirectory')) 'OpenGuard Kids.lnk'
    $service = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
    $upgrade = $null -ne $service
    if ($upgrade) {
        if ($service.PathName.Trim('"') -ne $serviceHost -or
            $service.StartName -notin @('LocalSystem', 'NT AUTHORITY\SYSTEM') -or
            -not (Test-Path -LiteralPath $uninstall)) {
            throw 'Bản cài cũ cần được gỡ hoặc nâng cấp theo sổ tay VM trước.'
        }
        if (-not (Read-SetupYesNo 'Cập nhật hoặc sửa bản x64 hiện có, giữ dữ liệu ghép đôi?')) { throw 'Đã hủy cài đặt.' }
    } else {
        if ((Test-Path -LiteralPath $installRoot) -or
            (Test-Path -LiteralPath $uninstall) -or (Test-Path -LiteralPath $linkFile) -or
            (Get-ScheduledTask -TaskName 'OpenGuard Kids Tray' -ErrorAction SilentlyContinue)) {
            throw 'Bản OpenGuard Kids trước chưa được gỡ hết. Gỡ bằng Settings > Apps rồi chạy lại bộ cài.'
        }
        $keptAccount = if (Test-Path -LiteralPath $dataRoot) { Read-KeptData $dataRoot }
        if ($keptAccount) {
            $answers = [pscustomobject]@{ ChildAccount = $keptAccount }
        } else {
            $packagedPython = Join-Path $SourceRoot 'runtime\python.exe'
            $answers = Read-SetupAnswers @($env:OPENGUARD_SETUP_FOLDER, (Get-Location).ProviderPath) -PackagedRuntime $packagedPython
        }
        $addDesktop = -not (Test-Path -LiteralPath $desktopLink) -and (Read-SetupYesNo 'Tạo lối tắt trên Desktop?')
    }

    $pending = Join-Path $SourceRoot 'pending'
    New-Item -Path $pending -ItemType Directory | Out-Null
    foreach ($folder in 'app', 'catalogs', 'runtime') {
        Copy-Item -LiteralPath (Join-Path $SourceRoot $folder) -Destination $pending -Recurse
    }
    foreach ($file in 'uninstall_agent.ps1', 'lab_dns.ps1') {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $pending
    }
    $pendingPython = Join-Path $pending 'runtime\python.exe'
    & $pendingPython -I -c 'import tkinter, win32crypt, servicemanager, sqlite3; from app import windows_service, tray_agent; tkinter.Tcl().eval(''info patchlevel'')'
    if ($LASTEXITCODE -ne 0) { throw 'Không thể khởi chạy runtime x64 đóng gói.' }

    $previous = Join-Path $env:ProgramFiles ('OpenGuardKids-Previous-' + [guid]::NewGuid().ToString('N'))
    $stopped = $false
    $moved = $false
    $promoted = $false
    $createdData = $false
    $paired = $false
    try {
        if ($upgrade) {
            Stop-Service -Name $serviceName
            $stopped = $true
            Stop-ScheduledTask -TaskName 'OpenGuard Kids Tray' -ErrorAction SilentlyContinue
            Stop-StandaloneTray $installRoot
            if (Test-Path -LiteralPath (Join-Path $dataRoot 'dns-ipv4-backup.json')) {
                throw 'DNS chưa được khôi phục, chưa cập nhật runtime.'
            }
            [IO.Directory]::Move($installRoot, $previous)
            $moved = $true
        }
        [IO.Directory]::Move($pending, $installRoot)
        $promoted = $true
        if (-not $upgrade) {
            if (-not $keptAccount) {
                # Create with a protected DACL before writing any credentials or provisioning IPC.
                $acl = New-Object Security.AccessControl.DirectorySecurity
                $acl.SetSecurityDescriptorSddlForm('O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)')
                $pendingData = Join-Path $env:ProgramData ('OpenGuardKids-New-' + [guid]::NewGuid().ToString('N'))
                [IO.Directory]::CreateDirectory($pendingData, $acl) | Out-Null
                [IO.Directory]::Move($pendingData, $dataRoot)
                $createdData = $true
            }
            & (Join-Path $PSScriptRoot 'provision_task030_acl.ps1') -ChildAccount $answers.ChildAccount
            if (-not $keptAccount) {
                Copy-Item -LiteralPath $answers.PolicyTrustFile -Destination (Join-Path $dataRoot 'policy-trust.json')
                if ($answers.ServerCaFile) {
                    Copy-Item -LiteralPath $answers.ServerCaFile -Destination (Join-Path $dataRoot 'server-ca.pem')
                }
            }
            Invoke-AgentCommand $python @('install')
            Register-TrayAtSignIn -Account $answers.ChildAccount -InstallRoot $installRoot -PackagedRuntime
            $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($linkFile)
            $shortcut.TargetPath = Join-Path $installRoot 'runtime\pythonw.exe'
            $shortcut.Arguments = '"' + (Join-Path $installRoot 'app\tray_agent.py') + '"'
            $shortcut.IconLocation = Join-Path $installRoot 'app\openguard.ico'
            $shortcut.WorkingDirectory = $installRoot
            $shortcut.Save()
            if ($addDesktop) { Copy-Item -LiteralPath $linkFile -Destination $desktopLink }
            $ps = Join-Path $PSHOME 'powershell.exe'
            $removeCommand = '"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}" -Standalone' -f $ps,
                (Join-Path $installRoot 'uninstall_agent.ps1')
            New-Item -Path $uninstall | Out-Null
            $values = @{
                DisplayName = 'OpenGuard Kids x64 (Alpha)'
                DisplayVersion = '0.1.0'
                Publisher = 'OpenGuard Kids'
                InstallLocation = $installRoot
                DisplayIcon = (Join-Path $installRoot 'app\openguard.ico')
                UninstallString = $removeCommand
            }
            foreach ($value in $values.GetEnumerator()) {
                New-ItemProperty -Path $uninstall -Name $value.Key -Value $value.Value -PropertyType String | Out-Null
            }
            New-ItemProperty -Path $uninstall -Name NoModify -Value 1 -PropertyType DWord | Out-Null
            if (-not $keptAccount) {
                Start-StandaloneService $serviceName
                Stop-Service -Name $serviceName
                $pairArgs = @('pair', $answers.ServerOrigin.AbsoluteUri, $answers.CertificatePin)
                if ($answers.DnsUpstream) { $pairArgs += $answers.DnsUpstream }
                Invoke-AgentCommand $python $pairArgs
                $paired = $true
            }
        }
        Start-StandaloneService $serviceName
        $task = Get-ScheduledTask -TaskName 'OpenGuard Kids Tray'
        if ($task.State -ne 'Running') {
            try { Start-ScheduledTask -InputObject $task } catch { Write-Host 'Tray sẽ mở ở lần đăng nhập tiếp theo.' }
        }
        if ($moved) {
            Remove-Item -LiteralPath $previous -Recurse -Force -ErrorAction Continue
        }
    } catch {
        if ($upgrade) {
            if ($promoted) {
                Stop-Service -Name $serviceName -ErrorAction SilentlyContinue
                [IO.Directory]::Move($installRoot, (Join-Path $SourceRoot 'failed'))
            }
            if ($moved) { [IO.Directory]::Move($previous, $installRoot) }
            if ($stopped -and $service.State -eq 'Running') {
                Start-Service -Name $serviceName
                Start-ScheduledTask -TaskName 'OpenGuard Kids Tray' -ErrorAction SilentlyContinue
            }
        } elseif ($paired) {
            Write-Host 'Đã ghép đôi. Chạy lại bộ cài để sửa runtime hoặc xem lỗi service trong Event Viewer.'
        } elseif ($promoted) {
            & (Join-Path $installRoot 'uninstall_agent.ps1') -Standalone -Rollback
            if ($createdData) {
                # Quarantine only the directory created by this setup attempt.
                Rename-Item -LiteralPath $dataRoot -NewName ('OpenGuardKids-Incomplete-' + [guid]::NewGuid().ToString('N'))
            }
        }
        throw
    }
}

function Stop-StandaloneTray([string]$InstallRoot) {
    $trayPath = Join-Path $InstallRoot 'runtime\pythonw.exe'
    $scriptPath = Join-Path $InstallRoot 'app\tray_agent.py'
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
        Where-Object { $_.ExecutablePath -eq $trayPath -and $_.CommandLine -and $_.CommandLine.Contains('"' + $scriptPath + '"') } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
