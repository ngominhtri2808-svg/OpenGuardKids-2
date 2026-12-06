# Biên bản xác minh TASK-082 — TOTP

- Ngày: 2026-12-06 (Asia/Saigon).
- Môi trường: Windows, Python 3.14 trong virtualenv `G:\open\.venv`; SQLite tạm.
- Người kiểm tra: Codex.
- Dữ liệu: Phụ huynh giả và khóa mã hóa test. Không dùng tài khoản hoặc mã TOTP thật.
- Kết quả: PASS theo ca KT-082.

Lệnh: `G:\open\.venv\Scripts\python.exe G:\open\scripts\verify_task082_totp.py`.

```text
RFC 6238-style 30-second code, malformed and expired-code checks: PASS
Wrong setup code rejected; correct code enables TOTP and revokes old session: PASS
Previously used TOTP step cannot be replayed: PASS
Enabled TOTP blocks login without a code or with a wrong code: PASS
Correct login code is accepted once; replay and expired login codes are rejected: PASS
Password plus fresh TOTP disables the factor and revokes sessions: PASS
Account without TOTP still supports password-only login: PASS
Five wrong codes lock TOTP temporarily, including otherwise valid codes: PASS
TASK-082 TOTP verification: PASS (temporary database removed; secret/code not printed)
```

Verifier TASK-011 (Argon2id), TASK-014 (session/cookie) và TASK-071 (retention) chạy lại PASS. FastAPI OpenAPI liệt kê bốn endpoint TOTP; trang `/auth/totp` là HTML route riêng. Không chạy thử với điện thoại hoặc tài khoản thật trong lượt này; việc bật TOTP thật cần chủ tài khoản tự thao tác và tự giữ cấu hình khôi phục.
