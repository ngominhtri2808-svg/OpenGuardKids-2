# Biên bản tích hợp HTTP xác thực phụ huynh

- Ngày triển khai: 2026-12-05
- Trạng thái: Chủ dự án xác nhận đăng nhập và đăng xuất hoạt động sau khi sửa cờ cookie cho HTTP loopback.

Đã thêm các endpoint `GET /auth/login`, `GET /auth/csrf`, `POST /auth/login`, `GET /auth/session`, `POST /auth/logout`; thêm lệnh provisioning tài khoản cục bộ và helper HMAC lookup email. Route dùng helper password/lockout/session/CSRF/IP limit sẵn có.

Trong quá trình thử, lần đầu đăng xuất từng báo `session_cookie_not_active_on_logout`, và traceback sau đó cho thấy phản hồi logout không có status (`None`), làm Uvicorn lỗi. Route đã được sửa để trả `204 No Content` và xử lý cookie phiên cũ theo kiểu idempotent. Nút đăng xuất cũng bị khóa trong lúc request chạy để tránh gửi yêu cầu đồng thời.

Chủ dự án tiếp tục ghi nhận `GET /auth/session` trả 401 sau khi đăng nhập rồi tải lại. Cookie được chỉnh theo scheme: Secure trên HTTPS; chỉ tắt Secure khi API chấp nhận HTTP loopback. Sau khi khởi động lại API và xóa cookie cũ, chủ dự án xác nhận đăng nhập và đăng xuất hoạt động ngày 2026-12-05.

Chưa có log riêng xác nhận `GET /auth/session` trả 200 sau lần refresh cuối. Mật khẩu qua HTTP chỉ được chấp nhận loopback; không bind API xác thực ra LAN bằng HTTP. Trang đăng nhập chưa nối sang dashboard phụ huynh và policy chưa được lưu/đồng bộ tới agent.
