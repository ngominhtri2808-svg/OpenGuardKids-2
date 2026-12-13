# Tích hợp HTTP xác thực phụ huynh

## Phạm vi

Nối các helper TASK-011–016 thành HTTP flow trong `app/routes/auth.py`:

- `GET /auth/login`: form đăng nhập, có liên kết tới đăng ký.
- `GET/POST /auth/register`: tạo tài khoản phụ huynh qua HTTPS/loopback với CSRF, Argon2id, email mã hóa và giới hạn IP riêng.
- `GET /auth/csrf`: token bootstrap ngẫu nhiên, cookie HttpOnly/Secure/SameSite=Strict, TTL 10 phút.
- `POST /auth/login`: email/mật khẩu, kiểm tra cùng origin và bootstrap CSRF; tra email bằng HMAC keyed digest; kiểm tra Argon2id và lockout đã có; cấp session cookie 12 giờ và CSRF token theo session.
- `GET /auth/session`: xác thực cookie server-side và cấp lại CSRF token.
- `POST /auth/logout`: yêu cầu session + CSRF + same-origin, thu hồi session và xóa cookie.
- `app/parent_account_admin.py`: công cụ quản trị cục bộ để đặt lại mật khẩu và hỗ trợ lab; đăng ký phụ huynh cũng có trên web.

## Giới hạn và bảo vệ

- Mật khẩu chỉ được gửi qua HTTPS; HTTP bị từ chối với peer ngoài loopback. Cookie Secure được bật trên HTTPS; chỉ tắt cờ Secure trong HTTP loopback cục bộ để trình duyệt lab gửi cookie. Không dùng bind LAN HTTP để đăng nhập.
- Email được mã hóa AES-GCM; chỉ HMAC digest keyed được dùng để truy vấn. Giữ ổn định khóa `OPENGUARD_DATA_KEY_B64` và ID tương ứng; mất/thay khóa làm mất khả năng tra tài khoản hoặc giải mã dữ liệu đã lưu.
- Đăng ký web hiện bật cho môi trường lab; email chưa được xác minh và không có khôi phục mật khẩu qua email. Không triển khai đăng ký công khai lên Internet trước khi có xác minh email, khôi phục tài khoản và chính sách vận hành phù hợp.
- Đăng ký không tự đăng nhập. Phản hồi không tiết lộ email đã tồn tại hay chưa; tài khoản mới đăng nhập bình thường sau khi tạo.
- Dashboard phụ huynh thật có thao tác thêm hồ sơ trẻ; API yêu cầu session, CSRF, cùng origin, HTTPS hoặc loopback, mã hóa tên trẻ và ghi nhật ký thay đổi.
- Chưa chạy xác minh HTTP/browser sau thay đổi; cần chủ dự án thử đăng ký, đăng nhập, tạo hồ sơ và tải lại dashboard trên lab.
