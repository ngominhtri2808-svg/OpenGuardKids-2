# TASK-018 — Ghim certificate máy chủ

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-08, trang 7.
- Trạng thái: Kiểm chứng chain/hostname và certificate pin phía client hoàn thành cho bản lab.

## Quyết định

- Client dùng `create_pinned_client_context()` để xác minh certificate chain và hostname theo CA tin cậy, đồng thời yêu cầu TLS 1.2+.
- `connect_pinned()` mở kết nối TLS, lấy certificate DER của peer và so SHA-256 pin cấu hình bằng constant-time compare trước khi trả socket cho caller. Pin sai đóng kết nối và phát `SSLCertVerificationError`.
- Pin là SHA-256 hex lowercase của toàn certificate DER, không phải SPKI pin. Lệnh `scripts/certificate_pin.py <certificate.pem>` in giá trị cần cấu hình.
- Khi thay certificate, pin client phải được phân phối/cập nhật qua kênh quản trị đáng tin trước khi đổi server. Không tắt xác minh hostname/CA để “sửa” lỗi pin. Từ 15/12/2026, gia hạn cùng khóa không cần bước này; xem mục cuối.
- Mọi certificate/private key test nằm ở thư mục tạm. Private key triển khai không được commit vào repository.

## Kiểm chứng

Chạy `python .\scripts\verify_task018_certificate_pin.py` trong virtualenv dự án:

```text
Trusted server with matching pin: PASS
Correct certificate with wrong configured pin: PASS (rejected)
Replacement certificate with old pin: PASS (rejected)
Temporary certificates and trust bundle: removed automatically
TASK-018 certificate-pin verification: PASS
```

Script dựng hai certificate tự ký cùng hostname, tin cậy cả hai trong CA test store để cô lập kiểm tra pin, rồi thử certificate đúng, pin sai và certificate thay thế trên loopback.

## Bổ sung 15/12/2026 — Gia hạn chứng chỉ

- Lúc ghép đôi, agent vẫn đòi đúng chứng chỉ mà người cài đã đối chiếu. Ghép xong, agent lưu SHA-256 của khóa công khai (SPKI) thay cho SHA-256 của cả chứng chỉ. Máy chủ gia hạn bằng **cùng khóa riêng** thì agent vẫn kết nối.
- CA, tên máy chủ và hạn chứng chỉ vẫn được kiểm như trước. Khóa khác bị từ chối, kể cả khi cùng CA cấp.
- Pin dạng cũ vẫn dùng được. Máy đã ghép trước thay đổi này giữ pin theo đúng chứng chỉ cũ và cần ghép lại để có khả năng gia hạn.
- Không cần đổi bộ câu hỏi cài đặt hay mã hiển thị trên dashboard.

Điều kiện khi triển khai:

- Công cụ gia hạn phải giữ nguyên khóa riêng (với certbot là `--reuse-key`).
- Phải sao lưu khóa riêng của máy chủ ở nơi an toàn. Mất hoặc lộ khóa thì mọi máy phải ghép lại; chưa có cơ chế đổi khóa từ xa.
- Chứng chỉ tự ký của lab không được lợi từ thay đổi này vì bản thân nó là gốc tin cậy. Cần chứng chỉ do CA cấp, công khai hoặc riêng.
- Agent dùng kho CA của Windows cộng với các chứng chỉ trong `server-ca.pem`. Với CA công khai, cần thử trên Windows mới cài để chắc rằng CA gốc có sẵn.

Kiểm chứng: `python scripts/verify_certificate_renewal.py`.
