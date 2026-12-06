# Quyết định TASK-082 — Xác thực hai yếu tố TOTP

- Trạng thái: Đã triển khai và xác minh bằng tài khoản/database lab giả ngày 2026-12-06.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F5-17; phụ thuộc TASK-011 và TASK-014.
- Người quyết định cuối cùng: Chủ dự án.

## Quy tắc

- TOTP là tùy chọn cho từng phụ huynh. Tài khoản hiện có tiếp tục đăng nhập bằng mật khẩu cho tới khi chủ tài khoản tự bật TOTP.
- Mã có 6 chữ số, bước 30 giây, theo RFC 6238/HMAC-SHA1. Chấp nhận bước hiện tại và lệch tối đa một bước để chịu sai lệch đồng hồ; mã nằm ngoài cửa sổ bị từ chối. Mỗi bước chỉ dùng một lần cho tài khoản.
- Thiết lập yêu cầu phiên phụ huynh, CSRF, cùng mật khẩu đúng. Server tạo bí mật 160 bit, lưu mã hóa AES-GCM; chỉ gửi bí mật một lần cho trang thiết lập, hết hạn xác nhận sau 10 phút. Chỉ khi nhập đúng mã từ ứng dụng xác thực mới bật TOTP.
- Khi bật, đăng nhập phải có mật khẩu và mã hợp lệ. Năm mã sai liên tiếp khóa TOTP 15 phút. Bật hoặc tắt TOTP thu hồi các phiên phụ huynh hiện có. Tắt yêu cầu phiên, CSRF, mật khẩu và mã TOTP mới.
- Trang thiết lập không tạo QR, chỉ hiển thị khóa Base32 để nhập thủ công vào ứng dụng xác thực. Không ghi khóa hoặc mã vào log/evidence. Chưa có mã khôi phục; người dùng cần giữ bản sao cấu hình authenticator trước khi bật trên tài khoản quan trọng.
- Chỉ cho gửi thông tin xác thực qua HTTPS, ngoại trừ HTTP loopback trên chính máy lab. Bí mật TOTP không xuất hiện trong URL.

## Phạm vi xác minh

Verifier thử đúng/sai/hết hạn/dùng lại, xác nhận bật, thu hồi session, đăng nhập với TOTP, tắt TOTP và khóa sau năm lần sai. Không tự bật TOTP trên tài khoản lab thật của chủ dự án.
