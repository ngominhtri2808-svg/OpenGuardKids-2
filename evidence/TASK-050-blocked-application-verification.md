# Biên bản xác minh TASK-050 — Xử lý ứng dụng bị chặn

- Trạng thái: Verifier prototype PASS và chủ dự án xác nhận notification demo hiển thị ngày 2026-12-05; bài lab kết thúc ứng dụng thử thật còn chờ.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell, virtualenv tại `G:\open`.
- Phạm vi: rule block/allow, callback kết thúc giả, thông báo giải thích, event schema và báo lỗi nếu callback thất bại.

## Verifier logic

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task050_blocked_application.py
```

Chạy trong PowerShell thường. Verifier dùng file giả và callback tổng hợp; không chấm dứt tiến trình thật.

Kết quả mong đợi:

- `Explicit allow rule leaves the application and user untouched: PASS`
- `Unknown application is not terminated or logged as blocked: PASS`
- `Block decision invokes only the supplied process callback and shows an explanation: PASS`
- `Blocked application is recorded using the approved seven-field event schema: PASS`
- `Termination failure is reported honestly and not logged as a successful block: PASS`
- `TASK-050 blocked-application verification: PASS`

Kết quả thực tế chủ dự án gửi ngày 2026-12-05:

```text
Explicit allow rule leaves the application and user untouched: PASS
Unknown application is not terminated or logged as blocked: PASS
Block decision invokes only the supplied process callback and shows an explanation: PASS
Blocked application is recorded using the approved seven-field event schema: PASS
Termination failure is reported honestly and not logged as a successful block: PASS
TASK-050 blocked-application verification: PASS (synthetic callbacks; no process terminated)
```

## Thông báo demo Windows

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-blocked-app
```

Chủ dự án đã chạy demo ngày 2026-12-05 và xác nhận thấy thông báo chặn. Demo hiện cửa sổ khay và Windows notification giải thích ứng dụng `game-demo` bị policy chặn, tự đóng sau khoảng 10 giây. Demo không chạy hoặc kết thúc ứng dụng nào.

## Bài lab thật còn chờ

Checklist yêu cầu mở một ứng dụng thử bị chặn, xác nhận tiến trình bị kết thúc và lý do hiển thị, đồng thời ứng dụng miễn chặn không bị ảnh hưởng. Prototype hiện chưa có detector/terminator tích hợp policy vào tiến trình Windows; không chạy bài lab với ứng dụng thật cho đến khi phần tích hợp đó được triển khai và có quy tắc an toàn riêng.

