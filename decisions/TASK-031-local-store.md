# TASK-031 — Kho cục bộ

- Ngày cập nhật: 03/12/2026
- Trạng thái: TASK-031 Done; đã xác minh WAL/persistence, ACL database và service đọc policy ProgramData sau init/restart.
- Căn cứ: Checklist_OpenGuard_Kids.md, A08, trang 4; TASK-009/030.

## Thiết kế

- `app/local_store.py` lưu tại `%ProgramData%\OpenGuardKids\agent-state.sqlite3`, bật WAL, giữ một policy mới nhất cùng revision/timestamp và bảng pending event.
- Khi kho mới, tạo policy đếm ngược demo 3.600 giây. Đây là dữ liệu minh họa, không phải policy đã đồng bộ/ký và không thực thi trên thiết bị.
- Event được kiểm bằng schema TASK-009 trước khi xếp hàng; payload có field thừa bị từ chối.
- TASK-030 đặt ACL/token bằng `scripts/provision_task030_acl.ps1`; TASK-031 khởi tạo SQLite riêng bằng `python -m app.local_store init --data-dir %ProgramData%\OpenGuardKids`.

## Kết quả xác minh

Ngày 2026-12-03, chủ dự án xác nhận ProgramData init; `icacls` chỉ cấp Full Control cho Administrators/SYSTEM; verifier SQLite/WAL/policy/event PASS; ACL từ chối ghi của OpenGuardLab PASS; service báo Running; service-store verifier sau lần init mới nhất xác nhận status và policy đều PASS. Biên bản: `evidence/TASK-031-local-store-verification.md`. TASK-031 Done.
