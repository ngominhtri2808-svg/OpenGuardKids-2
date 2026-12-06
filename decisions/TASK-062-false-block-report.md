# TASK-062 — Báo chặn nhầm

## Quyết định thiết kế

- Báo cáo chặn nhầm là một loại yêu cầu riêng, không phải UsageEvent: event schema TASK-009 chỉ cho phép các loại được duyệt và không có `false_block_report`. Vì vậy TASK-062 dùng bảng `false_block_reports`, không mở rộng bảy trường sự kiện hoặc gán nhầm sang `unlock_request`.
- Thiết bị chỉ gửi `domain` đã chuẩn hóa thành miền đăng ký cấp hai. API lấy `child_id`/`device_id` từ bearer token đã xác thực; client không được tự chọn hồ sơ. Miền được mã hóa bằng DataCipher với mục đích riêng `false_block_reports.domain`.
- Phụ huynh chỉ đọc báo cáo qua session đã đăng nhập và truy vấn ownership cho child. Giao diện hiển thị miền, trạng thái chờ, thời gian, fingerprint tối thiểu và ID thiết bị.
- Báo cáo không tự thêm miền vào allow-list, không sửa policy và không chặn/làm gián đoạn quyết định hiện hành. Việc duyệt/từ chối và phản hồi thuộc TASK-063.
- Windows balloon notification không hỗ trợ action button trong giao diện hiện tại. Nội dung chỉ dẫn bấm thông báo hoặc biểu tượng khay; cửa sổ tray có nút gửi báo cáo. Luồng demo dùng miền reserved `.example`.

## Phạm vi triển khai

- `app/schemas/false_block_reports.py`: chỉ nhận trường `domain`, từ chối dữ liệu thừa và hostname không ở dạng miền cấp hai chuẩn.
- `app/routes/false_block_reports.py`: `POST /reports/false-block`, yêu cầu device bearer hợp lệ và lưu miền mã hóa gắn với thiết bị/trẻ lấy từ token.
- `app/models.py`: bảng `false_block_reports` lưu trạng thái `pending` và thời điểm; được tạo bởi `Base.metadata.create_all` khi API mở store.
- `app/tray_agent.py`: chế độ `--report-false-block`; thông báo demo có thể chạy cùng `--demo-blocked-domain`.
- `app/routes/parent_policies.py`, `templates/parent_false_block_reports.html`, `templates/parent_dashboard_real.html`: trang danh sách theo child, với kiểm tra session và ownership của phụ huynh.

## Nghiệm thu

Chủ dự án xác nhận end-to-end ngày 2026-12-05: portal hiển thị `blocked-demo.example`, trạng thái **Chờ xem lại**, platform Windows, agent `0.1.0-lab`, device ID `ac07f092-cb80-438d-8f74-b70b819fe8ac`, mã báo cáo `f13ada2c-203c-4350-9f36-f2f16d5759c3`, thời gian 18:06:45 ngày 05/12/2026. TASK-062 Done theo tiêu chí gửi từ thông báo và phụ huynh nhận miền tối thiểu đúng thiết bị. Chưa có xử lý phản hồi; đó là TASK-063. Biên bản: `evidence/TASK-062-false-block-report.md`.
