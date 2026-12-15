# Bản máy thật

Máy A chạy máy chủ và dashboard. Máy B là máy tính thật đóng vai máy của trẻ.

> **Đọc trước khi cài.** Bộ cài x64 Alpha đã qua kiểm tra đóng gói nhưng **chưa từng được nghiệm thu cài sạch trên bất kỳ máy nào**. Nó đổi DNS, đóng ứng dụng và chạy service quyền SYSTEM. Quy tắc an toàn của dự án chỉ cho thử tác động hệ điều hành trong máy ảo, nên người quản lý dự án phải tự quyết định cho phép ngoại lệ này. Hãy chạy thử bộ cài này trong một máy ảo sạch trước.
>
> Chỉ dùng máy phụ thuộc quyền của bạn, không chứa dữ liệu quan trọng. Dùng hồ sơ giả, không thử trên trẻ thật hay máy của người khác khi chưa được đồng ý. Không tắt Defender hay UAC.

**Cần có:**

- Máy A: Windows x64, Python 3.14.10 x64.
- Máy B: Windows 11 x64, hoặc Windows 10 22H2 x64 (bộ cài cho phép nhưng chưa thử). Không cần Python, không hỗ trợ ARM.
- Hai máy cùng mạng LAN, không phải mạng khách. Biết mật khẩu quản trị của máy B.

Thay `192.168.1.10` trong mọi lệnh bằng IPv4 của máy A (xem bằng `ipconfig`). Nên đặt IP cố định cho máy A trên router, vì chứng chỉ gắn với đúng IP này.

## 1. Chuẩn bị máy chủ trên máy A (một lần)

Giải nén `OpenGuardKids-Source.zip` vào `C:\OpenGuardKids`, rồi mở PowerShell thường:

```powershell
cd C:\OpenGuardKids
```
```powershell
py -3.14 -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --no-deps -r scripts\agent-runtime.lock
```
```powershell
.\.venv\Scripts\python.exe scripts\run_vm_acceptance_backend.py --profile vm-acceptance-20261214-160002 --initialize
```
```powershell
.\.venv\Scripts\python.exe scripts\create_task078_lab_certificate.py --host-ip 192.168.1.10 --output-dir .local-certs\vm-acceptance-20261214-160002
```

Tên profile bắt buộc bắt đầu bằng `vm-acceptance-`, kể cả khi dùng máy thật. Chứng chỉ có hạn **7 ngày**, nên bản này chỉ hợp cho đợt thử ngắn.

Mở cổng bằng PowerShell **Administrator**. Mạng của máy A phải ở chế độ Private:

```powershell
New-NetFirewallRule -DisplayName "OpenGuard Kids LAN" -Direction Inbound -Protocol TCP -LocalPort 8443 -RemoteAddress LocalSubnet -Profile Private -Action Allow
```

## 2. Chạy máy chủ (mỗi lần dùng)

```powershell
.\.venv\Scripts\python.exe scripts\run_vm_acceptance_backend.py --profile vm-acceptance-20261214-160002 --listen-address 192.168.1.10 --port 8443
```

Giữ cửa sổ này mở; dừng bằng Ctrl+C. Trên **máy B**, mở `https://192.168.1.10:8443/health`. Trình duyệt cảnh báo vì chứng chỉ tự ký; thấy `"status":"ok"` là được.

Trên máy A, mở `https://192.168.1.10:8443/auth/register`, tạo tài khoản bằng email giả, đăng nhập, tạo hồ sơ trẻ, đặt hạn mức và lịch. Giữ tắt tùy chọn khóa màn hình Windows khi hết giờ vì tính năng này chưa được thử trên Windows thật.

## 3. Chuẩn bị máy B

1. Sao lưu dữ liệu và tạo điểm khôi phục: Start, gõ **Create a restore point**, bấm **Create**.
2. Ghi lại DNS hiện tại:

   ```powershell
   Get-DnsClientServerAddress -AddressFamily IPv4
   ```
3. Tạo tài khoản thường cho trẻ bằng PowerShell Administrator. Giữ riêng một tài khoản quản trị:

   ```powershell
   net user TreThu * /add
   ```
