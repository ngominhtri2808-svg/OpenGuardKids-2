# Build OpenGuard Kids x64

Cần Windows x64, CPython bản Windows chính thức 3.14.10 có Tcl/Tk, Windows PowerShell 5.1 và trình biên dịch C# của .NET Framework. Máy cài agent dùng runtime đi kèm và PowerShell/.NET có sẵn. Backend chạy trên máy chủ riêng.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-deps -r scripts/agent-runtime.lock
.\.venv\Scripts\python.exe -m pip check
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/build-installer.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test-release.ps1 -RequireInstaller
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/test-regression.ps1
```

**build-release.ps1** tạo payload trong **dist/release-payload-x64**. **build-installer.ps1** tạo EXE, ZIP và SHA-256 trong **dist/release-x64** sau khi kiểm thành công. Python riêng chạy cô lập. Builder lấy thư viện chuẩn, Tcl/Tk và file thuộc các gói đã ghim theo metadata của wheel. CI tạo artifact unsigned trên Windows x64. [Workflow](../../.github/workflows/windows-x64.yml)

## Ký số

Dùng bản sao bộ EXE/ZIP trên máy ký có SignTool. Lấy thumbprint của chứng thư Code Signing trong kho CurrentUser\My. Chế độ Development dùng chứng thư tự ký của lab. Trust thử nghiệm do quản trị viên cấu hình riêng trên máy được quản lý. Chế độ Production yêu cầu chứng thư có chuỗi tin cậy, SHA-256 và RFC 3161 qua HTTPS. Sau khi ký cần cập nhật checksum. [Microsoft SignTool](https://learn.microsoft.com/en-us/windows/desktop/SecCrypto/signtool) · [Authenticode timestamp](https://learn.microsoft.com/en-us/windows/win32/seccrypto/time-stamping-authenticode-signatures)

```powershell
.\scripts\sign-release.ps1 -Mode Development -InstallerPath $setup -Thumbprint $labThumbprint
.\scripts\sign-release.ps1 -Mode Production -InstallerPath $setup -Thumbprint $publisherThumbprint -TimestampUrl $rfc3161Url
```

Thiết lập backend lab theo [sổ tay VM](../../LAB_WINDOWS_VM.md). Máy chủ cần IP/TLS, SQLite và khóa riêng qua cơ chế hiện có. Khi triển khai production, dùng địa chỉ HTTPS, chứng thư và khóa của môi trường đó. OGK_ENVIRONMENT hiện điều khiển nhãn giao diện.
