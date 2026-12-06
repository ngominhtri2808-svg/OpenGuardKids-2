# TASK-061 — Xin thêm giờ

## Quyết định

- Dùng event type `unlock_request` thuộc event schema bảy trường hiện có, thay vì thêm bảng hoặc thay đổi schema event. `duration_sec=900` biểu thị yêu cầu 15 phút; subject cố định `extra_time`, không thu nội dung tự do.
- Tray lab có nút **Xin thêm 15 phút** khi được chạy với `--request-extra-time`. Người giám hộ tạo pairing code qua luồng consent hiện có; access token thiết bị chỉ giữ trong bộ nhớ tray, không in hoặc lưu ra file.
- Tray gửi event trực tiếp tới `/events` bằng bearer thiết bị và idempotency key. API event batch kiểm tra child/device scope, mã hóa subject và lưu bền vững.
- Trang phụ huynh nằm dưới hồ sơ trẻ, chỉ session của đúng phụ huynh được xem. Danh sách hiển thị số phút, thời gian, device fingerprint và device ID.
- Trạng thái là yêu cầu chờ xem; không tự phát lệnh `add_time_15m`, không phê duyệt hay gia hạn quota. Việc phụ huynh phản hồi sẽ thuộc luồng/task riêng.
- Mỗi lần enrollment tạo một device lab record. Hiện tại request client không lưu credential để tái sử dụng sau khi đóng cửa sổ.

## Phạm vi nghiệm thu

Chủ dự án gửi ảnh portal ngày 2026-12-05 xác nhận request 15 phút hiển thị trong hồ sơ trẻ đúng device Windows, agent `0.1.0-lab`, ID `8715afa7-cdef-454a-a66d-3476af799b36`, event ID 1. TASK-061 Done theo tiêu chí trẻ gửi và phụ huynh thấy đúng yêu cầu/thiết bị. Luồng chưa phê duyệt và không cộng giờ tự động.

## Tệp

- `app/tray_agent.py`
- `app/routes/events.py`
- `app/services/event_batches.py`
- `app/schemas/events.py`
- `app/routes/parent_policies.py`
- `templates/parent_requests.html`
- `templates/parent_dashboard_real.html`
- `evidence/TASK-061-extra-time-request.md`
