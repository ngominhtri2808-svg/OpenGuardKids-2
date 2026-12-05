# TASK-045 — Đếm thời gian thực

- Trạng thái: Đã triển khai bộ đếm và mô phỏng; chờ chủ dự án chạy verifier, gồm bài lab thật một giờ.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-03/TASK-045.

## Quy tắc

- Đo khoảng thời gian bằng `time.monotonic()` do caller truyền vào; không lấy hiệu giữa hai mốc giờ hệ thống.
- Không cộng khoảng mẫu nếu workstation đang khóa hoặc vừa chuyển trạng thái khóa/mở khóa.
- Khi không có input, cộng tới ngưỡng idle 300 giây; sau hơn 5 phút idle thì dừng. Nếu input mới xuất hiện sau một khoảng idle dài, bắt đầu đếm lại ở mẫu kế tiếp.
- Bộ đếm nhận tuổi input và trạng thái desktop từ nguồn Windows trong tiến trình phiên người dùng. Nếu không xác định được desktop hiện hành thì adapter coi workstation là khóa để không cộng nhầm.
- Tần suất lấy mẫu dự kiến là 1 giây. Sai số tích lũy ở các ranh giới chuyển trạng thái được đối chiếu với đồng hồ độc lập trong bài lab một giờ.

## Giới hạn và xác minh

`UsageCounter` là logic tính thời gian; verifier nhanh mô phỏng một giờ để kiểm tra các khoảng khóa/idle. Chế độ `--live-hour` đọc Windows activity thật, yêu cầu 15 phút dùng máy, 5 phút khóa máy, 10 phút idle sau mở khóa, rồi 30 phút dùng máy. Cần có đồng hồ độc lập và sai số tuyệt đối không quá 30 giây. Chưa nối counter vào Windows Service/khóa máy hoặc daily quota store; bản hiện tại chưa được xác nhận bằng phép đo lab thật.
