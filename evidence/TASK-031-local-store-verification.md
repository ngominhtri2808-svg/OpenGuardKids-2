# Biên bản xác minh TASK-031 — Kho SQLite cục bộ

- Ngày ghi nhận: 2026-12-03
- Người kiểm tra: Chủ dự án
- Môi trường: Windows PowerShell 5.1; Python 3.14.10; kho ProgramData trên máy thử
- Trạng thái: Hoàn tất; các verifier TASK-031 đều PASS.

## Kết quả đã báo cáo

- `verify_task031_local_store.py` chạy dưới `mtris\openguardlab`: SQLite demo policy init, policy/event persistence sau reopen, WAL và persisted row đều PASS; temporary database đã được dọn.
- `verify_task031_store_acl.ps1` chạy dưới `mtris\openguardlab`: không thể mở database ProgramData để ghi, PASS.
- Sau init, `Get-Service OpenGuardKidsLearningService` báo `Running` sau lệnh start và chờ 3 giây.
- `app.local_store init --data-dir "$env:ProgramData\OpenGuardKids"` hoàn tất và tạo `C:\ProgramData\OpenGuardKids\agent-state.sqlite3`.
- `icacls` báo database chỉ kế thừa `(F)` cho `BUILTIN\Administrators` và `NT AUTHORITY\SYSTEM`.
- `verify_task031_service_store.py` báo PASS, nhưng được chạy trước lệnh init ở trên; kết quả này chưa được tính là xác nhận service đọc database vừa khởi tạo.
- Sau lần init và service start mới nhất, `verify_task031_service_store.py` chạy dưới OpenGuardLab: authenticated service status PASS; ProgramData demo policy readable through service PASS; verifier kết thúc PASS.

## Kết luận

Các phép xác minh TASK-031 đã đạt: SQLite/WAL và persistence tạm, ACL từ chối OpenGuardLab ghi database, service chạy và đọc được policy ProgramData sau lần khởi tạo mới nhất.

Không ghi nhận token IPC hoặc dữ liệu nhạy cảm. TASK-031 Done.
