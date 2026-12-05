# TASK-038 — Kênh lệnh khẩn

- Mã yêu cầu: E05; căn cứ `Checklist_OpenGuard_Kids.md`, trang 4 và 7.
- Trạng thái: Verifier logic PASS ngày 2026-12-05; hoàn thành theo tiêu chí logic của task.
- Quyết định cuối cùng: Chủ dự án.

## Thiết kế

- WebSocket endpoint `/commands/ws`; khi triển khai bên ngoài phải dùng WSS. Thiết bị gửi bearer access token trong HTTP handshake Authorization, không đặt token trong query string.
- Server truy vấn theo `device_id` trong token và `child_id` của thiết bị. Chỉ lệnh chưa hết hạn, đúng thiết bị và đúng trẻ mới được phát; lệnh `pending` hoặc `received` có thể được nhận lại sau reconnect.
- Kênh kiểm tra hàng đợi mỗi 0,5 giây; mục tiêu phân phối lệnh dưới 5 giây.
- Allow-list loại lệnh: `lock`, `unlock`, `add_time_15m`. Payload chỉ được rỗng; không có shell, script hay mã tùy ý.
- Agent gửi ACK `received` khi nhận, sau đó `applied` hoặc `failed` khi xử lý xong. ACK gắn đúng thiết bị; lặp lại cùng trạng thái cuối là idempotent, trạng thái cuối mâu thuẫn bị từ chối. Có HTTP fallback `POST /commands/{command_id}/ack`.
- Kênh đóng khi access token hết hạn, thiết bị bị thu hồi hoặc kết nối bị ngắt.

## Giới hạn xác minh

Ngày 2026-12-05, chủ dự án chạy `scripts/verify_task038_command_channel.py`; bearer token thiếu bị từ chối, phát lệnh trong dưới 5 giây, ACK WebSocket, lưu bền kết quả, từ chối payload không an toàn và HTTP ACK fallback đều PASS. Biên bản ở `evidence/TASK-038-command-channel-verification.md`.

Verifier dùng database tạm, token tổng hợp và ASGI WebSocket driver trong cùng tiến trình; không cần Administrator/service và không mở socket mạng. Phép đo dưới 5 giây chỉ xác nhận thời gian phân phối trong harness này, không chứng minh độ trễ WSS/TLS ngoài mạng. TASK-038 chưa thực thi khóa/mở khóa Windows thật; tích hợp thi hành lệnh trên agent Windows cần được nghiệm thu ở task tích hợp tương ứng.
