# TASK-009 — Lược đồ sự kiện tối thiểu

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F3-01, trang 6.
- Trạng thái: Hoàn thành.

## Payload hợp lệ

```json
{
  "ts": "2026-12-03T10:00:00Z",
  "device_id": "device-demo-01",
  "child_id": "child-demo-01",
  "type": "domain_query",
  "subject": "school.edu.vn",
  "duration_sec": 0,
  "policy_id": "policy-demo-01"
}
```

Chỉ nhận đúng bảy khóa: `ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`. `duration_sec` và `policy_id` có thể null nhưng khóa vẫn phải có. Payload dư trường bị từ chối (`extra="forbid"`).

## Quy tắc kiểm tra

- `ts` phải có múi giờ và được chuẩn hóa UTC.
- `type` chỉ thuộc allow-list F3-01: `app_start`, `app_stop`, `domain_query`, `blocked_app`, `blocked_domain`, `quota_warning`, `locked`, `unlock_request`, `override_granted`.
- `duration_sec` là số nguyên không âm hoặc null; không nhận float.
- `device_id`, `child_id`, `policy_id` có định dạng ID giới hạn ký tự.
- `app_start`, `app_stop`, `blocked_app` yêu cầu tên ứng dụng; không nhận đường dẫn hay URL.
- `domain_query`, `blocked_domain` yêu cầu tên miền đăng ký chuẩn hóa; không nhận scheme, path, query, fragment hay subdomain.
- Các event type còn lại nhận tên ứng dụng hoặc tên miền chuẩn hóa.

Schema Pydantic tại `app/schemas/events.py`; field `type` giữ nguyên tên wire. `app/services/event_ingestion.py` validate toàn bộ payload trước khi tạo/flush row; payload sai bị từ chối trước bước mã hóa và ghi DB. Route gọi service sau này vẫn phải kiểm tra device/child ownership theo TASK-024. Khi lưu DB, subject được mã hóa ở các cột ciphertext theo TASK-007/TASK-021; cột nội bộ không làm tăng số trường payload.

## Hậu tố tên miền

V1 dùng allow-list hậu tố nhiều nhãn phổ biến (`edu.vn`, `com.vn`, `co.uk` và một số hậu tố khác) để xác định tên miền đăng ký mà không tải dữ liệu bên ngoài. Danh sách này có giới hạn; phải đối chiếu và cập nhật cùng bộ dữ liệu thật ở TASK-051. Nếu bộ test dùng hậu tố chưa liệt kê, không nới lỏng để nhận subdomain; bổ sung suffix hợp lệ hoặc dùng PSL đã duyệt.

## Kiểm chứng

Lệnh: `.\.venv\Scripts\python.exe .\scripts\verify_task009_event_schema.py`.

```text
Seven-field domain event: PASS (persisted one synthetic row)
Extra URL field: PASS (rejected)
Full URL in subject: PASS (rejected)
Subdomain instead of canonical domain: PASS (rejected)
Subdomain under .edu.vn: PASS (rejected)
Unapproved event type: PASS (rejected)
Naive timestamp: PASS (rejected)
Negative duration: PASS (rejected)
Float duration: PASS (rejected)
Invalid payload persistence: PASS (row count unchanged)
Application-name subject: PASS
Multi-label public-suffix domain: PASS
Temporary database: removed automatically
TASK-009 event schema verification: PASS
```

Script chỉ dùng dữ liệu giả trong database tạm, không ghi vào database ứng dụng và tự xóa sau khi chạy.
