# TASK-041 — Áp dụng hết hạn ngoại tuyến

- Yêu cầu: E08; căn cứ `Checklist_OpenGuard_Kids.md`, trang 4.
- Trạng thái: Verifier logic PASS ngày 2026-12-05; hoàn thành theo phạm vi prototype.
- Quyết định gốc: TASK-003, ngưỡng N = 7 × 24 giờ từ lần xác minh server thành công cuối.

## Hành vi

- `offline_policy_status()` cung cấp `effective_policy` tách biệt khỏi bản cache thô.
- Trước N giây: trạng thái `cached_valid`; policy đã xác minh gần nhất giữ nguyên các quy tắc.
- Tại đúng N giây và sau đó khi chưa xác minh được server: trạng thái `limited_fail_open`, `enforcement_enabled=false`; `effective_policy` không chứa quota, lịch hoặc danh sách chặn cũ.
- Danh sách `safety_exceptions` từ policy đã ký được giữ nguyên trong policy hiệu lực, và `emergency_calls_allowed=true` luôn được xuất ra. Bản cache gốc không bị sửa/xóa.
- Sau khi kết nối và policy được xác minh thành công, mốc xác minh mới khôi phục policy hiệu lực theo cache đã xác minh.
- `GET /v1/policy` trả payload hiệu lực, không trả các hard rules đã hết hạn cho consumer cục bộ.

## Giới hạn

Ngày 2026-12-05, chủ dự án chạy `scripts/verify_task041_offline_expiry.py`; N−1 giây, tại N, sau N qua lần mở lại store và phục hồi policy đều PASS. Biên bản: `evidence/TASK-041-offline-expiry-verification.md`.

Verifier dùng thời gian giả lập và store tạm; không mất mạng vật lý hay thao tác đồng hồ. Bản học chưa có enforcement engine để khóa/chặn thật. `safety_exceptions` hiện được bảo toàn như dữ liệu; TASK-042 sẽ định nghĩa schema/danh sách cho phép và kiểm tra hành vi an toàn cụ thể. Chống lùi đồng hồ thuộc TASK-048.

