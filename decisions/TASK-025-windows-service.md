# TASK-025 — Dịch vụ Windows

- Ngày cập nhật: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, A05, trang 3; TASK-002 quy tắc minh bạch.
- Trạng thái: Done (hoàn tất) trên máy lab ngày 03/12/2026: LocalSystem/Manual, update, stop/start, ba lần restart sau crash và dừng sau action cuối đã được xác minh.

## Thiết kế triển khai

- `app/windows_service.py` tạo dịch vụ pywin32 tên `OpenGuardKidsLearningService`, hiện tên **OpenGuard Kids Learning Service** trong Services và ghi sự kiện start/stop vào Windows Event Log.
- Bản ở thời điểm nghiệm thu TASK-025 chỉ báo trạng thái tiến trình và chờ lệnh dừng. TASK-026–031 bổ sung loopback status, heartbeat tray và local store; vẫn chưa giám sát người dùng, đọc hoạt động máy, áp chính sách hoặc thực thi kiểm soát thiết bị.
- Cập nhật 12/12/2026 (chủ dự án chọn): `install`, `update` và gói cập nhật đặt startup Automatic; các ghi nhận Manual bên dưới là của bản trước.
- Lệnh `install` dùng LocalSystem (không nhận username/password), ban đầu Manual startup, không tương tác desktop. Người dùng phải chủ động start service.
- Installer truyền rõ đường dẫn `exeName` và chuẩn bị `pythonservice.exe`, `python314.dll` và `pywintypes314.dll` trong `.venv\Scripts`, nơi CPython phát hiện `pyvenv.cfg` ở thư mục cha và nạp package của venv. Python base vẫn cần đọc được standard library.
- Installer/update ghi thông tin `PythonClass` và `AppDirectory` vào registry service để host pywin32 biết module/lớp và thư mục dự án.
- Cập nhật 12/12/2026: các mốc restart đổi thành 5, 30 và 60 giây, vì DNS của Windows trỏ vào service khi trẻ dùng máy và service chết đột ngột sẽ làm mất phân giải tên miền. SCM lặp lại mốc cuối cho các lần lỗi sau. Các mốc dưới đây là của bản trước.
- SCM dùng `sc.exe failure` để restart sau 1 phút, 5 phút và 15 phút; Windows Service Control API level 4 bật `SERVICE_CONFIG_FAILURE_ACTIONS_FLAG` cho các kết thúc có mã lỗi trên Windows có `sc.exe` cũ; sau ba lần lỗi thì không tiếp tục chạy lại vô hạn. Service tiếp tục hiện tên/trạng thái trong Services và lỗi được ghi Event Log, không có chế độ ẩn.
- Service đã được cài/khởi động trên máy lab của chủ dự án bằng PowerShell Administrator. Service LocalSystem thay đổi trạng thái hệ thống và cần quyền quản trị; các bước thử có chủ đích được người dùng chạy.
- Lần đầu cài từ PowerShell không nâng quyền trả `OpenSCManager: Access is denied`; lần chạy trong shell Administrator tạo service nhưng `ChangeServiceConfig2(SERVICE_CONFIG_FAILURE_ACTIONS)` trả `Access is denied`. Code cũ rollback service, nên các lệnh sau xác nhận service không tồn tại. Recovery đã chuyển sang `sc.exe failure`; code mới giữ service để có thể chẩn đoán nếu recovery configuration còn lỗi.
- Pywin32 theo mặc định đã copy `pywintypes314.dll` tới `C:\Users\ngomi\AppData\Local\Programs\Python\Python314\pywintypes314.dll`; installer đã được đổi để dùng `.venv\Scripts` và không phát sinh thêm bản sao toàn cục. Tệp ngoài workspace chưa bị xóa.
- `.venv\pyvenv.cfg` cho biết base Python cài riêng dưới `%LOCALAPPDATA%`. Người dùng xác minh thư mục Python314 cho phép SYSTEM truy cập, `python314.dll` tồn tại và `encodings` nạp được.

## Kiểm tra đã chạy

`python .\scripts\verify_task025_service_definition.py` (kiểm tra định nghĩa/runtime trong venv; chưa kiểm tra được quyền đọc Python base từ sandbox hiện tại):

```text
Earlier check (before removing psutil):
Visible name/description and finite recovery policy: PASS
LocalSystem/Manual install and non-interactive service: PASS
Service runtime path: PASS (host, Python DLL, and pywin32 DLL in .venv\Scripts)
psutil process health probe: PASS
No service was installed or started by this check
TASK-025 service-definition verification: PASS
```

