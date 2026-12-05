# Biên bản xác minh TASK-028 — Thông báo hiện diện

- Ngày: 2026-12-03
- Người kiểm tra: Chủ dự án
- Môi trường: Windows client 25H2, build 26200.9974, 64-bit; Windows PowerShell 5.1; Python 3.14.10
- Tài khoản nghiệm thu: MTRIS\OpenGuardLab (không thuộc Administrators; đăng nhập desktop Windows đầy đủ).

## Kết quả

1. Lệnh `python.exe -m app.tray_agent --enable-startup` báo `Tray startup registered for the current user.` trong hồ sơ OpenGuardLab.
2. Sau lần đăng xuất/đăng nhập mới vào OpenGuardLab, OpenGuard Kids tự khởi động.
3. Người kiểm tra xác nhận cửa sổ và thông báo khởi động xuất hiện; biểu tượng khay đã được xác minh dưới cùng tài khoản trong TASK-026.

TASK-028 đạt: autostart theo người dùng chạy sau đăng nhập mới dưới tài khoản chuẩn; cửa sổ và thông báo hiện diện xuất hiện. Biểu tượng khay đạt kiểm tra riêng ở TASK-026.
