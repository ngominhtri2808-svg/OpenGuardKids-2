# Biên bản xác minh TASK-030 — ACL kho cục bộ

- Ngày: 2026-12-03
- Người kiểm tra: Chủ dự án
- Môi trường: Windows client 25H2, build 26200.9974, 64-bit; Windows PowerShell 5.1
- Tài khoản chuẩn: MTRIS\OpenGuardLab (không thuộc Administrators)
- Tài khoản quản trị kiểm tra: MTRIS\ngomi

## Kết quả

- `provision_task030_acl.ps1 -ChildAccount MTRIS\OpenGuardLab` hoàn tất; icacls xử lý ACL với 0 lỗi.
- PowerShell Administrator: `verify_task030_acl.ps1` xác nhận tạo/xóa tệp thử thành công.
- PowerShell chạy dưới OpenGuardLab: verifier xác nhận đọc được IPC token mà không hiển thị nội dung; ghi vào kho ProgramData bị từ chối.
- SQLite chưa được khởi tạo; đó là bước riêng của TASK-031.

TASK-030 đạt.
