# Câu hỏi của bộ cài sạch. Tự tìm những gì có thể, kiểm tra ngay và cho nhập lại khi sai.
# Chỉ đọc file và mở kết nối TLS tới máy chủ đã nhập; không thay đổi Windows.

function Write-SetupProblem([string]$Text) { Write-Host "  ! $Text" -ForegroundColor Yellow }

function Read-SetupAnswer([string]$Question, [string]$Default) {
    if ($Default) { $Question = "$Question [Enter: $Default]" }
    $answer = "$(Read-Host $Question)".Trim().Trim('"').Trim()
    if ($answer) { return $answer }
    return $Default
}

function Read-SetupYesNo([string]$Question) {
    while ($true) {
        switch ((Read-SetupAnswer "$Question (c = có, k = không)").ToLowerInvariant()) {
            { $_ -in 'c', 'co', 'có', 'y', 'yes' } { return $true }
            { $_ -in 'k', 'khong', 'không', 'n', 'no' } { return $false }
        }
        Write-SetupProblem 'Gõ c hoặc k.'
    }
}

function Find-SetupFile([string[]]$Folders, [string[]]$Names) {
    foreach ($folder in $Folders) {
        foreach ($name in $Names) {
            if ($folder -and (Test-Path -LiteralPath (Join-Path $folder $name) -PathType Leaf)) {
                return (Resolve-Path -LiteralPath (Join-Path $folder $name)).ProviderPath
            }
        }
    }
}

function Get-StandardAccounts {
    try { $administrators = @((Get-LocalGroupMember -SID 'S-1-5-32-544' -ErrorAction Stop).SID.Value) } catch { $administrators = @() }
    @(Get-LocalUser | Where-Object { $_.Enabled -and $_.SID.Value -notin $administrators } | ForEach-Object Name)
}

function Get-ChildAccountProblem([string]$Account) {
    if (-not $Account) { return 'Cần nhập tên tài khoản Windows của trẻ.' }
    try {
        $sid = (New-Object Security.Principal.NTAccount($Account)).Translate([Security.Principal.SecurityIdentifier])
    } catch {
        return "Máy này không có tài khoản '$Account'."
    }
    try { $administrators = @((Get-LocalGroupMember -SID 'S-1-5-32-544' -ErrorAction Stop).SID.Value) } catch { $administrators = @() }
    if ($sid.Value -in $administrators) { return "'$Account' có quyền quản trị. Chọn tài khoản thường của trẻ." }
    if (-not $sid.IsAccountSid()) { return "'$Account' không phải tài khoản người dùng." }
}

function Get-PythonProblem([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return 'Không tìm thấy file python.exe này.' }
    $protected = [IO.Path]::GetFullPath($env:ProgramFiles).TrimEnd('\') + '\'
    if (-not [IO.Path]::GetFullPath($Path).StartsWith($protected, [StringComparison]::OrdinalIgnoreCase)) {
        return 'Cần Python cài cho mọi người dùng, nằm trong Program Files.'
    }
    & $Path -c 'import sys, tkinter; sys.exit(not (sys.version_info >= (3, 11) and sys.maxsize > 0xFFFFFFFF))'
    if ($LASTEXITCODE -ne 0) { return 'Cần Python 3.11 trở lên, bản 64-bit, có Tkinter.' }
}

function Find-Python {
    Get-ChildItem -Path (Join-Path $env:ProgramFiles 'Python3*\python.exe') -ErrorAction SilentlyContinue |
        Sort-Object { [version]('{0}.{1}' -f $_.VersionInfo.FileMajorPart, $_.VersionInfo.FileMinorPart) } -Descending |
        Where-Object { -not (Get-PythonProblem $_.FullName) } | Select-Object -First 1 -ExpandProperty FullName
}

function Get-PolicyTrustProblem([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return 'Không tìm thấy file này.' }
    try {
        $trust = Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json
        if ($trust.key_id -and [Convert]::FromBase64String($trust.public_key_b64).Length -eq 32) { return }
    } catch { }
    return 'File này không phải khoá công khai của chính sách (policy-trust.json).'
}

function Get-CertificateFilePin([string]$Path) {
    # SHA-256 của chứng chỉ đầu tiên trong file PEM; $null nếu file không đúng.
    try {
        $match = [regex]::Match([IO.File]::ReadAllText($Path), '-----BEGIN CERTIFICATE-----([\s\S]+?)-----END CERTIFICATE-----')
        if (-not $match.Success) { return }
        return Get-BytesPin ([Convert]::FromBase64String($match.Groups[1].Value))
    } catch { }
}

function Get-BytesPin([byte[]]$Bytes) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($Bytes)) -replace '-', '').ToLowerInvariant() } finally { $sha.Dispose() }
}

function Format-Pin([string]$Pin) { return ($Pin.ToLowerInvariant() -replace '(.{8})(?=.)', '$1 ') }

