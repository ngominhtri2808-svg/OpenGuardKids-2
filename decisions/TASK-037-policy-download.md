# TASK-037 — Tải policy mới

- Ngày cập nhật: 2026-12-04
- Trạng thái: Hoàn thành endpoint tải, xác minh/lưu cục bộ và verifier logic. Kiểm tra HTTP/TLS qua mạng thật và nối agent Windows là việc tích hợp sau.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, E04/trang 4,7; phụ thuộc TASK-036 heartbeat và TASK-035 Ed25519.

## Thiết kế

- Agent gọi `GET /policy` bằng bearer access token; `device_id` lấy từ token. Query `known_version` cho phép server trả `304` nếu policy không đổi. Nếu client khai version cao hơn server, trả `409`; chưa có policy hợp lệ trả `404`.
- Server tìm version policy mới nhất theo child đã gắn với device, giải mã payload, kiểm tra chữ ký Ed25519 bằng public key tương ứng private key cấu hình, rồi trả payload cùng policy ID, child/device ID, version, timestamps và chữ ký base64. Chữ ký sai, key ID cũ/không tin cậy, payload không giải mã được hoặc thiếu khóa thì server fail closed, không trả policy.
- `apply_downloaded_policy()` phía agent kiểm tra device/child đúng với enrollment, thời gian phát hành/hết hạn, key ID tin cậy, chữ ký và version phải mới hơn trước khi ghi vào cache.
- `LocalStateStore` có bảng `remote_policy` riêng. Bản remote đã xác minh được ưu tiên khi đọc policy; demo cache cũ vẫn được giữ riêng và không ngăn server version 1 thay thế demo revision 1. Ghi remote là một transaction; lỗi mạng hoặc chữ ký không làm đổi cache.
- `synchronize_policy_once()` gửi version remote đang có cho callback fetch; response 304 giữ nguyên cache, policy mới chỉ được lưu sau xác minh. Hệ thống heartbeat có chu kỳ 60 giây, nhưng hàm đồng bộ chưa được nối vào tray/Windows Service.

## Giới hạn xác minh

Ngày 2026-12-04, chủ dự án chạy `scripts/verify_task037_policy_download.py`; mọi phép kiểm tra đều PASS. Biên bản: `evidence/TASK-037-policy-download-verification.md`. Trình xác minh gọi hàm route trực tiếp trong tiến trình, không mở HTTP socket/TLS. Nó mô phỏng sửa policy từ server và đo thời gian xử lý đồng bộ trong cùng tiến trình dưới 60 giây; chưa chứng minh độ trễ trong mạng thật. TASK-037 được đánh dấu hoàn thành theo tiêu chí logic; fetch qua HTTP/TLS và tích hợp vào agent Windows vẫn cần kiểm tra ở bước tích hợp.

Verifier chưa được chủ dự án chạy. Sau khi nhận kết quả PASS, ghi biên bản tại `evidence/TASK-037-policy-download-verification.md` và cập nhật trạng thái checklist.
