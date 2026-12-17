# Bản máy ảo (Hyper-V)

Máy thật (host) chạy máy chủ và dashboard. Máy ảo Windows 11 đóng vai máy của trẻ. Đây là cách đã được nghiệm thu nhiều nhất và là cách nên dùng để demo.

**Cần có:** Windows 11 Pro/Enterprise x64 đã bật Hyper-V, một máy ảo Windows 11 x64 có Internet, và Python 3.14.10 x64 trên cả hai máy. Trên máy ảo phải chọn **Install for all users**. Nếu dùng VirtualBox hoặc VMware, bộ cài này sẽ từ chối chạy; dùng bộ cài của bản máy thật.

Các lệnh dưới dùng sẵn địa chỉ `172.30.90.1` cho host và `172.30.90.2` cho máy ảo, không cần sửa. `TEN_VM` là tên máy ảo của bạn.

## 1. Nối mạng riêng giữa host và máy ảo (một lần)

Giữ nguyên card mạng có Internet của máy ảo, rồi thêm một card riêng để địa chỉ máy chủ không đổi sau khi khởi động lại.

Trên **host**, PowerShell Administrator:

```powershell
New-VMSwitch -Name "OpenGuardKids-Demo" -SwitchType Internal
```
```powershell
New-NetIPAddress -InterfaceAlias "vEthernet (OpenGuardKids-Demo)" -IPAddress 172.30.90.1 -PrefixLength 30
```
```powershell
Add-VMNetworkAdapter -VMName "TEN_VM" -SwitchName "OpenGuardKids-Demo"
```
```powershell
New-NetFirewallRule -DisplayName "OpenGuard Kids Demo VM" -Direction Inbound -Protocol TCP -LocalPort 8443 -LocalAddress 172.30.90.1 -RemoteAddress 172.30.90.2 -Action Allow
```

Trong **máy ảo**, PowerShell Administrator. Xem tên card mới, thường là `Ethernet 2`, rồi thay vào lệnh thứ hai nếu khác:

```powershell
Get-NetAdapter
```
```powershell
New-NetIPAddress -InterfaceAlias "Ethernet 2" -IPAddress 172.30.90.2 -PrefixLength 30
```

## 2. Chuẩn bị máy chủ trên host (một lần)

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
.\.venv\Scripts\python.exe scripts\run_vm_acceptance_backend.py --profile vm-acceptance-20261214-160001 --initialize
```
```powershell
.\.venv\Scripts\python.exe scripts\create_task078_lab_certificate.py --host-ip 172.30.90.1 --output-dir .local-certs\vm-acceptance-20261214-160001
```

Chứng chỉ có hạn **7 ngày** kể từ lúc tạo. Tạo sát ngày demo.

## 3. Chạy máy chủ (mỗi lần dùng)

```powershell
.\.venv\Scripts\python.exe scripts\run_vm_acceptance_backend.py --profile vm-acceptance-20261214-160001 --listen-address 172.30.90.1 --port 8443
```

Giữ cửa sổ này mở; dừng bằng Ctrl+C. Trên host, mở `https://172.30.90.1:8443/health`. Trình duyệt cảnh báo vì chứng chỉ tự ký; thấy `"status":"ok"` là được.

1. Mở `https://172.30.90.1:8443/auth/register`, tạo tài khoản bằng email giả như `parent@example.test`, mật khẩu từ 10 ký tự.
2. Đăng nhập, tạo hồ sơ trẻ, đặt hạn mức và lịch.

## 4. Cài lên máy ảo (một lần)

1. Trong máy ảo, tạo tài khoản thường cho trẻ bằng PowerShell Administrator. Lệnh sẽ hỏi mật khẩu:

   ```powershell
   net user TreThu * /add
   ```
2. Trên host, tạo checkpoint để có đường quay lại:

   ```powershell
   Checkpoint-VM -Name "TEN_VM" -SnapshotName "Truoc khi cai OpenGuard"
   ```
3. Trên dashboard, bấm **Cài lên máy của …** và giữ trang đó mở.
4. Trong máy ảo, mở `https://172.30.90.1:8443/install`, tải ZIP và giải nén hết.
5. Chạy `OpenGuardKids-Agent-Lab-Setup.exe` bằng quyền quản trị. Chọn `TreThu`, so mã chứng chỉ với trang ở bước 3, nhập địa chỉ `https://172.30.90.1:8443`, nhấn Enter ở câu hỏi DNS. Máy ảo cần Internet vì bộ cài tải thư viện Python.
6. Khi được hỏi mã ghép, bấm **Tạo mã ghép** trên dashboard và nhập trong 10 phút.
7. Khởi động lại máy ảo và đăng nhập `TreThu`. Service và Tray tự chạy.

## 5. Kiểm tra

| Việc thử | Kết quả cần thấy |
| --- | --- |
| Mở dashboard | Máy báo **Vừa liên lạc** |
| Tăng hạn mức rồi lưu | Tray đổi trong 60 giây |
| Trang **Ứng dụng**: chặn `charmap.exe`, rồi mở Character Map trong máy ảo | Ứng dụng bị đóng, có cửa sổ giải thích |
| Tray: **Xin thêm 15 phút**, duyệt trên dashboard | Thời gian còn lại tăng 15 phút |
| Thêm `example.net` vào danh sách chặn, mở trang đó trong máy ảo | Không mở được, có giải thích |