function Get-ServerPin([uri]$Origin) {
    # Chỉ đọc chứng chỉ máy chủ đưa ra để so sánh; không gửi dữ liệu nào.
    $client = New-Object Net.Sockets.TcpClient
    try {
        if (-not $client.ConnectAsync($Origin.Host, $Origin.Port).Wait(5000)) { throw 'timeout' }
        $client.ReceiveTimeout = 5000
        $client.SendTimeout = 5000
        $acceptToCompare = [Net.Security.RemoteCertificateValidationCallback] { $true }
        $stream = New-Object Net.Security.SslStream($client.GetStream(), $false, $acceptToCompare)
        try {
            $stream.AuthenticateAsClient($Origin.Host, $null, [Security.Authentication.SslProtocols]::Tls12, $false)
            return Get-BytesPin $stream.RemoteCertificate.GetRawCertData()
        } finally { $stream.Dispose() }
    } finally { $client.Dispose() }
}

function Read-ChildAccount {
    $accounts = @(Get-StandardAccounts)
    if ($accounts) { Write-Host "  Tài khoản thường trên máy này: $($accounts -join ', ')" }
    $default = if ($accounts.Count -eq 1) { $accounts[0] }
    while ($true) {
        $account = Read-SetupAnswer '1. Tài khoản Windows của trẻ' $default
        $problem = Get-ChildAccountProblem $account
        if (-not $problem) { return $account }
        Write-SetupProblem $problem
    }
}

function Read-PythonPath {
    $found = Find-Python
    if ($found) { Write-Host "2. Python: đã tìm thấy $found"; return $found }
    while ($true) {
        $path = Read-SetupAnswer '2. Không tự tìm thấy Python. Đường dẫn đến python.exe'
        $problem = Get-PythonProblem $path
        if (-not $problem) { return (Resolve-Path -LiteralPath $path).ProviderPath }
        Write-SetupProblem $problem
    }
}

function Read-PolicyTrust([string[]]$Folders) {
    $found = Find-SetupFile $Folders 'policy-trust.json'
    if ($found -and -not (Get-PolicyTrustProblem $found)) { Write-Host "3. Khoá chính sách: đã tìm thấy $found"; return $found }
    while ($true) {
        $path = Read-SetupAnswer '3. Đường dẫn đến file policy-trust.json lấy từ máy chủ'
        $problem = Get-PolicyTrustProblem $path
        if (-not $problem) { return (Resolve-Path -LiteralPath $path).ProviderPath }
        Write-SetupProblem $problem
    }
}

function Read-Certificate([string[]]$Folders) {
    # Trả về file chứng chỉ (có thể trống) và mã chứng chỉ đã được người cài xác nhận.
    $path = Find-SetupFile $Folders 'server-cert.pem'
    $pin = if ($path) { Get-CertificateFilePin $path }
    if ($pin) { Write-Host "4. Chứng chỉ máy chủ: đã tìm thấy $path" } else { $path = '' }
    while (-not $pin) {
        $path = Read-SetupAnswer '4. Đường dẫn đến file server-cert.pem (Enter nếu Windows đã tin cậy chứng chỉ của máy chủ)'
        if (-not $path) { break }
        if (Test-Path -LiteralPath $path -PathType Leaf) { $pin = Get-CertificateFilePin $path }
        if ($pin) { $path = (Resolve-Path -LiteralPath $path).ProviderPath } else { Write-SetupProblem 'Không đọc được chứng chỉ PEM từ đường dẫn này.' }
    }
    if ($pin) {
        Write-Host "   Mã chứng chỉ: $(Format-Pin $pin)"
        if (Read-SetupYesNo '   So với mã người quản lý máy chủ đưa cho bạn. Có giống hệt không?') {
            return [pscustomobject]@{ Path = $path; Pin = $pin }
        }
        Write-SetupProblem 'Nếu bạn không rõ mã đúng, hãy dừng (Ctrl+C) và hỏi người quản lý máy chủ.'
    }
    while ($true) {
        $typed = (Read-SetupAnswer '   Nhập mã chứng chỉ đúng (64 ký tự, có thể có dấu cách)') -replace '[\s:]', ''
        if ($typed -match '^[A-Fa-f0-9]{64}$') { return [pscustomobject]@{ Path = $path; Pin = $typed.ToLowerInvariant() } }
        Write-SetupProblem "Mã cần đúng 64 ký tự 0-9, a-f; bạn vừa nhập $($typed.Length) ký tự."
    }
}

