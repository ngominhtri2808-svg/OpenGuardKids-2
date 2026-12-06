# TASK-066 — Xếp hạng tên miền

- Trạng thái: Done; verifier với miền tổng hợp PASS ngày 2026-12-05.

## Quyết định thiết kế

- **Thước đo:** số event `domain_query` theo miền chuẩn hóa, trong cùng cửa sổ tám tuần của TASK-064/065. Một event là một lượt truy vấn được agent ghi nhận; nó không chứng minh thời lượng truy cập hoặc nội dung đã xem.
- **Event bị chặn:** không cộng `blocked_domain` vào lượt sử dụng để tránh gộp lần truy cập bị chặn với truy vấn domain thông thường.
- **Gộp và sắp xếp:** miền được gộp không phân biệt hoa/thường; số lượt giảm dần, tie-break theo tên miền chữ cái.
- **Giới hạn:** hiển thị tối đa 10 miền. Không có event phù hợp thì hiển thị trạng thái rỗng, không tạo dữ liệu minh họa.
- **Quyền riêng tư:** chỉ parent đã đăng nhập sở hữu child được xem; subject giải mã chỉ trong lúc tạo response HTML; response `no-store`; không gửi dữ liệu cho bên ngoài.

## Phạm vi triển khai

- `app/services/usage_reports.py`: tổng hợp và xếp hạng miền theo số event, có ngày tham chiếu để tái lập.
- `app/routes/parent_usage_reports.py`: route `/parent/children/{child_id}/usage/domains`, xác thực session và quyền sở hữu child.
- `templates/parent_top_domains_report.html`: biểu đồ top 10, số lượt và trạng thái rỗng.
- `templates/parent_dashboard_real.html`, `templates/parent_usage_report.html`, `templates/parent_top_apps_report.html`: liên kết tới báo cáo miền.

## Giới hạn

Trang chỉ có dữ liệu khi agent gửi event `domain_query`. `blocked_domain` được phân tích riêng và không được xem là lượt sử dụng trong ranking này. Hiện agent lab chưa phát telemetry domain đầy đủ.

## Nghiệm thu

Verifier với 13 miền `.example` an toàn đã PASS: đúng top 10, tie-break, lọc loại event/khoảng thời gian, scope child và trạng thái rỗng. Biên bản: `evidence/TASK-066-top-domains.md`.
