# TASK-028 — Thông báo hiện diện

- Ngày cập nhật: 03/12/2026
- Trạng thái: Done; autostart, biểu tượng và thông báo đã được xác minh dưới tài khoản không thuộc Administrators.
- Căn cứ: Checklist_OpenGuard_Kids.md, NT1, trang 2.

## Thiết kế

- Tray yêu cầu Windows hiển thị balloon notification khi ứng dụng khởi động và giữ icon presence trong notification area.
- `app/tray_agent.py --enable-startup` đăng ký lệnh chạy tray ở HKCU Run; `--disable-startup` gỡ riêng giá trị đó. Không cần cài startup toàn máy hay quyền quản trị.
- Thông báo nêu rõ agent đã khởi động. UI vẫn hiển thị trạng thái demo, không giám sát hoạt động máy.

## Kết quả xác minh

Ngày 2026-12-03, chủ dự án đăng ký HKCU Run dưới `MTRIS\OpenGuardLab`, đăng xuất rồi đăng nhập lại vào desktop tài khoản này và xác nhận ứng dụng tự mở cùng thông báo khởi động. Biểu tượng tray đã đạt xác minh TASK-026 dưới cùng tài khoản. Môi trường: Windows client 25H2 build 26200.9974, 64-bit, PowerShell 5.1, Python 3.14.10. Biên bản: `evidence/TASK-028-presence-notice-verification.md`. TASK-028 Done.
