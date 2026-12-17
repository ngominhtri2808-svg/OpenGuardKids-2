"""Check the clean installer's questions on Windows PowerShell 5.1 without installing anything."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import ssl
import subprocess
import sys
import tempfile
import threading
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from verify_task018_certificate_pin import create_certificate  # noqa: E402

from app import agent_runtime  # noqa: E402

POWERSHELL = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
CHECK = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
. (Join-Path $env:OGK_ROOT 'scripts\setup_questions.ps1')
function Expect($Condition, [string]$Message) { if (-not $Condition) { throw $Message } }
Expect (Get-ChildAccountProblem 'no-such-account-ogk') 'an unknown account was accepted'
Expect (Get-ChildAccountProblem 'SYSTEM') 'a system account was accepted'
Expect (Get-PythonProblem (Join-Path $env:OGK_TEST 'python.exe')) 'a missing Python was accepted'
Expect (Get-PythonProblem $env:OGK_OTHER_PYTHON) 'Python outside Program Files was accepted'
Expect ((Get-CertificateFilePin (Join-Path $env:OGK_TEST 'server-cert.pem')) -eq $env:OGK_PIN) 'wrong certificate fingerprint'
Expect (-not (Get-CertificateFilePin (Join-Path $env:OGK_TEST 'policy-trust.json'))) 'a non-certificate gave a fingerprint'

# A Python installed for everyone is found by itself; the newest usable one wins over a broken folder.
$realProgramFiles = $env:ProgramFiles
$env:ProgramFiles = Join-Path $env:OGK_TEST 'programs'
New-Item -ItemType Directory -Path (Join-Path $env:ProgramFiles 'Python399') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $env:ProgramFiles 'Python399\readme.txt') -Value 'no python here'
Expect (-not (Find-Python)) 'Python was found where there is none'
$link = Join-Path $env:ProgramFiles 'Python314'
New-Item -ItemType Junction -Path $link -Target $env:OGK_BASE_PYTHON | Out-Null
try { Expect ((Find-Python) -eq (Join-Path $link 'python.exe')) 'the installed Python was not found' }
finally { [IO.Directory]::Delete($link); $env:ProgramFiles = $realProgramFiles }

$script:queue = $null
function Read-Host($Prompt) {
    if (-not $script:queue.Count) { throw "Unexpected question: $Prompt" }
    $script:asked += $Prompt
    return $script:queue.Dequeue()
}
function Get-StandardAccounts { @('child') }
function Get-ChildAccountProblem([string]$Account) { if ($Account -ne 'child') { 'unknown' } }
function Find-Python { 'C:\Program Files\PythonTest\python.exe' }
function Ask([string[]]$Answers, [string]$Folder) {
    $script:asked = @()
    $script:queue = New-Object System.Collections.Queue
    $Answers | ForEach-Object { $script:queue.Enqueue($_) }
    $result = Read-SetupAnswers @($null, $Folder)
    Expect ($script:queue.Count -eq 0) "unused answers: $($script:queue.Count)"
    return $result
}
$origin = "https://127.0.0.1:$env:OGK_PORT"
# Both files are beside the installer: only the account, fingerprint, address, DNS and consent are asked.
$r = Ask @('', 'c', $origin, '', 'c') $env:OGK_TEST
Expect ($script:asked.Count -eq 5) "asked $($script:asked.Count) questions"
Expect ($r.ChildAccount -eq 'child' -and $r.CertificatePin -eq $env:OGK_PIN -and $r.DnsUpstream -eq '') 'wrong defaults'
Expect ($r.ServerOrigin -is [uri] -and $r.ServerOrigin.AbsoluteUri -eq "$origin/") 'wrong address'
Expect ((Split-Path $r.ServerCaFile -Leaf) -eq 'server-cert.pem' -and (Split-Path $r.PolicyTrustFile -Leaf) -eq 'policy-trust.json') 'files not found'
# Every answer is wrong once, and the setup is repeated once before consent.
$closed = "https://127.0.0.1:$env:OGK_CLOSED_PORT"
$spaced = (Format-Pin $env:OGK_PIN).ToUpperInvariant()
$r = Ask @('admin', 'child', 'x', 'k', 'abc', $spaced, 'http://127.0.0.1', "$origin/path", $closed, "127.0.0.1:$env:OGK_PORT",
    '127.0.0.1', '999.1.1.1', 'OFF', 'k', '', 'c', $origin, '1.1.1.1', 'c') $env:OGK_TEST
Expect ($r.DnsUpstream -eq '1.1.1.1' -and $r.CertificatePin -eq $env:OGK_PIN) 'corrected answers were lost'
# Nothing beside the installer: paths and the fingerprint can be typed.
$empty = Join-Path $env:OGK_TEST 'empty'
$r = Ask @('', 'missing.json', (Join-Path $env:OGK_TEST 'server-cert.pem'), ('"' + (Join-Path $env:OGK_TEST 'policy-trust.json') + '"'),
    (Join-Path $env:OGK_TEST 'policy-trust.json'), '', $env:OGK_PIN, $origin, 'auto', 'c') $empty
Expect (-not $r.ServerCaFile -and $r.CertificatePin -eq $env:OGK_PIN) 'typed fingerprint was not used'
# A server with another certificate is never accepted.
$script:asked = @(); $script:queue = New-Object System.Collections.Queue; $script:queue.Enqueue($origin)
$refused = $false
try { Read-ServerOrigin ('0' * 64) | Out-Null } catch { $refused = $_.Exception.Message -like 'Unexpected question*' }
Expect $refused 'a server with another certificate was accepted'

# Data kept by an uninstall: used again, replaced, or left alone. Only a temporary folder is touched.
. (Join-Path $env:OGK_ROOT 'scripts\install_standalone.ps1')
function Get-ChildAccountProblem([string]$Account) { if ($script:badAccount) { 'administrator' } }
$me = [Security.Principal.WindowsIdentity]::GetCurrent()
$kept = Join-Path $env:OGK_TEST 'kept'
function Keep([string[]]$Names) {
    if (Test-Path $kept) { Remove-Item $kept -Recurse -Force }
    New-Item -ItemType Directory (Join-Path $kept 'IPC') | Out-Null
    foreach ($name in $Names) { Set-Content (Join-Path $kept $name) 'x' }
    [IO.File]::WriteAllText((Join-Path $kept 'child-account.sid'), $me.User.Value) }
function Decide([string[]]$Answers) {
    $script:queue = New-Object System.Collections.Queue
    $Answers | ForEach-Object { $script:queue.Enqueue($_) }
    $result = try { Read-KeptData $kept } catch { "ERR $($_.Exception.Message)" }
    Expect ($script:queue.Count -eq 0) 'unused kept-data answers'
    return $result }
$full = 'device-enrollment.dpapi', 'policy-trust.json'
Keep $full
Expect ((Decide 'c') -eq $me.Name -and (Test-Path $kept)) 'kept pairing was not offered'
Expect ((Decide 'k', 'k') -like 'ERR*' -and (Test-Path $kept)) 'refusing both must change nothing'
Expect (-not (Decide 'k', 'c') -and -not (Test-Path $kept)) 'old data was not removed for a new pairing'
Keep 'policy-trust.json'
Expect (-not (Decide 'c') -and -not (Test-Path $kept)) 'incomplete data must only be offered for removal'
Keep $full; $script:badAccount = $true
Expect ((Decide 'k') -like 'ERR*') 'an account that is now an administrator must not be used again'
$script:badAccount = $false
foreach ($name in 'dns-ipv4-backup.json', 'browser-dns-backup.json') {
    Keep ($full + $name)
    $script:queue = New-Object System.Collections.Queue
    $refused = try { Read-KeptData $kept; '' } catch { $_.Exception.Message }
    Expect ($refused -like "*$name*" -and (Test-Path $kept)) 'unrestored Windows settings must stop the setup'
}
'QUESTIONS PASS'
"""


