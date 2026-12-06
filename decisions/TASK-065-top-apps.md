# TASK-065 — Xếp hạng ứng dụng

- Trạng thái: Done; verifier tổng hợp PASS ngày 2026-12-05.

## Quyết định thiết kế

- **Thước đo:** tổng `duration_sec` lớn hơn 0 của các event `app_stop` trong cùng cửa sổ tám tuần của TASK-064. Phiên kết thúc là một quan sát thời lượng; không cộng `app_start` hoặc event chặn để tránh suy ra thời gian không có trong dữ liệu.
- **Gộp phiên:** các tên ứng dụng được gộp không phân biệt hoa/thường; mỗi phiên kết thúc cộng duration vào tổng của ứng dụng.
- **Sắp xếp:** duration giảm dần; nếu bằng nhau thì tên ứng dụng theo thứ tự chữ cái không phân biệt hoa/thường, sau đó theo tên gốc để ổn định.
- **Giới hạn:** hiển thị tối đa 10 ứng dụng. Không có event hợp lệ thì hiển thị trạng thái rỗng, không tạo dữ liệu minh họa.
- **Quyền riêng tư:** chỉ parent đã đăng nhập sở hữu child được xem; subject giải mã chỉ trong lúc tạo response HTML; không gửi cho dịch vụ bên ngoài; response `no-store`.

## Phạm vi triển khai

- `app/services/usage_reports.py`: tổng hợp và xếp hạng có thể tái lập, giới hạn ngày tham chiếu để verifier dùng bộ dữ liệu cố định.
- `app/routes/parent_usage_reports.py`: route `/parent/children/{child_id}/usage/apps`, xác thực session và quyền sở hữu child.
- `templates/parent_top_apps_report.html`: biểu đồ thanh top 10, tổng thời lượng và trạng thái rỗng.
- `templates/parent_dashboard_real.html`: liên kết top ứng dụng trong hồ sơ trẻ.

## Giới hạn

Trang chỉ có dữ liệu khi agent đã gửi các event `app_stop` có subject ứng dụng và duration. Timer demo trên tray không phải dữ liệu xếp hạng. Báo cáo không đánh giá độ phù hợp của ứng dụng.

## Nghiệm thu

Verifier dùng bộ dữ liệu hơn 10 ứng dụng giả lập đã PASS: đúng thứ tự top 10, gộp session, tie-break theo chữ cái, lọc event/khoảng thời gian, scope child và trạng thái rỗng. Biên bản: `evidence/TASK-065-top-apps.md`.
