# TASK-018 — Ghim certificate máy chủ

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-08, trang 7.
- Trạng thái: Kiểm chứng chain/hostname và certificate pin phía client hoàn thành cho bản lab.

## Quyết định

- Client dùng `create_pinned_client_context()` để xác minh certificate chain và hostname theo CA tin cậy, đồng thời yêu cầu TLS 1.2+.
- `connect_pinned()` mở kết nối TLS, lấy certificate DER của peer và so SHA-256 pin cấu hình bằng constant-time compare trước khi trả socket cho caller. Pin sai đóng kết nối và phát `SSLCertVerificationError`.
- Pin là SHA-256 hex lowercase của toàn certificate DER, không phải SPKI pin. Lệnh `scripts/certificate_pin.py <certificate.pem>` in giá trị cần cấu hình.
- Khi thay certificate, pin client phải được phân phối/cập nhật qua kênh quản trị đáng tin trước khi đổi server. Không tắt xác minh hostname/CA để “sửa” lỗi pin. Luồng pin kép/rotation chưa triển khai; chỉ dùng pin này cho lab hiện tại.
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
