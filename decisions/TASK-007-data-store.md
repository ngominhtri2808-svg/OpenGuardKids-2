# TASK-007 — Mô hình kho dữ liệu máy chủ

- Ngày: 03/12/2026
- Trạng thái: Hoàn thành ngày 03/12/2026; schema/WAL và phép kiểm tra ghi/đọc đồng thời đạt.
- Căn cứ: Checklist_OpenGuard_Kids.md, A04, trang 3 và 7.

## Thành phần đã tạo

- `app/models.py`: schema SQLAlchemy.
- `app/database.py`: factory SQLite, bật WAL, foreign keys, busy timeout và synchronous NORMAL; tạo schema ban đầu.
- Database server mặc định sẽ được đặt trong `data/` khi ứng dụng khởi tạo store. `data/` đã bị loại khỏi Git qua `.gitignore`.
- Local cache của Windows agent là store khác, thuộc TASK-031; không dùng chung file database qua mạng.

## Bảng

| Bảng | Mục đích | Quan hệ/điểm bảo vệ |
| --- | --- | --- |
| `parents` | Tài khoản phụ huynh | Email mã hóa + HMAC lookup hash; password chỉ lưu hash |
| `children` | Hồ sơ trẻ | FK tới parent; tên hiển thị lưu ciphertext |
| `devices` | Thiết bị đã ghép đôi | FK tới child; fingerprint chỉ metadata phần mềm; secret/refresh token lưu hash; có trạng thái thu hồi |
| `policies` | Phiên bản policy | FK tới child; version tăng; payload mã hóa, chữ ký và key id |
| `usage_events` | Sự kiện sử dụng tối thiểu | Đúng bảy field nghiệp vụ; subject mã hóa tại rest; index theo child/device và thời gian |
| `event_batch_keys` | Chống xử lý lô trùng | Idempotency hash và digest nằm ngoài bản ghi event |
| `audit_records` | Lịch sử thay đổi | Actor, action, object, `parent_id` scope, thời điểm; IP và before/after mã hóa |
| `commands` | Lệnh chờ/ack | Loại lệnh allow-list, trạng thái có ràng buộc, gắn child/device |
| `pairing_codes` | Mã enrollment | Chỉ hash, một lần dùng, hạn 10 phút |
| `auth_sessions` | Phiên phụ huynh | Chỉ hash token/CSRF, hết hạn/thu hồi phía server |

## Lược đồ sự kiện

Payload khi nhận vẫn chỉ có `ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`. Cột `usage_events.id` là khóa surrogate nội bộ của DB, không xuất hiện trong schema event/API. `subject` được mã hóa khi lưu; service/repository giải mã sau này để tạo báo cáo. `type` được ràng buộc ở DB với allow-list F3-01; duration không âm.

## Bảo vệ quyền sở hữu

- Mọi bảng có quan hệ dữ liệu người dùng mang FK rõ ràng.
- Các truy vấn route phải lọc `parent_id`/`child_id` theo session đã xác thực; không lấy quyền từ ID client gửi lên.
- Không bật cascade delete mù. Quy trình xóa theo TASK-072 phải xóa/thu hồi có chủ đích để xử lý audit và dữ liệu offline đúng quyết định.
- Dùng UTC cho mọi thời điểm. SQLite có thể trả datetime naive; lớp repository phải chuẩn hóa UTC.

## WAL và giao dịch

`create_store(path)` bật `journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=5000` và `synchronous=NORMAL`. WAL giúp reader không chặn writer thường xuyên; vẫn chỉ có một writer tại một thời điểm, nên batch insert ngắn, transaction rõ ràng và backoff khi `SQLITE_BUSY`.

`Base.metadata.create_all()` chỉ dùng tạo schema ban đầu. Không dùng nó làm migration cho database đã phát hành; trước khi lưu dữ liệu ổn định cần chọn Alembic hoặc quy trình migration có version.

## Mã hóa at-rest

Schema dành cột ciphertext/nonce/key id cho email, tên trẻ, policy, event subject và dữ liệu audit/IP. Plaintext không được ghi vào các cột này. Mã hóa AES-GCM và nạp khóa từ biến môi trường được triển khai tại TASK-021; trường tra cứu email dùng digest thay vì lưu email thường. Không lưu khóa trong database. `audit_records` có nonce riêng cho IP, before, after.

## Kiểm tra có thể chạy lại

Từ thư mục gốc, chạy `.\\.venv\\Scripts\\python.exe .\\scripts\\verify_task007_wal.py`. Script tự tạo DB giả trong thư mục tạm, kiểm tra reader snapshot song song với writer commit và tự xóa file. Không chạy script này trên dữ liệu thật.

## Kết quả nghiệm thu

WAL, foreign keys và concurrent reader/writer đã đạt trên Windows 11; chi tiết tại `evidence/TASK-007-wal-verification.md`. Phép kiểm tra dùng database giả trong thư mục tạm. Mô hình quan hệ và dữ liệu giả lập nhiều parent/child/device tiếp tục được kiểm tra riêng tại TASK-008.



