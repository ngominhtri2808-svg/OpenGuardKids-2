# TASK-024 — Quyền sở hữu tại tầng truy vấn

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-14, trang 7.
- Trạng thái: Repository ownership-scoped queries hoàn thành cho các bảng có dữ liệu gia đình.

## Quy tắc

- Mọi thao tác parent lấy dữ liệu qua repository lọc `Child.parent_id` trong chính query; không tải theo ID trước rồi mới kiểm quyền.
- Các entity gắn gián tiếp (Device, Policy, UsageEvent, Command, EventBatchKey) được JOIN qua Child. Event/Command còn yêu cầu cặp `child_id` và `device_id` nhất quán.
- Pairing code phải vừa do parent tạo vừa trỏ tới child thuộc parent đó.
- Audit lọc theo `audit_records.parent_id`. Bản ghi audit thiếu scope (ví dụ bản ghi cũ/legacy) không trả về cho parent; query đóng khi thiếu thông tin sở hữu.
- ID không thuộc owner trả `None`/danh sách rỗng để không tiết lộ record có tồn tại hay không.
- Role authorization (TASK-023) không thay thế ownership query. Route phải dùng cả kiểm role và repository scope.

## Phạm vi helper

`app/repositories.py` cung cấp các truy vấn lấy/list theo parent cho children, devices, policies, usage events, commands, pairing codes, event batch keys và audit.

`AuditRecord.parent_id` là scope rõ ràng cho audit, kèm index theo parent/thời gian. Khi ghi audit, service phải lấy parent scope từ đối tượng đã xác minh trong DB, không lấy trực tiếp từ request. Database cũ cần migration có version/backup; `create_all()` không tự thêm cột.

## Kiểm chứng

Chạy `python .\scripts\verify_task024_ownership_queries.py` trong virtualenv:

```text
Parent/child/device ownership queries: PASS
Policy/event/command cross-family lookups: PASS (no result)
Pairing code/idempotency/audit scope: PASS (unscoped audit fails closed)
Temporary database: removed automatically
TASK-024 ownership-query verification: PASS
```

Script tạo hai gia đình tổng hợp; thử ID chéo và cả hàng có FK riêng hợp lệ nhưng child/device hoặc parent/child không khớp. DB tạm tự xóa.
