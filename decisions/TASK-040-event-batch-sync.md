# TASK-040 — Đồng bộ sự kiện theo lô

- Yêu cầu: E07; căn cứ `Checklist_OpenGuard_Kids.md`, trang 4.
- Trạng thái: Verifier logic PASS ngày 2026-12-05; hoàn thành theo phạm vi prototype.
- Căn cứ thiết kế: TASK-009 schema bảy trường, TASK-021 mã hóa dữ liệu, TASK-024 scope sở hữu và TASK-039 outbox ngoại tuyến.

## Giao thức và xử lý

- `POST /events` yêu cầu bearer token device và `Idempotency-Key`; body chứa 1–100 event đúng schema F3-01. Tất cả event phải thuộc device/child trong token; schema/scope sai không ghi batch một phần.
- Agent chọn tối đa 100 event đầu tiên trong SQLite outbox. Idempotency key ổn định được tạo từ ID ngẫu nhiên cục bộ của đúng lát outbox, không đưa ID event thành trường nghiệp vụ.
- Server hash idempotency key và digest canonical của batch; lưu chúng trong `event_batch_keys`, tách khỏi `usage_events`. Hash key được scope theo device.
- Cùng key/cùng digest: server không tạo event mới và trả `accepted=0`, `duplicates=độ dài batch`. Cùng key/digest khác: trả `409`; không sửa dữ liệu đã nhận.
- Event rows và idempotency record được ghi trong cùng transaction; subject mã hóa AES-GCM khi lưu.
- Agent chỉ xóa event IDs khỏi outbox khi `accepted + duplicates` khớp toàn bộ batch và `rejected` rỗng. Lỗi mạng, ACK mất hoặc ACK thiếu giữ nguyên queue để retry cùng batch/key.

## Giới hạn xác minh

Ngày 2026-12-05, chủ dự án chạy `scripts/verify_task040_event_batch_sync.py`; server commit nhưng mất ACK, retry cùng key, và key reuse với payload khác đều PASS. Biên bản: `evidence/TASK-040-event-batch-verification.md`.

Verifier mô phỏng server commit xong nhưng response bị mất, rồi gửi lại batch qua route trong tiến trình. Nó kiểm tra dữ liệu/thời lượng không tăng hai lần, key ổn định, payload conflict bị từ chối, outbox chỉ drain sau ACK đầy đủ và subject được mã hóa. Chưa gửi qua Internet thật, chưa tích hợp uploader định kỳ vào Windows Service và chưa xác minh báo cáo/thống kê downstream.

