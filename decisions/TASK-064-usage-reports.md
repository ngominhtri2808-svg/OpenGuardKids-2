# TASK-064 — Thống kê thời lượng

- Trạng thái: Done; verifier `scripts/verify_task064_usage_reports.py` PASS ngày 2026-12-05.

## Quyết định thiết kế

- Báo cáo thuộc hồ sơ trẻ và chỉ đọc được bởi phụ huynh đang đăng nhập sở hữu hồ sơ đó.
- Tổng hợp `duration_sec` từ event `app_stop` đã kết thúc phiên. `app_start` không có duration; không cộng lặp cặp start/stop hay tính duration từ các loại event khác.
- Biểu đồ ngày hiển thị 7 ngày gần nhất; biểu đồ tuần hiển thị 8 tuần gần nhất, tuần bắt đầu thứ Hai.
- Nhóm ngày theo giờ Việt Nam UTC+7 (không DST); dùng offset cố định để chạy được trên Windows không có IANA tzdata. Truy vấn mở rộng đủ từ đầu tuần đầu tiên đến đầu ngày kế tiếp để xử lý đúng ranh giới ngày.
- Nếu không có event phù hợp, hiển thị trạng thái chưa có dữ liệu thay vì số liệu demo hoặc suy đoán.
- Báo cáo dùng HTML/CSS, không gửi dữ liệu hoạt động cho dịch vụ biểu đồ bên ngoài.

## Phạm vi triển khai

- `app/routes/parent_usage_reports.py`: route HTML được bảo vệ bởi parent session, transport loopback/HTTPS và ownership của child.
- `app/services/usage_reports.py`: logic tổng hợp dùng chung cho trang và verifier, nhận ngày tham chiếu để tái lập kết quả.
- `templates/parent_usage_report.html`: biểu đồ thanh theo ngày và tuần, tổng từng khoảng, trạng thái rỗng và nhãn múi giờ.
- `app/main.py`: đăng ký router.
- `templates/parent_dashboard_real.html`: liên kết **Thời lượng** ở từng hồ sơ trẻ.
- `scripts/verify_task064_usage_reports.py`: verifier dùng database tạm, dữ liệu thời lượng tổng hợp đã biết, ranh giới ngày UTC+7 và scope child.

## Giới hạn

Biểu đồ chỉ phản ánh các event `app_stop` kèm duration đã được agent gửi lên. Agent/tray lab hiện chưa tạo luồng event sử dụng ứng dụng đầy đủ; nếu chưa có dữ liệu như vậy, trang sẽ báo chưa có dữ liệu. TASK-064 không khẳng định timer demo, quota policy hay yêu cầu xin thêm giờ là dữ liệu thời lượng thực.

## Nghiệm thu

Verifier dùng bộ event có tổng biết trước đã PASS: so sánh tổng ngày/tuần, rollover UTC+7, loại event khác `app_stop`, cách ly child và trạng thái rỗng. Biên bản: `evidence/TASK-064-usage-reports.md`.
