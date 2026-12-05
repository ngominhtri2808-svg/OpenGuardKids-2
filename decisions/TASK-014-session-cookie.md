# TASK-014 — Cookie phiên

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-04, trang 7.
- Trạng thái: Cookie và kiểm tra hết hạn phía server hoàn thành cho bản lab.

## Quyết định

- Cookie tên `openguard_session`, đặt `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`, không đặt `Domain` (host-only).
- Tuổi cookie cố định 12 giờ (`Max-Age=43200`); thời gian phiên phía máy chủ cũng là 12 giờ.
- Token phiên được sinh ngẫu nhiên; DB chỉ lưu SHA-256 của token trong `auth_sessions`. Việc tra phiên từ chối token không tồn tại, đã thu hồi hoặc hết hạn.
- `Secure` bật mặc định. Chỉ môi trường kiểm chứng HTTP cục bộ mới được gọi helper với `secure=False`; triển khai thật phải dùng HTTPS.
- Đăng nhập/đăng xuất route và thu hồi phiên qua endpoint thuộc task sau; helper hiện đã hỗ trợ đặt/xóa cookie.

## Kiểm chứng

Chạy `python .\scripts\verify_task014_session_cookie.py` trong virtualenv dự án:

```text
Cookie attributes: PASS (HttpOnly, Secure, SameSite=Lax, Max-Age=43200)
Server session expiry: PASS (active before 12h; expired at 12h)
Token storage: PASS (only SHA-256 hash persisted)
Temporary database: removed automatically
TASK-014 session-cookie verification: PASS
```

Kiểm chứng dùng SQLite và tài khoản tổng hợp trong thư mục tạm; thời gian được cố định để xác nhận chính xác mốc hết hạn, sau đó dữ liệu tạm tự xóa.
