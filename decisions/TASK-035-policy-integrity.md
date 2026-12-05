# TASK-035 — Toàn vẹn policy

- Ngày cập nhật: 2026-12-04
- Trạng thái: Hoàn thành việc ký/xác minh Ed25519 và kiểm tra logic. Phân phối qua HTTP/TLS, xoay khóa và tích hợp agent thật là công việc ở giai đoạn tích hợp.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F4-03/trang 7; TASK-034 và TASK-033.

## Quyết định

- Chọn chữ ký số Ed25519 thay cho HMAC. Máy chủ giữ khóa riêng; agent chỉ nhận/ghim khóa công khai theo `key_id`. Máy agent không giữ khóa riêng nên không thể dùng nó để ký giả chính sách.
- Chữ ký bao phủ JSON chuẩn hóa, gồm thuật toán, mã khóa, mã chính sách, mã trẻ, phiên bản, thời điểm phát hành/hết hạn và toàn bộ nội dung policy. Nếu nội dung hoặc metadata đã ký bị đổi, xác minh sẽ thất bại.
- AES-GCM tiếp tục bảo vệ payload khi lưu trong cơ sở dữ liệu; chữ ký được xác minh trên payload sau khi giải mã/nhận. TLS và ghim chứng chỉ là lớp bảo vệ riêng theo TASK-018.
- `save_policy_version()` hiện bắt buộc `Ed25519PrivateKey` và mã khóa; dịch vụ ký bản chính sách trước khi ghi. Thiếu khóa ký thì không thể tạo policy. Bộ nạp cấu hình đọc `OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64` (base64 giải mã thành đúng 32 byte) và `OPENGUARD_POLICY_SIGNING_KEY_ID`; không lưu khóa riêng trong mã nguồn.
- `verify_policy()` yêu cầu thuật toán hợp lệ, mã khóa nằm trong danh sách khóa công khai agent tin cậy và chữ ký khớp. Bên gọi còn phải so sánh phiên bản hiện hành và kiểm tra thời hạn trước khi áp dụng; nhận/tải policy thuộc task tích hợp sau.
- Các hàng policy cũ được tạo khi TASK-034 còn dùng giá trị đánh dấu `pending-task035`; chúng không có chữ ký hợp lệ và cần tạo lại hoặc ký lại trước khi phân phối.

## Kiểm tra

Ngày 2026-12-04, chủ dự án chạy `scripts/verify_task035_policy_integrity.py`; policy nguyên vẹn được chấp nhận, còn nội dung, chữ ký, phiên bản bị sửa, khóa không tin cậy và thuật toán không hỗ trợ đều bị từ chối. Trình xác minh dùng cơ sở dữ liệu tạm và khóa riêng giả lập trong bộ nhớ, không dùng khóa thật. Biên bản: `evidence/TASK-035-policy-integrity-verification.md`. TASK-035 được đánh dấu hoàn thành theo tiêu chí ký/xác minh logic; kiểm tra HTTP/TLS và tích hợp agent thật thuộc các task tích hợp.
