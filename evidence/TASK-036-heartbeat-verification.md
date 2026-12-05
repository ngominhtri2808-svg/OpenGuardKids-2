# Biên bản xác minh TASK-036 — Nhịp tim 60 giây

- Ngày: 2026-12-04
- Người kiểm tra: Chủ dự án
- Cách chạy: Windows PowerShell; database tổng hợp trong thư mục tạm, token giả.
- Trạng thái: Logic heartbeat PASS; kết nối mạng thật từ agent còn chờ tích hợp.

## Kết quả

Chủ dự án chạy `scripts/verify_task036_heartbeat.py`; verifier báo:

- `60-second monotonic cadence and immediate first heartbeat: PASS`
- `Heartbeat schema validates status/quota/version and rejects extra fields: PASS`
- `Missing bearer token rejected (HTTP 401): PASS`
- `Invalid bearer token rejected (HTTP 401): PASS`
- `Authenticated heartbeat status/quota persistence and policy version response: PASS`
- `Only unexpired commands for the authenticated device are returned: PASS`
- `Subsequent heartbeat refreshes latest state and repeats unacknowledged command: PASS`
- Kết thúc `TASK-036 heartbeat verification: PASS`; database tạm đã được xóa, token không in ra.

## Còn chờ

Verifier gọi route trực tiếp trong cùng tiến trình, chưa gửi HTTP qua socket. Scheduler 60 giây cũng chưa được nối vào tray/Windows Service. Việc kết nối agent với máy chủ qua mạng và TLS thuộc bước tích hợp sau.
