# TASK-011 — Mật khẩu phụ huynh

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-01, trang 7.
- Trạng thái: Hoàn thành cho module băm/xác minh mật khẩu.

## Cách triển khai

- `app/security/passwords.py` dùng Passlib `CryptContext` với Argon2id.
- Tham số rõ ràng: memory cost 65,536 KiB, time cost 3, parallelism 4; salt ngẫu nhiên do handler tạo cho mỗi hash.
- Mật khẩu mới phải dài ít nhất 10 ký tự Unicode theo `len(str)`.
- `hash_parent_password` trả chuỗi Argon2id; không trả hoặc lưu lại mật khẩu rõ.
- `verify_parent_password` so khớp qua Passlib; dữ liệu đầu vào/hash lỗi trả thất bại.
- Model phụ huynh chỉ có cột `password_hash`; không có cột `password`/`raw_password`.

## Kiểm chứng

Lệnh: `.\.venv\Scripts\python.exe .\scripts\verify_task011_passwords.py`.

```text
Minimum length: PASS (9 characters rejected)
Argon2id hash/verify: PASS (correct matches; wrong password rejected)
Database storage: PASS (password_hash only; no plaintext column/value)
Temporary database: removed automatically
TASK-011 password verification: PASS
```

Phép thử dùng chuỗi giả và database tạm; không dùng mật khẩu thật. Throttling/khóa sau 5 lần sai là TASK-012, session/cookie là TASK-014.
