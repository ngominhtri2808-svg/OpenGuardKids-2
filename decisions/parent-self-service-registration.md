# Đăng ký phụ huynh và tạo hồ sơ trẻ trên dashboard

## Quyết định

Cho phép tạo tài khoản phụ huynh bằng `/auth/register` trong bản lab và tạo hồ sơ trẻ bằng nút **Thêm hồ sơ trẻ** trên dashboard đã đăng nhập.

## Bảo vệ dữ liệu

- Đăng ký yêu cầu CSRF và cùng origin; HTTPS bắt buộc ngoài loopback. Route đăng ký có giới hạn riêng 5 request mỗi phút theo IP trực tiếp.
- Email được canonical hóa, lưu dạng ciphertext AES-GCM và dùng HMAC digest để tra cứu. Mật khẩu lưu bằng Argon2id; đăng ký không tự cấp session.
- Phản hồi đăng ký giống nhau khi email đã tồn tại để tránh dò tài khoản.
- Hồ sơ trẻ yêu cầu parent session, CSRF, cùng origin và HTTPS/loopback. Tên hiển thị giới hạn 1–80 ký tự, được mã hóa và ghi audit; `parent_id` lấy từ session, không nhận từ browser.
- Không xác minh email, không khôi phục mật khẩu qua email và không có quy trình chống đăng ký mạo danh. Phạm vi này chỉ dùng cho lab; trước khi mở Internet cần thiết kế các luồng đó.

## Hướng dẫn lab

1. Nạp khóa dữ liệu bằng `scripts/initialize_parent_lab_secret.ps1`.
2. Mở `/auth/register` trên máy chạy API, tạo tài khoản, rồi đăng nhập.
3. Mở `/parent/dashboard`, chọn **Thêm hồ sơ trẻ**, nhập tên và tạo.
4. Tải lại dashboard để kiểm tra hồ sơ còn hiển thị. Sau đó mới ghép thiết bị.

## Tình trạng xác minh

Mã giao diện và route đã được triển khai. Chưa chạy kiểm tra tự động hay nghiệm thu browser/lab; cần chủ dự án xác minh đăng ký, đăng nhập, tạo hồ sơ và tải lại dashboard.
