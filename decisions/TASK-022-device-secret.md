# TASK-022 — Băm bí mật thiết bị

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-12, trang 7.
- Trạng thái: Sinh, lưu hash và xác minh device secret hoàn thành cho bản lab.

## Quyết định

- `issue_device_secret(device)` tạo secret ngẫu nhiên bằng `secrets.token_urlsafe(32)` (256 bit entropy), gán vào `device_secret_hash` chỉ dưới dạng SHA-256 và trả secret thô đúng một lần cho luồng enrollment.
- Caller phải gửi secret thô cho agent qua HTTPS đúng một lần rồi bỏ; không log hoặc ghi vào file/database. Endpoint enrollment chưa được dựng.
- `verify_device_secret()` kiểm tra định dạng/độ dài, hash secret ứng viên và dùng constant-time compare. Secret cần ít nhất 32 ký tự ASCII; secret tự sinh hiện dài 43 ký tự.
- SHA-256 phù hợp cho secret tự sinh có entropy cao; không dùng helper này để lưu mật khẩu do người dùng đặt (dùng Argon2id TASK-011).

## Kiểm chứng

Chạy `python .\scripts\verify_task022_device_secret.py` trong virtualenv:

```text
Database stores only the SHA-256 digest: PASS
Correct/wrong/malformed secret verification: PASS
Temporary database: removed automatically
TASK-022 device-secret verification: PASS
```

Script tạo device tổng hợp, kiểm tra raw DB và xác minh secret đúng/sai; secret không được in và DB tự xóa.
