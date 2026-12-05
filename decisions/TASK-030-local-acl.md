# TASK-030 — Quyền cục bộ

- Ngày cập nhật: 03/12/2026
- Trạng thái: Done; ACL đã provision và xác minh dưới Administrator cùng tài khoản chuẩn.
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-16, trang 4, 7.

## Thiết kế

- `scripts/provision_task030_acl.ps1` yêu cầu PowerShell Administrator và tên tài khoản lab không thuộc Administrators.
- `%ProgramData%\OpenGuardKids` cấp Full Control cho SYSTEM/Administrators; tài khoản chuẩn chỉ được quyền traverse ở thư mục gốc, không đọc/ghi DB.
- Thư mục `IPC` và file `tray.token` cấp quyền đọc cho Users để UI chạy dưới tài khoản chuẩn; chỉ SYSTEM/Administrators được sửa token.
- Script tạo token ngẫu nhiên một lần, giữ nguyên khi chạy lại, đặt lại ACL kế thừa cũ trong kho và không thay đổi tài khoản người dùng. Không khởi tạo SQLite; đó là TASK-031.

## Kiểm tra còn lại

Ngày 2026-12-03, chủ dự án provision ACL cho `MTRIS\OpenGuardLab`; icacls xử lý thành công, verifier dưới PowerShell Administrator xác nhận tạo/xóa tệp thử, verifier dưới OpenGuardLab xác nhận đọc token và bị từ chối ghi kho. Không hiển thị token. Biên bản: `evidence/TASK-030-acl-verification.md`. SQLite chưa khởi tạo; thuộc TASK-031. TASK-030 Done.
