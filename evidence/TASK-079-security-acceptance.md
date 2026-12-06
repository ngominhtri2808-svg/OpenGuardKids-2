# Biên bản nghiệm thu TASK-079 — Bảo mật và quyền riêng tư

- Ngày lập runbook: 2026-12-06 (Asia/Saigon)
- Người kiểm tra: Chủ dự án (chạy bộ xác minh); Codex (tổng hợp hồ sơ)
- Trạng thái: Done — 16/16 verifier PASS.
- Môi trường: Windows 11 build 26300, Python 3.14.10, virtualenv tại `G:\open\.venv`; 2026-12-06 13:18 Asia/Saigon.

## Phạm vi tự động

`scripts/verify_task079_security_acceptance.py` chạy 16 verifier tuần tự: giảm thiểu dữ liệu; mật khẩu và lockout; rate limit; cookie/session/logout/CSRF; TLS và certificate pin; device token, thu hồi, encryption, secret; authorization và ownership; watchdog minh bạch. Các verifier dùng fixture giả, DB tạm và kiểm tra TLS trên loopback.

Lượt chạy đầu đạt 15/16 vì verifier TASK-023 bỏ sót quyền phụ huynh `pairing_code:create`; đã sửa ma trận kỳ vọng. Lượt chạy lại đạt **16/16 PASS, 0 FAIL**. Kết quả theo từng verifier được lưu tại `TASK-079-security-verification.json`.

## Bằng chứng lab có sẵn

- TASK-030 ACL: biên bản ngày 2026-12-03 ghi tài khoản chuẩn `MTRIS\OpenGuardLab` đọc IPC token nhưng không ghi được kho, quản trị viên tạo/xóa probe. Giá trị token không được ghi lại.
- TASK-073 quyền riêng tư/schema: biên bản ngày 2026-12-05; kiểm tra tên bảng/cột read-only, không truy vấn row. Cần xem lại nếu trạng thái lab đã đổi.
- Minh bạch tray/watchdog: verifier TASK-029 kiểm tra boundary và hành vi fail-visible bằng store tạm; không cài hay dừng service. Kiểm tra SCM tích hợp nằm ngoài lượt này.

## Lệnh chạy

Trong PowerShell của tài khoản phát triển `ngomi`:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task079_security_acceptance.py
```

Kết quả người kiểm tra gửi xác nhận in `16/16 PASS; 0 FAIL`; JSON ghi 16 ca thoát mã 0. Kiểm tra ACL dùng biên bản TASK-030 ngày 2026-12-03; schema/privacy dùng biên bản TASK-073 ngày 2026-12-05. Các biên bản này không được chạy lại ngày 2026-12-06. Không chia sẻ token, khóa mã hóa, mật khẩu hoặc dữ liệu database khi gửi kết quả.
