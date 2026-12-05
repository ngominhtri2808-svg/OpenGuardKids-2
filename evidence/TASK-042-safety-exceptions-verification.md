# Biên bản xác minh TASK-042 — Ngoại lệ an toàn

- Ngày xác minh: 2026-12-05
- Người kiểm tra: Chủ dự án
- Trạng thái: PASS; TASK-042 hoàn thành theo phạm vi xác minh logic prototype.
- Môi trường: Windows PowerShell, virtualenv dự án trên `G:\open`.
- Cách xác minh: mô phỏng policy lock/block bằng dữ liệu tổng hợp và SQLite tạm.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task042_safety_exceptions.py
```

Chạy trong PowerShell thường, không cần quyền Administrator. Verifier không khởi tạo service, không mở website thật và không gọi số điện thoại.

## Các kết quả cần thấy

- Cổng trường/cứu hộ đã đăng ký chính xác, hotline 111 và cuộc gọi khẩn cấp hệ điều hành được miễn qua mô phỏng lock/block.
- Mục tiêu thường và domain trường chưa đăng ký vẫn chịu luật khóa/chặn.
- Wildcard, cấu hình domain/số không hợp lệ, gỡ hotline 111 và trường schema lạ bị từ chối.
- Khi policy hết hạn ngoại tuyến, ngoại lệ an toàn vẫn có trong policy hiệu lực còn quota và luật chặn cũ bị loại.
- Kết thúc bằng `TASK-042 safety-exception verification: PASS`.

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05; toàn bộ phép kiểm tra PASS:

```text
Approved school portal, rescue service, 111, and OS emergency calls are exempt: PASS
Safety exemptions run before lock rules; unlisted targets remain controlled: PASS
Wildcard, malformed, removable 111, and unknown-field configs are rejected: PASS
Structured exceptions survive offline expiry while hard rules are removed: PASS
TASK-042 safety-exception verification: PASS (temporary database removed; no live calls made)
```

## Giới hạn

Verifier dùng domain và số giả, không kiểm tra website/trình quay số hay tích hợp Windows. Bản học hiện chưa có Windows enforcement engine; kết quả chỉ xác minh schema và logic policy.
