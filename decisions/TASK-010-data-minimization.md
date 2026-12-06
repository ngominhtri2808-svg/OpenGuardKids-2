# TASK-010 — Rà soát giảm thiểu dữ liệu

- Ngày: 03/12/2026
- Trạng thái: Rà soát hiện hành gồm API/agent/buffer; verifier kiểm tra event allow-list, cột ciphertext, endpoint cấm và imports capture.
- Căn cứ: Checklist_OpenGuard_Kids.md, NT2, trang 2.

## Phạm vi đã rà

Rà mã trong `app/`, schema sự kiện, lớp persistence, model SQLite, API routes và các script thử. Bản hiện tại có auth, pairing, agent, event, policy, parent, report và deletion routes. Event ingestion dùng schema allow-list; không có URL đầy đủ, tiêu đề cửa sổ, phím gõ hay ảnh chụp trong event. Không có logger ứng dụng ghi event payload.

## Allow-list dữ liệu

| Khu vực | Trường được phép | Mục đích | Trạng thái |
| --- | --- | --- | --- |
| Health | `status`, `service`, `time_utc` | Kiểm tra dịch vụ | Đang chạy; không liên quan dữ liệu trẻ |
| Event wire payload | `ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id` | Siêu dữ liệu sử dụng tối thiểu | Schema/service đã tạo; chưa có HTTP upload route |
| Event `type` | 9 loại allow-list từ F3-01 | Phân loại thao tác | Được giới hạn trong schema/DB |
| Event `subject` | Tên ứng dụng hoặc miền đăng ký đã chuẩn hóa | Báo cáo sử dụng | Validate; mã hóa ở DB model |
| Device fingerprint | Metadata hệ điều hành/phiên bản agent tối thiểu | Ghép đôi và tương thích | Chỉ là cột schema; chưa có enrollment route |
| Parent/child identifiers | ID; email/tên dạng ciphertext, email lookup HMAC; password hash | Tài khoản và quyền sở hữu | Có model; chưa có dữ liệu thật |
| Audit | Actor, action, object, timestamp; IP và before/after mã hóa | Truy vết thay đổi theo yêu cầu | Có model; chưa có thao tác ghi thật |

Các thời hạn lưu trữ thuộc TASK-071/072. AES-GCM và quản lý khóa thuộc TASK-021. Trước khi các chức năng đó xong, chỉ dùng fixture giả; không đưa dữ liệu cá nhân vào DB prototype.

## Trường/hành vi cấm

- Không có URL đầy đủ, path, query string hoặc fragment trong event `subject`.
- Không có tiêu đề cửa sổ, phím gõ, ảnh chụp màn hình hoặc nội dung trang/tài liệu.
- Không có serial phần cứng hoặc advertising ID trong fingerprint.
- Không lưu event payload thô vào log. Khi cần debug, chỉ ghi request ID, mã lỗi và kết quả; không ghi `subject`, token, nội dung hoặc payload.

## Luồng hiện tại

1. API: `/health` và các endpoint ứng dụng đã triển khai; không có route biểu thị chụp màn hình, ghi phím hoặc thu thập clipboard.
2. Schema/persistence: event API validate đúng bảy field trước khi mã hóa và flush; payload thừa/sai bị từ chối trước khi có row.
3. Kho: subject là ciphertext; schema không có cột URL/title/key/screen. Script test dùng database giả tạm và tự xóa.
4. Buffer/agent: agent lab và outbox cục bộ đã có; kiểm kê schema và retention tương ứng tại TASK-073/071. Chỉ subject tối thiểu được lưu mã hóa.
5. Traffic: verifier gửi dữ liệu giả hoặc gọi route qua ASGI/local loopback; không gửi nội dung trang, bàn phím hoặc ảnh ra mạng.

## Kiểm chứng

Chạy `python .\scripts\verify_task010_minimization.py` trong virtualenv dự án. Script kiểm tra allow-list schema, từ chối các trường cấm, xác nhận cột DB không có trường cấm, từ chối route có tên thu thập nội dung và không import thư viện capture trong `app/`.

Rà lại kết hợp với phép kiểm tra tích hợp tại `scripts/verify_task009_event_schema.py`, bao gồm row count không đổi khi payload sai.

## Kết quả rà soát

Trong code hiện tại, các trường cấm không có trong event schema/database; event ingestion dùng bảy trường allow-list, subject mã hóa khi lưu, và `app/` không import API ghi phím/chụp ảnh. Khi thêm capture, local queue, access logging hoặc collector, cần rà lại storage, buffer, logs và traffic.

Kết quả script ngày 03/12/2026:

```text
Event allow-list: PASS (exactly seven fields)
Prohibited payload fields: PASS (URL/title/keystroke/screenshot rejected)
Event database columns: PASS (subject encrypted; no prohibited columns)
Network surface: PASS (registered application routes contain no prohibited capture endpoint)
Capture APIs: PASS (no keyboard/screenshot/window capture imports in app)
TASK-010 current-code minimization check: PASS
```
