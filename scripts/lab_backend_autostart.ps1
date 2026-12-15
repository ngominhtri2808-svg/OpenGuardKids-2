<#
.SYNOPSIS
Keeps the lab backend running whenever the current Windows user is signed in.

Install  creates a scheduled task for the current user only, without administrator rights, and starts it.
Status   shows the task, the listening process and the health check.
Stop     stops the backend until the next Install. Remove also deletes the task.
Run      is what the task calls.

The profile keys are protected for this Windows account, so the backend cannot start before sign-in.
It listens only on the given lab address.
#>
param(
    [Parameter(Mandatory = $true)][ValidateSet('Install', 'Status', 'Stop', 'Remove', 'Run')][string]$Mode,
    [Parameter(Mandatory = $true)][ValidatePattern('^vm-acceptance-\d{8}-\d{6}$')][string]$BackendProfile,
    [System.Net.IPAddress]$ListenAddress = '172.30.80.1',
    [ValidateRange(1, 65535)][int]$Port = 18444
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$taskName = 'OpenGuard Kids Lab Backend'
$python = Join-Path $projectRoot '.venv\ogk-runtime\tools\python.exe'
$runner = Join-Path $PSScriptRoot 'run_vm_acceptance_backend.py'
$logDirectory = Join-Path $projectRoot "data\$BackendProfile"

function Get-Listener {
    Get-NetTCPConnection -State Listen -LocalAddress $ListenAddress -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -First 1
}

function Stop-Backend {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    # The server runs as a child of the runner; stop only processes of this profile and port.
    Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='powershell.exe'" | Where-Object {
        $_.ProcessId -ne $PID -and $_.CommandLine -and (
            ($_.CommandLine -like '*run_vm_acceptance_backend.py*' -or $_.CommandLine -like '*run_https.py*' -or
             $_.CommandLine -like '*lab_backend_autostart.ps1*-Mode Run*') -and
            $_.CommandLine -like "*$BackendProfile*" -and $_.CommandLine -match "\b$Port\b")
    } | Sort-Object { $_.Name -ne 'powershell.exe' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

switch ($Mode) {
    'Install' {
        foreach ($path in $python, $runner, (Join-Path $projectRoot ".local-certs\$BackendProfile\backend-keys.dpapi")) {
            if (-not (Test-Path -LiteralPath $path)) { throw "Missing: $path" }
        }
        $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        $arguments = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSCommandPath`" " +
            "-Mode Run -BackendProfile $BackendProfile -ListenAddress $ListenAddress -Port $Port"
        # Task Scheduler does not restart a task whose process was closed, so look again every 5 minutes.
        # IgnoreNew makes that a no-op while the task is running.
        $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
        $again = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 5 `
            -RestartInterval (New-TimeSpan -Minutes 1)
        Register-ScheduledTask -TaskName $taskName -Force -Settings $settings `
            -Description 'Starts the OpenGuard Kids lab backend for this user. Remove with lab_backend_autostart.ps1 -Mode Remove.' `
            -Action (New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arguments -WorkingDirectory $projectRoot) `
            -Trigger $trigger, $again `
            -Principal (New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited) | Out-Null
        Start-ScheduledTask -TaskName $taskName
        "Installed '$taskName' for the current user."
    }
    'Status' {
        $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
        "task: $(if ($task) { $task.State } else { 'not installed' })"
        $listener = Get-Listener
        "listening: $([bool]$listener)$(if ($listener) { " (process $($listener.OwningProcess), since $((Get-Process -Id $listener.OwningProcess).StartTime))" })"
        $certificate = Join-Path $projectRoot ".local-certs\$BackendProfile\server-cert.pem"
        "health: $(& curl.exe --silent --max-time 5 --ssl-no-revoke --cacert $certificate "https://${ListenAddress}:$Port/health")"
    }
    'Stop' {
        Disable-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue | Out-Null
        Stop-Backend
        'Backend stopped until the next Install.'
    }
    'Remove' {
        Stop-Backend
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
        "Removed '$taskName'. Data and keys are unchanged."
    }
    'Run' {
        $log = Join-Path $logDirectory 'backend.log'
        $errorLog = Join-Path $logDirectory 'backend-error.log'
        while ($true) {
            # The Hyper-V switch may appear only some time after sign-in.
            while (-not (Get-NetIPAddress -IPAddress $ListenAddress -ErrorAction SilentlyContinue)) { Start-Sleep 3 }
            if (Get-Listener) { Start-Sleep 30; continue }
            foreach ($path in $log, $errorLog) {
                if (Test-Path -LiteralPath $path) { Move-Item -LiteralPath $path -Destination "$path.previous" -Force }
            }
            $server = Start-Process -FilePath $python -WindowStyle Hidden -PassThru -WorkingDirectory $projectRoot `
                -RedirectStandardOutput $log -RedirectStandardError $errorLog -ArgumentList @(
                    "`"$runner`"", '--profile', $BackendProfile, '--listen-address', $ListenAddress, '--port', $Port)
            $server.WaitForExit()
            Start-Sleep 10
        }
    }
}
