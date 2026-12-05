# TASK-056 — Bảng điều khiển phụ huynh

## Quyết định

Chọn Jinja2 server-rendered HTML cho dashboard demo responsive, không thêm React/HTMX ở giai đoạn này. Dashboard chạy bằng một ASGI app riêng (`app.dashboard_demo`) để có thể mở trên điện thoại trong mạng LAN mà không đưa các route API thật ra mạng. Tất cả nội dung là dữ liệu giả; các nút chưa thực hiện thao tác.

## Phạm vi

- Bố cục responsive cho điện thoại và máy tính.
- Hiển thị hồ sơ trẻ, trạng thái thiết bị, thời gian sử dụng và hoạt động mẫu.
- Không đọc database, không xác thực tài khoản, không thay đổi chính sách hoặc gửi lệnh tới thiết bị.
- Nghiệm thu cần mở bằng trình duyệt điện thoại và máy tính, xác nhận các phần chính không bị khuất.

## Tệp

- `app/dashboard_demo.py`
- `templates/parent_dashboard.html`
- `requirements.txt`
- `evidence/TASK-056-parent-dashboard.md`

Chủ dự án xác nhận giao diện hiển thị đầy đủ, không bị khuất trên máy tính và điện thoại ngày 2026-12-05. TASK-056 Done theo phạm vi nghiệm thu dashboard demo responsive; chưa bao gồm đăng nhập hoặc điều khiển thiết bị thật.
