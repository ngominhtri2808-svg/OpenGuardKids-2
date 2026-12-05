# TASK-027 — Kết nối nội bộ

- Ngày cập nhật: 03/12/2026
- Trạng thái: Done cho kênh cục bộ cô lập; verifier Windows lab đã chạy thành công.
- Căn cứ: Checklist_OpenGuard_Kids.md, A07, trang 3.

## Thiết kế

- `app/local_channel.py` bind cố định `127.0.0.1:45731`; từ chối cấu hình bind khác.
- Yêu cầu HTTP cần `Authorization: Bearer ...`; so sánh token constant-time. Request khác token trả 401, body event sai trả 400, body quá lớn trả 413.
- API đọc status/policy và nhận event theo đúng schema bảy trường TASK-009; không chấp nhận trường thừa như URL đầy đủ. Log HTTP được tắt để tránh ghi payload.
- Token nằm trong `%ProgramData%\OpenGuardKids\IPC\tray.token`; Users có quyền đọc token để chạy tray chuẩn, chỉ SYSTEM/Administrators có quyền sửa.

## Kết quả xác minh

Ngày 2026-12-03, chủ dự án chạy `scripts/verify_task027_local_channel.py` trên Windows client 25H2 build 26200.9974, 64-bit, PowerShell 5.1, Python 3.14.10. Tất cả kiểm tra bind loopback, bearer token, status/policy, schema event và giới hạn body đều PASS; tiến trình kết thúc sạch và dọn database tạm. Biên bản: `evidence/TASK-027-local-channel-verification.md`. Tích hợp end-to-end service–tray với kho/token ProgramData sẽ được kiểm tra ở giai đoạn tích hợp TASK-030/031. Token dùng chung trong một tài khoản Windows không phân biệt tiến trình cùng user; phạm vi bảo vệ là loopback và bearer token, không phải ranh giới chống malware chạy cùng tài khoản.
