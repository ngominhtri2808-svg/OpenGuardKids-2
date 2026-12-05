# TASK-033 — Đăng ký agent

- Ngày cập nhật: 2026-12-03
- Trạng thái: Hoàn thành phần đăng ký agent phía máy chủ và xác minh logic. Kiểm tra HTTP/TLS và luồng phụ huynh xuyên suốt sẽ thực hiện khi tích hợp.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, E02/trang 4; giao thức `decisions/TASK-006-protocol.md`; phụ thuộc TASK-032, TASK-031 và TASK-018.

## Thiết kế đã chốt

- `POST /enroll` nhận mã ghép đôi dùng một lần và dấu vân tay tối thiểu gồm `platform` và `agent_version`. Lược đồ dữ liệu từ chối trường ngoài danh sách cho phép, ví dụ số sê-ri hoặc mã định danh quảng cáo.
- Chỉ chấp nhận mã đúng định dạng, tồn tại, chưa hết hạn/chưa dùng và có bằng chứng đồng ý còn khớp với phụ huynh/trẻ. Mã được tiêu thụ trong cùng giao dịch tạo thiết bị và thông tin xác thực để tránh tạo thiết bị dở dang.
- Khi thành công, phản hồi trả `device_id`, `child_id`, bí mật thiết bị, access token và refresh token đúng một lần. Cơ sở dữ liệu chỉ giữ bản băm của bí mật thiết bị/refresh token; nhật ký không lưu thông tin xác thực. IP trong nhật ký được mã hóa bằng `DataCipher`.
- Mã sai định dạng trả 400, không tồn tại trả 404, hết hạn trả 410, đã dùng trả 409. Nếu thiếu khóa ký/mã hóa, endpoint trả lỗi 503 chung và không làm lộ cấu hình bí mật.
- Runtime API cần `OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64` (ít nhất 32 byte sau base64 decode), `OPENGUARD_DATA_KEY_B64` và `OPENGUARD_DATA_KEY_ID`. Không commit hoặc gửi các giá trị bí mật.

## Phạm vi và xác minh

`app/services/enrollment.py` và `scripts/verify_task033_enrollment.py` kiểm tra nghiệp vụ bằng cơ sở dữ liệu tạm và khóa giả lập trong bộ nhớ. Trình xác minh không gọi endpoint HTTP và không kiểm tra chứng chỉ TLS. Luồng phụ huynh xuyên suốt còn chờ chức năng đăng nhập/bảng điều khiển của TASK-032; phần đăng ký agent của TASK-033 được kiểm tra riêng bằng mã giả lập.

Ngày 2026-12-03, chủ dự án chạy trình xác minh và mọi phép kiểm tra đều PASS. Biên bản: `evidence/TASK-033-enrollment-verification.md`. TASK-033 được đánh dấu hoàn thành theo tiêu chí đăng ký agent trong checklist. Trước khi nghiệm thu tích hợp, cần kiểm tra HTTP/TLS trong môi trường cấu hình khóa an toàn; giao diện phụ huynh phụ thuộc vào chức năng đăng nhập/bảng điều khiển của TASK-032.