## Nhật ký chẩn đoán và nghiệm thu

- User đã cài service trong PowerShell Administrator. `sc.exe qc` xác nhận LocalSystem/Manual và `sc.exe qfailure` xác nhận ba lần restart hữu hạn.
- Service dừng ngay với `WIN32_EXIT_CODE 1066`, `SERVICE_EXIT_CODE 1`. Event Log báo host Python không import được `encodings`.
- Người dùng sau đó xác minh trong PowerShell Administrator, Python 3.14 của venv import được `encodings` từ Python base và `python314.dll` tồn tại. Có thể cập nhật đường dẫn service host bằng lệnh `update` trong Administrator PowerShell; lệnh được thiết kế chỉ đổi binary/description/recovery và giữ tài khoản/startup hiện hành.
- Sau khi update/start, System/Application Event Log cho thấy import Python đã tiến xa hơn nhưng `psutil._psutil_windows` native extension không nạp được (DLL load failed). Đã loại psutil khỏi service và đổi kiểm tra vòng đời sang thư viện chuẩn Python để tránh phụ thuộc extension native.
- Sau khi bỏ psutil, `update` chạy một lần nhưng báo `NameError: win32api is not defined` khi ghi registry metadata; do đó không hoàn tất metadata. Đã thêm import thiếu `win32api`/`win32con`. Người dùng chạy lại update thành công: `Updated OpenGuard Kids Learning Service runtime path, Python module registration, and recovery settings.` `sc qc` vẫn là LocalSystem/Manual, `sc qfailure` vẫn có ba mốc 60/300/900 giây và `Get-Service` báo Running.
- Người dùng đã xác nhận stop/start bình thường: STOPPED rồi RUNNING, cả hai mã thoát 0. `sc qfailureflag` ban đầu FALSE; `sc.exe` trên máy không hỗ trợ tùy chọn `failureflag`, còn API ghi actions bị Access Denied. Code đổi lại: actions qua `sc.exe failure`, cờ level 4 qua API. Người dùng chạy `update` elevated thành công; `qfailure` xác nhận 60/300/900 giây và `qfailureflag` xác nhận TRUE.
- Bằng chứng lượt crash đầu: người dùng xác minh service LocalSystem, PID 23292, executable khớp `.venv\Scripts\pythonservice.exe`, dừng PID cưỡng bức và chờ 70 giây; service quay lại RUNNING với `WIN32_EXIT_CODE 0`, `SERVICE_EXIT_CODE 0`. Đây xác nhận action restart đầu tiên (60 giây).
- Bằng chứng lượt crash thứ hai: người dùng xác minh PID service executable khớp `.venv\Scripts\pythonservice.exe`, dừng cưỡng bức và chờ 310 giây; service quay lại RUNNING với `WIN32_EXIT_CODE 0`, `SERVICE_EXIT_CODE 0`. Đây xác nhận action restart thứ hai (300 giây).
- Bằng chứng lượt crash thứ ba: người dùng xác minh PID service executable khớp `.venv\Scripts\pythonservice.exe`, dừng cưỡng bức và chờ 910 giây; service quay lại RUNNING với `WIN32_EXIT_CODE 0`, `SERVICE_EXIT_CODE 0`. Đây xác nhận action restart thứ ba (900 giây).
- Bằng chứng lượt crash thứ tư: người dùng xác minh PID service executable khớp `.venv\Scripts\pythonservice.exe`, dừng cưỡng bức và chờ 30 giây; service giữ STOPPED với `WIN32_EXIT_CODE 1067`, `SERVICE_EXIT_CODE 0`. Không còn action restart sau ba lượt đã dùng.
- Kiểm tra định nghĩa/runtime trước đó PASS khi service còn dùng psutil; sau khi thay psutil bằng thư viện chuẩn, script chưa được chạy lại do quyền sandbox chặn executable Python base. Các kiểm tra stop/start và recovery thực tế cuối cùng đều được người dùng chạy thành công trong PowerShell Administrator.

## Kết luận

Đã xác nhận trên máy lab Windows 10.0.26200 x64, Python 3.14.10: service hiển thị/LocalSystem/Manual; update và stop/start bình thường; ba crash liên tiếp kích hoạt restart ở 60/300/900 giây; crash thứ tư giữ service STOPPED. Bằng chứng đo do chủ dự án cung cấp ngày 03/12/2026. Sau thử nghiệm service đang STOPPED; có thể start lại thủ công khi cần.
