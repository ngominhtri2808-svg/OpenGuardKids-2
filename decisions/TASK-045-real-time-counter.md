# TASK-045 — Đếm thời gian thực

- Trạng thái Done. Bài lab thật 60 phút trên Windows 11 đạt ngày 11/12/2026 theo log VM và xác nhận sai số ≤30 giây bằng đồng hồ điện thoại của chủ dự án.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-03/TASK-045.

## Quy tắc

- Đo khoảng thời gian bằng `time.monotonic()` do caller truyền vào; không lấy hiệu giữa hai mốc giờ hệ thống.
- Không cộng khoảng mẫu nếu workstation đang khóa hoặc vừa chuyển trạng thái khóa/mở khóa.
- Khi không có input, cộng tới ngưỡng idle 300 giây; sau hơn 5 phút idle thì dừng. Nếu input mới xuất hiện sau một khoảng idle dài, bắt đầu đếm lại ở mẫu kế tiếp.
- Nguồn Windows trong phiên người dùng đọc tuổi của thao tác cuối. Nguồn xác minh phiên WTS đang hoạt động và mở khóa trước khi kiểm tra desktop nhận input. Nếu một trong hai kiểm tra không xác nhận trạng thái mở khóa, bộ đếm coi mẫu đó là khóa.
- Tần suất lấy mẫu dự kiến là 1 giây. Sai số tích lũy ở các ranh giới chuyển trạng thái được đối chiếu với đồng hồ độc lập trong bài lab một giờ.

## Giới hạn và xác minh

Tray gửi mẫu hoạt động đến Agent runtime. Runtime dùng `UsageCounter` để ghi thời lượng vào kho quota ngày. Verifier nhanh mô phỏng các khoảng khóa và idle. Preflight xác minh tín hiệu Windows trong phiên thật trước khi chạy `--live-hour`. Bài một giờ gồm 15 phút dùng máy, 5 phút khóa, 10 phút idle sau mở khóa và 30 phút dùng tiếp. Verifier tính thời gian tham chiếu từ các mốc trên đồng hồ độc lập. Sai số tối đa là 30 giây. Xem [biên bản TASK-045](../evidence/TASK-045-real-time-counter-verification.md).
