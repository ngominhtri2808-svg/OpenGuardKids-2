# TASK-016 — Chống CSRF

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-06, trang 7.
- Trạng thái: Cơ chế token theo phiên và dependency cho route ghi hoàn thành cho bản lab.

## Quyết định

- Mỗi phiên có token CSRF ngẫu nhiên riêng; chỉ SHA-256 của token được lưu trong `auth_sessions.csrf_token_hash`.
- Route ghi dùng `Depends(require_csrf(get_db))` từ `app/security/csrf.py`. Dependency yêu cầu cookie phiên hợp lệ và header `X-CSRF-Token` khớp với phiên đó.
- So sánh hash dùng constant-time compare. Thiếu/sai token trả HTTP 403; thiếu/không hợp lệ/đã hết hạn phiên trả HTTP 401.
- Các route nghiệp vụ ghi chưa được xây dựng. Khi thêm route ghi mới, phải gắn dependency này; route đăng nhập là ngoại lệ vì chưa có phiên trước xác thực. Endpoint đăng nhập cần chính sách riêng chống CSRF/bootstrap token khi được triển khai.

## Kiểm chứng

Chạy `python .\scripts\verify_task016_csrf.py` trong virtualenv dự án:

```text
Missing/invalid CSRF token: PASS (both rejected with 403)
Valid session-bound CSRF token: PASS
Missing/invalid session: PASS (rejected with 401)
Temporary database: removed automatically
TASK-016 CSRF verification: PASS
```

Script gọi route ghi giả trong FastAPI qua ASGI, dùng DB SQLite và phiên tổng hợp ở thư mục tạm; dữ liệu tự xóa.
