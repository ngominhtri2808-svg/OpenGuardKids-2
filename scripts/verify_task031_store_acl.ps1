$ErrorActionPreference = 'Stop'
$databasePath = Join-Path $env:ProgramData 'OpenGuardKids\agent-state.sqlite3'

$service = Get-Service -Name 'OpenGuardKidsLearningService' -ErrorAction SilentlyContinue
if ($service -and $service.Status -eq 'Running') {
    throw 'Stop the Windows service before this ACL check so a database lock is not mistaken for an ACL denial.'
}

try {
    $stream = [IO.File]::Open(
        $databasePath,
        [IO.FileMode]::Open,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )
    $stream.Dispose()
} catch [UnauthorizedAccessException] {
    Write-Host 'Standard account cannot open the ProgramData database for writing: PASS'
    exit 0
} catch [IO.IOException] {
    if ($_.Exception.HResult -eq -2147024891) {
        Write-Host 'Standard account cannot open the ProgramData database for writing: PASS'
        exit 0
    }
    if ($_.Exception -is [IO.FileNotFoundException] -or $_.Exception -is [IO.DirectoryNotFoundException]) {
        throw 'TASK-031 database not found; initialize the ProgramData store first.'
    }
    throw "Database access failed for a reason other than ACL denial: $($_.Exception.Message)"
}

throw 'Standard account unexpectedly opened the ProgramData database for writing.'
