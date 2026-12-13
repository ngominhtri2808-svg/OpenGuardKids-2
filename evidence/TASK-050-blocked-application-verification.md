# Biên bản xác minh TASK-050 — Xử lý ứng dụng bị chặn

## Lượt VM Windows 11 ngày 11/12/2026 — PASS

- Môi trường: `OpenGuardKids-Lab`, phiên console tài khoản chuẩn, service và Tray bản cài TASK-047, backend lab `172.30.80.1:18444`; checkpoint `Before TASK-047-050 lab app run 2026-12-11`.
- Fixture riêng trong `%ProgramData%\OpenGuardKids\LabApps`: `game-lab.exe` SHA-256 `5bf4ea99c3decc4bd8f0604cfdac584e1528b6060c532290a7d4490c934e0515`, `study-lab.exe` SHA-256 `f9fecbf763c05f5700208c3ec55b9967c1e43b5e8efca4ba7a3d3b9272ea929a`. Hai shortcut Public chỉ trỏ đến đúng tệp trong LabApps. Policy ký v6/v7 cho phép game nhóm `games` và study nhóm `study`.
- Khi quota v6 đã hết, mở `game-lab` trong VM: cửa sổ bị kết thúc và Tray hiện lý do “Đã hết hạn mức hôm nay và thời gian lưu bài”. Backend nhận `blocked_app` lúc `11:50:27Z` ngày 11/12. `study-lab` vẫn mở.
- Sau khi tăng quota thử lên 33 phút qua policy ký v7, `game-lab` mở và chạy trong ân hạn. Sau mốc quota 1980 + 60 = 2040 giây, cửa sổ game biến mất; backend nhận `blocked_app` lúc `11:53:22Z`, heartbeat policy v7 báo 2040 giây lúc `11:53:26Z`. Click biểu tượng còn lại trên taskbar xác nhận cửa sổ `study-lab` vẫn mở.
- Không lưu ảnh quan sát VM. Log văn bản và DB lab là bằng chứng; không thử ứng dụng cá nhân. Verifier TASK-050 và TASK-047 chạy lại PASS. Kết luận TASK-050 Done trong phạm vi LabApps có SHA-256 và tài khoản console đã cấp. Khóa toàn phiên Windows và ngoại lệ NT6 vẫn thuộc TASK-047/077.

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

## Ghi chú lịch sử trước bản tích hợp

Ở bản prototype đầu tháng 12 chưa có detector/terminator tích hợp. Lượt Windows 11 VM ở đầu biên bản đã xác minh bản tích hợp hiện tại bằng ứng dụng tổng hợp và policy ký trong phạm vi lab.