## 6. Gỡ và quay lại

Trong **máy ảo**, mở PowerShell bằng **Run as administrator** rồi chạy:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:ProgramFiles\OpenGuardKids\uninstall_agent.ps1"
```

Lệnh mở một tiến trình PowerShell riêng để chạy trình gỡ. `Bypass` chỉ áp dụng trong tiến trình đó. Chờ đến khi trình gỡ báo đã gỡ dịch vụ và tác vụ mở Tray, đồng thời trả DNS về cấu hình trước khi cài. Các dòng `Waiting for service ... to stop` có thể xuất hiện trong lúc chờ. Nếu có lỗi hoặc thiếu thông báo hoàn tất, ghi lại dòng lỗi trước khi thử lại.

Khởi động lại VM, đăng nhập `TreThu` và kiểm tra Tray không tự mở, dịch vụ **OpenGuard Kids Learning Service** không còn trong **Services** và `example.net` mở lại được. Bản Lab giữ các tệp chương trình và dữ liệu trong `%ProgramData%\OpenGuardKids` để kiểm tra hoặc cài lại.

Hoặc trên host, trả máy ảo về lúc chưa cài. Mọi thay đổi trong máy ảo sau checkpoint sẽ mất:

```powershell
Restore-VMSnapshot -VMName "TEN_VM" -Name "Truoc khi cai OpenGuard"
```

## Khi gặp lỗi

### Không thấy Service hoặc Service đã cài nhưng đang `Stopped`

Trong **máy ảo**, mở PowerShell bằng **Run as administrator** và kiểm tra:

```powershell
Get-Service -Name OpenGuardKidsLearningService | Select-Object Status, StartType
Get-ScheduledTask -TaskName 'OpenGuard Kids Tray' | Select-Object State
```

- Nếu `Get-Service` báo không tìm thấy dịch vụ, xem dòng lỗi cuối của bộ cài và kiểm tra máy ảo mở được `https://172.30.90.1:8443/health`. Khi máy chủ lab đã chạy, dùng lại bộ cài ở mục 4 bằng quyền quản trị và kiểm tra tới bước ghép đôi thành công. Nếu mã ghép hết hạn, tạo mã mới trên Dashboard lab.
- Nếu thấy `Stopped` và `Automatic`, dịch vụ đã được đăng ký. Đăng nhập đúng tài khoản trẻ đã chọn khi cài (`TreThu` trong hướng dẫn), rồi mở **OpenGuard Kids** từ Start Menu nếu chưa thấy biểu tượng ở khay hệ thống. `Ready` nghĩa là tác vụ Tray đang chờ chạy. Khi trẻ đã đăng nhập, Service có thể tự dừng nếu không nhận được tín hiệu từ Tray.

Khi đã thấy biểu tượng Tray trong phiên của trẻ, giữ phiên đó đăng nhập và chạy trong PowerShell Administrator của VM:

```powershell
Start-Service -Name OpenGuardKidsLearningService -ErrorAction Stop
Get-Service -Name OpenGuardKidsLearningService | Select-Object Status, StartType
```

Sau khoảng hai phút, chạy lại `Get-Service` để xác nhận Service vẫn `Running`. Mở Dashboard lab và kiểm tra thiết bị báo **Vừa liên lạc**. Nếu Service vẫn chạy nhưng Dashboard chưa cập nhật, kiểm tra kết nối `/health` từ VM và kết quả ghép đôi ở mục 4.

Nếu Tray không mở, `Start-Service` báo lỗi hoặc Service tự dừng lại, ghi nguyên dòng lỗi và lấy trạng thái tác vụ cùng log Service gần nhất:

```powershell
Get-ScheduledTaskInfo -TaskName 'OpenGuard Kids Tray' |
    Select-Object LastRunTime, LastTaskResult

foreach ($logName in 'System', 'Application') {
    Get-WinEvent -FilterHashtable @{ LogName = $logName; StartTime = (Get-Date).AddHours(-1) } -ErrorAction SilentlyContinue |
        Where-Object { $_.Message -match 'OpenGuardKidsLearningService|OpenGuard Kids Learning Service' } |
        Select-Object -First 5 TimeCreated, Id, Message
}
```

### Các lỗi khác

| Hiện tượng | Cách xử lý |
| --- | --- |
| Máy ảo không mở được `/health` | Trong máy ảo chạy `Test-NetConnection 172.30.90.1 -Port 8443`. Nếu `False`: kiểm tra máy chủ đang chạy, IP card thứ hai và luật tường lửa. |
| Bộ cài báo chỉ dành cho VM Hyper-V | Đang chạy ngoài Hyper-V. Dùng bộ cài của bản máy thật. |
| Bộ cài không thấy Python | Cài lại Python 3.14.10 x64 trong máy ảo, chọn cho mọi người dùng, có tcl/tk. |
| Quá 7 ngày, mọi thiết bị mất kết nối | Đổi tên thư mục `.local-certs\vm-acceptance-20261214-160001`, làm lại mục 2 từ `--initialize` với **tên profile mới**, trả máy ảo về checkpoint rồi cài lại. Dữ liệu cũ không chuyển sang. |
