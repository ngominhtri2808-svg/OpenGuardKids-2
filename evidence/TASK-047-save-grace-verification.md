# Biên bản xác minh TASK-047 — Ân hạn lưu bài

- Ngày xác minh logic: 2026-12-05
- Trạng thái: Verifier logic PASS; TASK-047 vẫn In Progress vì chưa đo 60 giây thật/quan sát khóa và chưa có nội dung demo D1.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell và virtualenv tại `G:\open`.
- Phạm vi: 60 giây ân hạn, khóa đúng ranh giới, ngoại lệ an toàn, trạng thái SQLite sau khi mở lại.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task047_save_grace.py
```

Chạy trong PowerShell thường, không cần quyền Administrator. Thời gian 60 giây được mô phỏng; không cần chờ và không khóa Windows.

## Kết quả cần thấy

- `The complete 60-second save window ends at the exact lock boundary: PASS`
- `Mandatory child helpline and OS emergency calls remain allowed: PASS`
- `Grace progress and locked state persist across SQLite reopen: PASS`
- `TASK-047 save-grace verification: PASS`

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05; các kiểm tra mô phỏng PASS:

```text
The complete 60-second save window ends at the exact lock boundary: PASS
Mandatory child helpline and OS emergency calls remain allowed: PASS
Grace progress and locked state persist across SQLite reopen: PASS
TASK-047 save-grace verification: PASS (simulated 60 seconds; no Windows lock performed)
```

## Demo giao diện 60 giây

Đã thêm demo quan sát trạng thái cho phép lưu bài rồi chuyển sang khóa trong giao diện OpenGuard:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-save-grace
```

Chủ dự án đã chạy demo và gửi ảnh cho thấy sau 60 giây cửa sổ hiển thị `Đã hết 60 giây • trạng thái khóa (demo)` cùng `Quyền truy cập thông thường: ĐÃ KHÓA (DEMO)`. UI tự đóng sau đó. Demo chỉ đổi trạng thái trong ứng dụng; không khóa phiên Windows.

## Còn chờ / giới hạn

Verifier không chờ đủ 60 giây thật và không thực thi khóa Windows. Chủ dự án đã quan sát demo UI chuyển trạng thái. Checklist nhắc đối chiếu demo D1 nhưng nội dung D1 chưa có trong workspace. Vì vậy, đã nghiệm thu logic và demo UI; chưa nghiệm thu khóa Windows thật hoặc đối chiếu D1. TASK-047 còn In Progress theo phạm vi checklist hiện tại.
