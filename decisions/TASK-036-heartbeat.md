# TASK-036 — Nhịp tim 60 giây

- Ngày cập nhật: 2026-12-04
- Trạng thái: Hoàn thành endpoint, lưu trạng thái gần nhất, scheduler 60 giây và verifier logic. Kết nối HTTP qua socket/TLS và nối scheduler vào agent thật là việc tích hợp sau.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, E03/trang 4; giao thức `decisions/TASK-006-protocol.md`; phụ thuộc TASK-033 và TASK-034.

## Thiết kế

- Agent gọi `POST /heartbeat` với access token bearer. Server xác thực token bằng khóa HMAC hiện có và lấy `device_id` từ token; không tin ID thiết bị do request gửi lên. Thiếu/sai/hết hạn token hoặc thiết bị bị thu hồi bị từ chối.
- Request có đúng ba trường: `agent_status` (`running` hoặc `degraded`), `quota_used_seconds` và `policy_version`. Hai giá trị số là số nguyên không âm; schema từ chối trường dư.
- Bảng `device_heartbeats` lưu duy nhất trạng thái mới nhất cho mỗi device, không tạo một hàng mỗi phút. `devices.last_seen_at` được cập nhật.
- Response cho biết version policy cao nhất hiện có cho child, client đang cần cập nhật hay không, và tối đa 50 lệnh `pending` còn hạn thuộc đúng device/child. Lệnh không đổi trạng thái khi được trả về để heartbeat lặp có thể nhận lại cho tới lúc cơ chế ack của task lệnh xử lý.
- `app/heartbeat_client.py` đặt chu kỳ mặc định 60 giây theo đồng hồ monotonic, gửi ngay lần đầu, không chồng lấn các lần gửi và tránh trôi lịch do request chậm/chỉnh giờ hệ thống.
- Để tránh diễn giải quá mức, server chỉ lưu con số quota do agent báo; định nghĩa ngày quota/reset và kiểm chứng quota thuộc các task hạn mức sau.

## Phạm vi chưa nối

Verifier gọi trực tiếp hàm route trong tiến trình, không dùng socket HTTP; cadence được kiểm tra bằng hằng số và phép tính deadline, không chờ 60 giây thật. Scheduler chưa được nối vào tray/Windows Service; chưa có cấu hình endpoint máy chủ/TLS ở agent. Đây là bước tích hợp tiếp theo, không phải bằng chứng agent hiện đã gửi heartbeat thật.

## Kiểm tra

Ngày 2026-12-04, chủ dự án chạy `scripts/verify_task036_heartbeat.py`; tất cả kiểm tra đều PASS. Biên bản: `evidence/TASK-036-heartbeat-verification.md`. Script kiểm tra lịch 60 giây, schema, bearer token thiếu/sai, lưu status/quota/version, version mới nhất từ policy, lọc command hết hạn/sai thiết bị và lặp lại lệnh chưa ack. Script chạy trong database tạm với token giả. TASK-036 được đánh dấu hoàn thành theo tiêu chí verifier logic. Chưa có kết nối HTTP qua socket hoặc tích hợp scheduler vào tray/Windows Service.
