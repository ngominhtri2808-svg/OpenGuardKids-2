# Tích hợp HTTP xác thực phụ huynh

## Phạm vi

Nối các helper TASK-011–016 thành HTTP flow trong `app/routes/auth.py`:

- `GET /auth/login`: form đăng nhập.
- `GET /auth/csrf`: token bootstrap ngẫu nhiên, cookie HttpOnly/Secure/SameSite=Strict, TTL 10 phút.
- `POST /auth/login`: email/mật khẩu, kiểm tra cùng origin và bootstrap CSRF; tra email bằng HMAC keyed digest; kiểm tra Argon2id và lockout đã có; cấp session cookie 12 giờ và CSRF token theo session.
- `GET /auth/session`: xác thực cookie server-side và cấp lại CSRF token.
- `POST /auth/logout`: yêu cầu session + CSRF + same-origin, thu hồi session và xóa cookie.
- `app/parent_account_admin.py`: tạo tài khoản cục bộ có kiểm soát; không cung cấp signup công khai.

## Giới hạn và bảo vệ

- Mật khẩu chỉ được gửi qua HTTPS; HTTP bị từ chối với peer ngoài loopback. Cookie Secure được bật trên HTTPS; chỉ tắt cờ Secure trong HTTP loopback cục bộ để trình duyệt lab gửi cookie. Không dùng bind LAN HTTP để đăng nhập.
- Email được mã hóa AES-GCM; chỉ HMAC digest keyed được dùng để truy vấn. Giữ ổn định khóa `OPENGUARD_DATA_KEY_B64` và ID tương ứng; mất/thay khóa làm mất khả năng tra tài khoản hoặc giải mã dữ liệu đã lưu.
- Không tạo tài khoản từ web và không thay thế dữ liệu demo bằng dữ liệu thật.
- Route/API mới chưa được chạy verifier hay kiểm thử HTTP; cần chủ dự án chạy thử trên môi trường lab.
- Chưa nối trang đăng nhập vào dashboard demo, chưa có trang quản lý trẻ và chưa có route ghi hạn mức. TASK-057 vẫn In Progress.
