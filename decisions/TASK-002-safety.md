# TASK-002 — Quy tắc sử dụng và thử nghiệm

- Ngày: 02/12/2026
- Trạng thái: Hoàn thành rà soát cho bản học cá nhân hiện tại; phải rà lại khi thêm chức năng giám sát/thực thi chính sách.
- Căn cứ: Checklist_OpenGuard_Kids.md, P02, trang 2.

## Quy tắc áp dụng

1. Không đọc tin nhắn, thư, tài liệu; không ghi phím, chụp màn hình hoặc lưu URL đầy đủ.
2. Không ẩn tiến trình/dịch vụ, không dùng rootkit, không chống gỡ theo kiểu mã độc.
3. Không gửi dữ liệu dự án cho bên thứ ba. Chỉ tải các gói phụ thuộc đã khai báo từ PyPI để cài môi trường phát triển.
4. Chỉ chạy thử trên máy Windows do người dùng kiểm soát; không thử trên trẻ thật hoặc máy người khác nếu chưa có cho phép.
5. Chỉ dùng dữ liệu giả lập và miền công khai an toàn/trung tính do người học quản lý; không gọi tổng đài thật.
6. Khi sau này có agent, phải hiển thị biểu tượng/trạng thái hoạt động và dừng nếu không thể hiển thị; không có chế độ ẩn.
7. Ghi log tối thiểu, không đưa bí mật hoặc dữ liệu cá nhân vào log/bằng chứng.

## Rà soát bản hiện tại

- Mã `app/main.py` chỉ khai báo API và `GET /health`; không truy cập tiến trình, trình duyệt, tệp cá nhân, phím gõ, màn hình hay dữ liệu trẻ.
- Máy chủ được chạy trên `127.0.0.1`, không mở ra mạng LAN.
- Phép kiểm tra đã thực hiện: khởi động API trên máy Windows hiện tại, gọi `/health`, nhận HTTP 200; bằng chứng tại `evidence/step-01-api-health.md`.
- Không có thử nghiệm trên trẻ hoặc thiết bị khác.

## Kết luận và điều kiện mở lại

Rà soát thiết kế và kịch bản thử của bản học hiện tại đạt theo các giới hạn trên. Mọi thay đổi thêm khả năng đọc dữ liệu, cưỡng chế luật hoặc chạy dịch vụ nền phải được rà soát lại trước khi triển khai và thử nghiệm, theo đúng P02/NT1/NT2/NT4.