4. Tạo thư mục `C:\CaiOpenGuard` và chép vào đó đúng ba file:
   - `OpenGuardKids-Agent-Lab-x64-Setup.exe` trong gói này
   - `policy-trust.json` và `server-cert.pem` từ `C:\OpenGuardKids\.local-certs\vm-acceptance-20261214-160002` trên máy A

   **Không chép** `server-key.pem` và `backend-keys.dpapi`; đó là khoá bí mật của máy chủ.
5. So mã băm với `SHA256SUMS.txt`:

   ```powershell
   Get-FileHash C:\CaiOpenGuard\OpenGuardKids-Agent-Lab-x64-Setup.exe
   ```

## 4. Cài agent trên máy B

1. Trên dashboard, bấm **Cài lên máy của …** để lấy mã chứng chỉ và tạo mã ghép. Bỏ qua phần tải bộ cài trên trang đó và ở `/install`: file ở đấy chỉ dành cho Hyper-V và sẽ dừng trên máy thật.
2. Chạy EXE x64 bằng quyền quản trị. EXE chưa có chữ ký số nên Windows có thể cảnh báo; chỉ tiếp tục khi mã băm khớp.
3. Chọn `TreThu`, so mã chứng chỉ, nhập `https://192.168.1.10:8443`.
4. Câu hỏi lọc web: lần đầu nên gõ `off`. Khi các phần khác đã chạy ổn, gỡ rồi cài lại và nhấn Enter để thử lọc web.
5. Bấm **Tạo mã ghép** trên dashboard và nhập trong 10 phút.
6. Khởi động lại máy B và đăng nhập `TreThu`. Đừng để tài khoản quản trị đăng nhập song song: lọc web chỉ bật khi trẻ là phiên Windows duy nhất.

## 5. Kiểm tra

| Việc thử | Kết quả cần thấy |
| --- | --- |
| Mở dashboard | Máy báo **Vừa liên lạc** |
| Tăng hạn mức rồi lưu | Tray đổi trong 60 giây |
| Trang **Ứng dụng**: chặn `charmap.exe`, rồi mở Character Map trên máy B | Ứng dụng bị đóng, có cửa sổ giải thích |
| Tray: **Xin thêm 15 phút**, duyệt trên dashboard | Thời gian còn lại tăng 15 phút |
| Nếu bật lọc web: chặn `example.net` rồi mở trang đó | Không mở được, có giải thích |

## 6. Cứu máy khi có sự cố

Đăng nhập tài khoản quản trị, mở PowerShell Administrator. Dừng service sẽ ngừng mọi giới hạn và trả DNS:

```powershell
Stop-Service OpenGuardKidsLearningService
```
```powershell
Get-DnsClientServerAddress -AddressFamily IPv4
```

Nếu DNS còn `127.0.0.1`:

```powershell
& "$env:ProgramFiles\OpenGuardKids\lab_dns.ps1" -Mode Restore -Standalone
```

Nếu vẫn chưa được, vào cài đặt mạng của Windows và nhập lại DNS đã ghi ở mục 3.

## 7. Gỡ

1. Vào **Settings → Apps → Installed apps**, gỡ **OpenGuard Kids x64 (Alpha)**.
2. Xem lại DNS và đối chiếu với giá trị đã ghi ở mục 3.
3. Dữ liệu ghép đôi còn trong `C:\ProgramData\OpenGuardKids`. Muốn cài lại từ đầu, đổi tên thư mục này trước:

   ```powershell
   Rename-Item C:\ProgramData\OpenGuardKids "OpenGuardKids-cu-$(Get-Date -Format yyyyMMddHHmmss)"
   ```

## Khi gặp lỗi

| Hiện tượng | Cách xử lý |
| --- | --- |
| Máy B không mở được `/health` | Trên máy B chạy `Test-NetConnection 192.168.1.10 -Port 8443`. Nếu `False`: kiểm tra IP máy A, mạng Private và tường lửa. |
| Bộ cài báo còn dữ liệu cũ | Gỡ bản cũ, rồi đổi tên thư mục ở mục 7. |
| Bộ cài không xác minh được TLS | Kiểm tra đồng hồ hai máy, IP và file `server-cert.pem` có đúng của profile này. |
| Máy A đổi IP hoặc quá 7 ngày | Làm lại mục 1 từ `--initialize` với **tên profile mới**, gỡ agent trên máy B, đổi tên thư mục dữ liệu rồi cài lại. Dữ liệu cũ không chuyển sang. |
