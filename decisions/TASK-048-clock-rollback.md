# Quyết định TASK-048 — Chống lùi đồng hồ

- Trạng thái: Đã chốt thiết kế; triển khai và chờ xác minh trên máy người dùng.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-06/TASK-048 và lược đồ sự kiện TASK-009.

## Quyết định

Agent duy trì một mốc UTC logic không giảm trong SQLite. Mốc được nâng theo `time.monotonic()` giữa các lần quan sát; giờ hệ thống đi lùi không làm ngày quota hiệu lực lùi theo. Hàm `record_daily_usage_with_clock_guard()` lấy ngày quota từ giờ UTC logic sau khi đổi sang múi giờ địa phương, tránh gọi quota bằng ngày hệ thống bị lùi.

Phát hiện chỉnh lùi được ghi vào bảng riêng `clock_rollback_events`, cùng mốc thời gian logic tại `clock_guard_state`. Không thêm loại sự kiện hoặc trường vào payload bảy trường TASK-009. Một đợt lùi liên tục chỉ tạo một bản ghi; khởi động lại trong khi giờ vẫn lùi tạo bản ghi mới để ghi nhận phát hiện lúc khởi động.

## Phạm vi và giới hạn

- Mốc được lưu bền vững nên bảo vệ qua lần mở lại ứng dụng trên cùng kho SQLite.
- Monotonic clock không tồn tại qua reboot. Sau khi máy khởi động lại, mốc lưu bền vững chặn giờ hệ thống thấp hơn mốc; thời gian thực đã trôi qua khi máy tắt không thể được khôi phục chỉ từ monotonic clock.
- Thời điểm hiệu lực là mốc dùng cho quota; việc áp dụng vào luồng thực tế cần caller lấy `effective_local_day` từ `ClockRollbackGuard`, không tự tính ngày quota từ đồng hồ hệ thống.
- Bản xác minh tự động mô phỏng lùi ba giờ, không chỉnh đồng hồ Windows thật.

## Đầu ra

`app/clock_guard.py`, phần lưu trạng thái/bản ghi trong `app/local_store.py`, `app/daily_quota.py`, và `scripts/verify_task048_clock_rollback.py`.

