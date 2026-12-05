# TASK-021 — Mã hóa dữ liệu nhạy cảm

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-11, trang 7.
- Trạng thái: AES-256-GCM field encryption hoàn thành cho schema và luồng ingestion đang có.

## Trường được mã hóa và lý do

| Trường | Lý do |
| --- | --- |
| `parents.email_ciphertext` | Email là thông tin liên hệ/tài khoản có thể nhận diện phụ huynh. |
| `children.display_name_ciphertext` | Tên hiển thị nhận diện trẻ. |
| `policies.payload_ciphertext` | Nội dung chính sách gia đình và cấu hình thời gian. |
| `usage_events.subject_ciphertext` | Tên ứng dụng/miền sử dụng có thể tiết lộ thói quen. |
| `audit_records.ip_ciphertext` | IP có thể nhận diện mạng/vị trí gần đúng. |
| `audit_records.before_ciphertext`, `after_ciphertext` | Giá trị trước/sau có thể chứa dữ liệu cấu hình nhạy cảm. |

Password, device secret, refresh/session/CSRF token và pairing code dùng hash; không mã hóa thay cho hash. ID, timestamp, loại sự kiện/trạng thái cần truy vấn vẫn rõ. `fingerprint_minimal` chỉ chứa metadata phần mềm tối thiểu. Command payload chưa có API/service ghi; chỉ được mở rộng theo allow-list và không đưa bí mật/token vào JSON đó.

## Cơ chế và khóa

- `app/security/data_cipher.py` dùng AES-256-GCM trong package `cryptography`; nonce ngẫu nhiên 12 byte, tag xác thực đi kèm ciphertext.
- AAD ràng buộc bản mã theo mục đích trường (`openguard:v1:<purpose>`) để không thể tráo ciphertext giữa các loại field mà vẫn giải mã được.
- Khóa 32 byte Base64 lấy từ `OPENGUARD_DATA_KEY_B64`; nhãn không bí mật nằm ở `OPENGUARD_DATA_KEY_ID`. Cả hai phải đến từ cấu hình môi trường/secret store, không từ source, DB hay log. Không có khóa mặc định.
- `key_id` được lưu cạnh ciphertext. Bản helper hiện nạp một khóa đang hoạt động; đọc khóa cũ/rotation nhiều khóa cần triển khai trước khi xoay key dữ liệu.
- Thêm ba nonce cột audit riêng `ip_nonce`, `before_nonce`, `after_nonce`. `create_all()` không sửa DB đã có; nếu database có giá trị audit cần giữ, phải migration có backup trước khi triển khai schema này.
- Subject ingestion dùng `DataCipher.encode_usage_subject` trực tiếp làm encoder.

## Kiểm chứng

Chạy `python .\scripts\verify_task021_encryption.py` trong virtualenv:

```text
Sensitive fields stored without plaintext: PASS
AES-GCM round-trip for all selected sensitive fields: PASS
Tamper and purpose/AAD substitution detection: PASS
Temporary database: removed automatically
TASK-021 encryption verification: PASS
```

Script kiểm tra raw SQLite, giải mã các field đã chọn, sửa ciphertext để xác minh tag thất bại và thử sai AAD. Key thử được dựng trong memory, DB tạm tự xóa.
