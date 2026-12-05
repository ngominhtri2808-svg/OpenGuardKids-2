$ErrorActionPreference = 'Stop'
$dataRoot = Join-Path $env:ProgramData 'OpenGuardKids'
$ipcRoot = Join-Path $dataRoot 'IPC'
$tokenFile = Join-Path $ipcRoot 'tray.token'
$probeFile = Join-Path $dataRoot ('.acl-probe-' + [Guid]::NewGuid().ToString('N') + '.tmp')

if (-not (Test-Path -LiteralPath $dataRoot -PathType Container)) {
    throw 'TASK-030 ACL kho chưa được provision.'
}
if (-not (Test-Path -LiteralPath $tokenFile -PathType Leaf)) {
    throw 'Không tìm thấy IPC token; chạy provision_task030_acl.ps1 trước.'
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$sid = $identity.User.Value
$adminMembers = Get-LocalGroupMember -SID 'S-1-5-32-544'
$isAdminMember = $adminMembers.SID.Value -contains $sid
$isElevated = ([Security.Principal.WindowsPrincipal]$identity).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)

if ($isAdminMember) {
    if (-not $isElevated) {
        throw 'Tài khoản thuộc Administrators; hãy chạy verifier bằng PowerShell Run as Administrator.'
    }
    [IO.File]::WriteAllText($probeFile, 'acl verification')
    Remove-Item -LiteralPath $probeFile -Force
    Write-Host 'Administrator can create and remove a probe file: PASS'
} else {
    $tokenStream = [IO.File]::OpenRead($tokenFile)
    $tokenStream.Dispose()
    Write-Host 'Standard account can read IPC token (token contents not displayed): PASS'

    try {
        [IO.File]::WriteAllText($probeFile, 'acl verification')
        Remove-Item -LiteralPath $probeFile -Force
    } catch [UnauthorizedAccessException] {
        Write-Host 'Standard account cannot write to ProgramData store: PASS'
        exit 0
    }
    throw 'Standard account unexpectedly wrote to the ProgramData store.'
}