function Read-ServerOrigin([string]$Pin, [string]$Runtime, [string]$CaFile) {
    while ($true) {
        $answer = Read-SetupAnswer '5. Địa chỉ máy chủ, ví dụ https://172.30.80.1:18444'
        if ($answer -and $answer -notmatch '^[a-z]+://') { $answer = "https://$answer" }
        $origin = $answer -as [uri]
        if (-not $answer -or -not $origin -or -not $origin.IsAbsoluteUri -or $origin.Scheme -ne 'https' -or -not $origin.Host -or
            $origin.PathAndQuery -ne '/' -or $origin.UserInfo -or $origin.Fragment) {
            Write-SetupProblem 'Cần địa chỉ https gốc, không kèm đường dẫn phía sau.'
            continue
        }
        if ($Runtime) {
            $code = 'import sys; from app.security.tls import connect_pinned, create_pinned_client_context; sock = connect_pinned(sys.argv[1], int(sys.argv[2]), sys.argv[3], context=create_pinned_client_context(sys.argv[4] if len(sys.argv) > 4 else None), timeout=5); sock.close()'
            # Use the same trust, hostname and certificate pin checks as the agent.
            $parameters = @('-I', '-c', $code, $origin.IdnHost, $origin.Port, $Pin)
            if ($CaFile) { $parameters += $CaFile }
            & $Runtime @parameters
            if ($LASTEXITCODE -eq 0) { Write-Host '   Đã xác minh TLS và mã chứng chỉ.'; return $origin }
            Write-SetupProblem 'Không xác minh được kết nối TLS. Kiểm tra tên máy chủ, mạng, chứng chỉ và đồng hồ.'
            continue
        }
        try { $actual = Get-ServerPin $origin } catch {
            Write-SetupProblem "Không kết nối được $($origin.Host):$($origin.Port). Kiểm tra địa chỉ, mạng và máy chủ rồi nhập lại."
            continue
        }
        if ($actual -eq $Pin) { Write-Host '   Đã kết nối, chứng chỉ khớp.'; return $origin }
        Write-SetupProblem 'Máy chủ này đưa ra chứng chỉ khác mã ở bước 4. Kiểm tra lại địa chỉ; nếu địa chỉ đúng, dừng (Ctrl+C) và hỏi người quản lý máy chủ.'
    }
}

function Read-DnsChoice([switch]$AutomaticOnly) {
    while ($true) {
        if ($AutomaticOnly) {
            $answer = (Read-SetupAnswer 'Lọc web IPv4 khi chỉ trẻ đăng nhập: Enter để tự động hoặc off để tắt').ToLowerInvariant()
            if ($answer -in '', 'auto', 'off') { return $answer }
            Write-SetupProblem 'Nhấn Enter để bật tự động, hoặc gõ off.'
            continue
        }
        $answer = (Read-SetupAnswer '6. DNS cho lọc web: Enter để tự động (nên dùng), off để tắt lọc web, hoặc một địa chỉ IPv4').ToLowerInvariant()
        if ($answer -in '', 'auto', 'off') { return $answer }
        $address = $null
        if ($answer -match '^\d+\.\d+\.\d+\.\d+$' -and [Net.IPAddress]::TryParse($answer, [ref]$address)) {
            $first = $address.GetAddressBytes()[0]
            if ($first -ne 0 -and $first -ne 127 -and $first -lt 224) { return $address.ToString() }
        }
        Write-SetupProblem 'Nhấn Enter, gõ off, hoặc nhập IPv4 của một máy chủ DNS khác máy này.'
    }
}

function Read-SetupAnswers([string[]]$Folders, [string]$PackagedRuntime) {
    Write-Host ''
    Write-Host 'Cài OpenGuard Kids. Nhập sai thì sửa được ngay; chưa có gì thay đổi trên máy cho tới khi bạn đồng ý cài.'
    while ($true) {
        $account = Read-ChildAccount
        $python = if (-not $PackagedRuntime) { Read-PythonPath }
        $trust = Read-PolicyTrust $Folders
        $certificate = Read-Certificate $Folders
        $origin = Read-ServerOrigin $certificate.Pin $PackagedRuntime $certificate.Path
        $dns = Read-DnsChoice -AutomaticOnly:([bool]$PackagedRuntime)
        Write-Host ''
        Write-Host "Tài khoản của trẻ: $account"
        Write-Host "Máy chủ:           $($origin.GetLeftPart([UriPartial]::Authority))"
        Write-Host "Lọc web:           $(if ($dns -eq 'off') { 'tắt' } elseif ($dns -in '', 'auto') { 'tự động' } else { "bật, hỏi DNS $dns" })"
        if (Read-SetupYesNo 'Bắt đầu cài?') {
            return [pscustomobject]@{
                ChildAccount = $account; PythonExecutable = $python; PolicyTrustFile = $trust
                ServerCaFile = $certificate.Path; CertificatePin = $certificate.Pin
                ServerOrigin = $origin; DnsUpstream = $dns
            }
        }
        Write-Host 'Nhập lại từ đầu, hoặc nhấn Ctrl+C để thoát mà không cài.'
    }
}
