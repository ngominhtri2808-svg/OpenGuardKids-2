# TASK-017 — Kênh truyền TLS

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-07, trang 7.
- Trạng thái: HTTPS lab với TLS 1.2 trở lên hoàn thành.

## Quyết định

- `app/security/tls.py` tạo `SSLContext` server với `minimum_version=TLSv1_2` và nạp certificate/private key PEM.
- `scripts/run_https.py` chạy FastAPI/Uvicorn bằng context này. Mặc định chỉ bind `127.0.0.1:8443`; chỉ thay host khi TLS, xác thực, firewall và các kiểm soát cần thiết đã sẵn sàng.
- Bản lab có thể dùng certificate tự ký. Trình duyệt sẽ cảnh báo certificate không được CA công khai tin cậy; đây không phải lỗi phiên bản TLS. Không commit private key vào repository.
- Certificate phải dành cho hostname/IP mà client sử dụng. Agent production phải xác minh chuỗi chứng chỉ và pin theo TASK-018.

## Kiểm chứng

Chạy `python .\scripts\verify_task017_tls.py` trong virtualenv dự án:

```text
TLS 1.2 handshake: PASS
TLS 1.3 handshake: PASS
TLS 1.1 rejection: PASS
Temporary self-signed certificate: removed automatically
TASK-017 TLS verification: PASS
```

Script tạo certificate RSA thử trong thư mục tạm, bắt kết nối trên loopback và xóa certificate/key sau khi hoàn tất.
