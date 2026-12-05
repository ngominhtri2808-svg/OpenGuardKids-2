# Biên bản xác minh TASK-040 — Đồng bộ sự kiện theo lô

- Ngày: 2026-12-05.
- Người kiểm tra: Chủ dự án.
- Môi trường: Windows, PowerShell thường; Python môi trường `.venv`.
- Cách chạy: `scripts/verify_task040_event_batch_sync.py`.
- Trạng thái: PASS theo verifier logic.

## Phạm vi

Verifier dùng SQLite server/client tạm, token/khóa mã hóa tổng hợp; không cần Administrator, không cài service và không mở mạng. Nó gọi route trực tiếp trong tiến trình.

Kết quả thực tế do chủ dự án chạy và báo lại:

- Server đã nhận batch nhưng mất ACK; local outbox giữ batch để retry: PASS.
- Retry đúng batch tái sử dụng idempotency key và drain outbox an toàn: PASS.
- Dùng lại key với payload khác bị từ chối, không ghi thêm event: PASS.
- Kết thúc `TASK-040 event-batch verification: PASS`; database tạm đã được xóa, token không in ra.

Giới hạn: không kiểm tra transport Internet thật, retry qua nhiều lần process restart hoặc chu kỳ uploader chạy trong service Windows.

## Kết quả thực tế

Chủ dự án chạy `scripts/verify_task040_event_batch_sync.py` trong PowerShell thường ngày 2026-12-05; toàn bộ đầu ra trên PASS. Kịch bản mô phỏng route trong tiến trình, không gửi batch qua Internet thật.
