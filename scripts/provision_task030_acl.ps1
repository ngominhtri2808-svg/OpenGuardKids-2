param(
    [Parameter(Mandatory = $true)]
    [string]$ChildAccount
)

$ErrorActionPreference = 'Stop'
$dataRoot = Join-Path $env:ProgramData 'OpenGuardKids'
$ipcRoot = Join-Path $dataRoot 'IPC'
$tokenFile = Join-Path $ipcRoot 'tray.token'
$labApps = Join-Path $dataRoot 'LabApps'

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Mở PowerShell bằng Run as Administrator rồi chạy lại script.'
}

$childSid = (New-Object Security.Principal.NTAccount($ChildAccount)).Translate([Security.Principal.SecurityIdentifier]).Value
$adminMembers = Get-LocalGroupMember -SID 'S-1-5-32-544'
if ($adminMembers.SID.Value -contains $childSid) {
    throw "Tài khoản thử '$ChildAccount' thuộc Administrators; hãy chọn tài khoản thường."
}

New-Item -ItemType Directory -Force -Path $dataRoot, $ipcRoot, $labApps | Out-Null

& icacls.exe $dataRoot /inheritance:r | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không thể bỏ ACL kế thừa cũ khỏi ProgramData.' }
& icacls.exe $dataRoot /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không đặt được ACL cho thư mục ProgramData.' }
& icacls.exe $dataRoot /grant '*S-1-5-32-545:(X)' | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không cấp quyền traverse cho tài khoản chuẩn.' }
& icacls.exe (Join-Path $dataRoot '*') /reset /T /C | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không thể đặt lại ACL kế thừa cũ trong kho.' }
& icacls.exe $dataRoot /setowner '*S-1-5-32-544' /T /C | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không đặt được owner Administrators cho kho cục bộ.' }

& icacls.exe $ipcRoot /inheritance:r /remove:g '*S-1-5-32-545' /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "*${childSid}:(OI)(CI)RX" | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không đặt được ACL cho thư mục IPC.' }

if (-not (Test-Path -LiteralPath $tokenFile)) {
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 32
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    [IO.File]::WriteAllText($tokenFile, [Convert]::ToBase64String($bytes), [Text.Encoding]::ASCII)
}

& icacls.exe $tokenFile /inheritance:r /remove:g '*S-1-5-32-545' /grant:r '*S-1-5-18:F' '*S-1-5-32-544:F' "*${childSid}:R" | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không đặt được ACL cho IPC token.' }
& icacls.exe $labApps /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "*${childSid}:(OI)(CI)RX" | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Không đặt được ACL cho ứng dụng thử.' }
[IO.File]::WriteAllText((Join-Path $dataRoot 'child-account.sid'), $childSid, [Text.Encoding]::ASCII)

& icacls.exe $dataRoot /verify /T | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Xác minh ACL kho cục bộ thất bại.' }
& icacls.exe $ipcRoot /verify /T | Out-Host
if ($LASTEXITCODE -ne 0) { throw 'Xác minh ACL IPC thất bại.' }

Write-Host "Provisioned ACL and IPC token for standard account $ChildAccount."
Write-Host 'No SQLite database was initialized; that is a separate TASK-031 step.'
Write-Host 'The token is kept unchanged if it already exists. Do not print or share it.'
