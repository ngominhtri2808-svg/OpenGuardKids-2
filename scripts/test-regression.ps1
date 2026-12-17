[CmdletBinding()]
param([string]$Python, [string]$LogDirectory)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Python) { $Python = Join-Path $root '.venv\Scripts\python.exe' }
if (-not $LogDirectory) { $LogDirectory = Join-Path $root 'dist\release-regression' }
New-Item -Path $LogDirectory -ItemType Directory -Force | Out-Null
$logs = (Resolve-Path -LiteralPath $LogDirectory).ProviderPath
$pythonPath = (Resolve-Path -LiteralPath $Python).ProviderPath
$cases = Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'verify_*.py' -File
$vmOnly = @(
    'verify_task031_service_store.py',
    'verify_task032_http_csrf.py',
    'verify_task078_https_link.py'
)
$results = foreach ($case in $cases) {
    if ($case.Name -in $vmOnly) {
        [pscustomobject]@{ Test = $case.Name; Status = 'NOT RUN' }
        continue
    }
    $start = New-Object Diagnostics.ProcessStartInfo
    $start.FileName = $pythonPath
    $start.Arguments = '-X utf8 "{0}"' -f $case.FullName
    $start.WorkingDirectory = $root
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.StandardOutputEncoding = [Text.Encoding]::UTF8
    $start.StandardErrorEncoding = [Text.Encoding]::UTF8
    $start.EnvironmentVariables['PYTHONPATH'] = $root
    $start.EnvironmentVariables['OGK_TEST_EVIDENCE_DIR'] = $logs
    $process = [Diagnostics.Process]::Start($start)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $timedOut = -not $process.WaitForExit(360000)
        if ($timedOut) {
            $process.Kill()
            $process.WaitForExit()
        }
        [IO.File]::WriteAllText((Join-Path $logs ($case.BaseName + '.out.log')), $stdout.GetAwaiter().GetResult())
        [IO.File]::WriteAllText((Join-Path $logs ($case.BaseName + '.err.log')), $stderr.GetAwaiter().GetResult())
        if ($timedOut) {
            [pscustomobject]@{ Test = $case.Name; Status = 'FAIL'; Detail = 'Timeout' }
        } elseif ($process.ExitCode -eq 0) {
            [pscustomobject]@{ Test = $case.Name; Status = 'PASS' }
        } else {
            [pscustomobject]@{ Test = $case.Name; Status = 'FAIL'; Detail = "Exit $($process.ExitCode)" }
        }
    } finally {
        $process.Dispose()
    }
}
$results | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logs 'results.json') -Encoding UTF8
$results | Group-Object Status | Select-Object Name, Count | Format-Table -AutoSize
$failures = @($results | Where-Object Status -eq 'FAIL')
if ($failures.Count) {
    $failures | Format-Table -AutoSize
    if ($env:GITHUB_ACTIONS) {
        # Shown on the run page, so the cause is visible without downloading the logs.
        foreach ($failure in $failures) {
            $name = [IO.Path]::GetFileNameWithoutExtension($failure.Test)
            $lines = foreach ($kind in 'out', 'err') {
                $log = Join-Path $logs "$name.$kind.log"
                if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 20 -Encoding UTF8 }
            }
            $text = ($lines -join "`n").Replace('%', '%25').Replace("`r", '%0D').Replace("`n", '%0A')
            Write-Host "::error title=$($failure.Test)::$text"
        }
    }
    throw 'Windows regression verification failed.'
}
