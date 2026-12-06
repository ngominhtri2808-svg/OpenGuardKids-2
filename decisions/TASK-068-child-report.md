# TASK-068 — Báo cáo dành cho trẻ

## Quyết định thiết kế

- Tạo trang đọc-only “Hôm nay em đã dùng gì?” bằng tiếng Việt đơn giản, hình minh họa và bố cục phù hợp màn hình nhỏ.
- Dùng trực tiếp các hàm tổng hợp của TASK-064–067 để cùng hồ sơ trẻ, ngày theo UTC+7, top 10 app/miền và cửa sổ tám tuần. Không tạo một cách tính báo cáo thứ hai.
- Giữ số liệu miền là lượt truy vấn, không gọi đó là thời lượng truy cập. Thời lượng chỉ lấy từ phiên ứng dụng đã kết thúc.
- Vì hiện chưa có đăng nhập/danh tính riêng cho trẻ, trang nằm sau session phụ huynh và quyền sở hữu hồ sơ; phụ huynh mở trang để trẻ cùng xem. Không coi đây là phiên xác thực trẻ.
- Trang không có nút sửa chính sách hay duyệt yêu cầu; response đặt `Cache-Control: no-store`.

## Phạm vi triển khai

- `app/routes/parent_usage_reports.py`: route `/parent/children/{child_id}/child-report`, xác thực session và quyền sở hữu hồ sơ, lấy các báo cáo từ cùng service.
- `templates/child_friendly_report.html`: giao diện thân thiện cho trẻ.
- `templates/parent_dashboard_real.html`: liên kết **Xem trước báo cáo trẻ** trong phiên phụ huynh; TASK-070 bổ sung nút **Chuyển giao cho trẻ**.

## Tiêu chí xác minh còn lại

Verifier tự động đã đối chiếu trang render với các bộ tổng hợp phụ huynh trên dữ liệu tổng hợp; kết quả PASS ngày 2026-12-05. TASK-068 Done theo tiêu chí phần mềm. Việc xác nhận có dữ liệu thật từ agent trên lab và xem thủ công trên trình duyệt là bước tích hợp/quan sát bổ sung, không nằm trong kết quả verifier này.
