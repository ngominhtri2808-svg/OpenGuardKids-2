# TASK-015 — Đăng xuất và thu hồi phiên

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-05, trang 7.
- Trạng thái: Thu hồi server-side và xóa cookie hoàn thành cho bản lab.

## Quyết định

- Đăng xuất tìm phiên bằng SHA-256 của token cookie rồi ghi `revoked_at` trong `auth_sessions`; token thô không lưu.
- `get_active_session` từ chối ngay phiên đã thu hồi, kể cả khi cookie cũ còn ở client.
- Cookie `openguard_session` bị xóa với `Max-Age=0` và cùng `Path=/`, `HttpOnly`, `Secure`, `SameSite=Lax` như lúc tạo.
- Thu hồi lặp lại là thao tác idempotent: không đổi dữ liệu và trả về không có phiên mới để thu hồi.
- Chưa có HTTP route login/logout; TASK-015 cung cấp nghiệp vụ và helper để route được nối ở task API/auth phù hợp.

## Kiểm chứng

Chạy `python .\scripts\verify_task015_logout.py` trong virtualenv dự án:

```text
Browser cookie clearing: PASS (expired with matching security/path attributes)
Server-side logout: PASS (old token rejected; revocation persisted)
Repeated logout: PASS (idempotent)
Temporary database: removed automatically
TASK-015 logout verification: PASS
```

Kiểm chứng dùng phiên tổng hợp trong SQLite ở thư mục tạm và tự xóa dữ liệu sau khi chạy.