def run(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run([str(POWERSHELL), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *command],
                          env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=180)


def verify_questions(folder: Path) -> None:
    certificate, key = create_certificate(folder, "server")
    pem = certificate.read_text()
    (folder / "server-cert.pem").write_text(pem)
    (folder / "policy-trust.json").write_text(json.dumps(
        {"key_id": "setup-test", "public_key_b64": base64.b64encode(bytes(32)).decode()}))
    (folder / "empty").mkdir()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    server = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    server.handle_error = lambda *_args: None  # The installer only reads the certificate and hangs up.
    server.socket = context.wrap_socket(server.socket, server_side=True)
    closed = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    closed_port = closed.server_port
    closed.server_close()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    script = folder / "check.ps1"
    script.write_text(CHECK, encoding="utf-8-sig")
    try:
        result = run(["-File", str(script)], {
            **os.environ, "OGK_ROOT": str(ROOT), "OGK_TEST": str(folder), "OGK_PORT": str(server.server_port),
            "OGK_CLOSED_PORT": str(closed_port), "OGK_OTHER_PYTHON": sys.executable,
            "OGK_BASE_PYTHON": sys.base_prefix,
            "OGK_PIN": hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(),
        })
    finally:
        server.shutdown()
        server.server_close()
    assert "QUESTIONS PASS" in result.stdout, (result.stdout[-1500:], result.stderr[-1500:])
    print("Kept data: used again, replaced only with consent, never over unrestored settings: PASS")
    print("Files found, wrong answers asked again, other certificates refused: PASS")


def verify_no_raw_prompts() -> None:
    # Fails at the administrator or virtual machine check, before anything is changed.
    result = run(["-File", str(ROOT / "scripts/install_agent.ps1"), "-InteractiveSetup"], dict(os.environ))
    output = result.stdout + result.stderr
    assert result.returncode != 0 and "ChildAccount" not in output and "CertificatePin" not in output, output[-1500:]
    setup = (ROOT / "scripts/AgentSetup.cs").read_text(encoding="utf-8")
    assert "OPENGUARD_SETUP_FOLDER" in setup and "-InteractiveSetup" in setup
    assert "scripts/setup_questions.ps1" in (ROOT / "scripts/build_agent_package.py").read_text(encoding="utf-8")
    print("The installer no longer shows PowerShell's own parameter prompts: PASS")


def verify_pairing_retry(folder: Path) -> None:
    import win32com.shell.shell as shell

    saved: list[dict] = []
    replies: list[object] = []
    accepted = {"device_id": "d", "child_id": "c", "access_token": "a", "refresh_token": "r", "access_expires_at": "x"}

    def post(_path, _payload):
        reply = replies.pop(0)
        if isinstance(reply, int):
            raise HTTPError("https://lab.invalid/enroll", reply, "refused", {}, io.BytesIO())
        return reply

    enrollment = SimpleNamespace(
        path=folder / "absent", trust_file=None, write=saved.append,
        api=lambda *_args: SimpleNamespace(base_url="https://lab.invalid", post=post, server_key_pin="key-pin"),
    )

    def pair(answers: list[str], results: list[object]) -> str:
        replies[:] = results
        output = io.StringIO()
        with (
            patch.object(shell, "IsUserAnAdmin", lambda: True), patch.object(agent_runtime, "_load_trust", lambda _p: {}),
            patch.object(agent_runtime, "DeviceEnrollment", lambda _root: enrollment),
            patch.object(agent_runtime, "data_directory", lambda: folder),
            patch.object(agent_runtime.getpass, "getpass", lambda _p: answers.pop(0)), redirect_stdout(output),
        ):
            agent_runtime.pair_device("https://lab.invalid", "pin")
        assert not answers and not replies
        return output.getvalue()

    text = pair(["short", "AAAA2222", "BBBB3333", "CCCC4444"], [404, 410, accepted])
    assert len(saved) == 1 and saved[0]["device_id"] == "d" and saved[0]["certificate_pin"] == "key-pin"
    assert "hết hạn" in text and "AAAA2222" not in text and "BBBB3333" not in text
    try:
        pair(["DDDD5555"], [503])
    except SystemExit as exc:
        assert "503" in str(exc) and len(saved) == 1
    else:
        raise AssertionError("a server failure did not stop pairing")
    def stop(_prompt: str) -> str:
        raise KeyboardInterrupt

    with patch.object(agent_runtime.getpass, "getpass", stop), \
            patch.object(shell, "IsUserAnAdmin", lambda: True), patch.object(agent_runtime, "_load_trust", lambda _p: {}), \
            patch.object(agent_runtime, "DeviceEnrollment", lambda _root: enrollment), \
            patch.object(agent_runtime, "data_directory", lambda: folder):
        try:
            agent_runtime.pair_device("https://lab.invalid", "pin")
        except SystemExit as exc:
            assert "Đã dừng" in str(exc) and len(saved) == 1
        else:
            raise AssertionError("Ctrl+C did not stop pairing")
    print("A wrong or expired pairing code is asked again and never printed: PASS")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="ogk-setup-") as name:
        # Windows may give a short path such as RUNNER~1; PowerShell reports the long one.
        folder = Path(name).resolve()
        verify_questions(folder)
        verify_no_raw_prompts()
        verify_pairing_retry(folder)
    print("Clean setup questions verification: PASS (nothing was installed)")
