# TASK-020 — Thu hồi thiết bị

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-10, trang 7.
- Trạng thái: Thu hồi device và vô hiệu hóa token hoàn thành cho bản lab.

## Quyết định

- `revoke_device()` ghi `devices.revoked_at` và xóa `refresh_token_hash` trong cùng transaction của caller. Lặp lại thao tác thu hồi an toàn và trả `False` nếu thiết bị đã thu hồi/không tồn tại.
- Access token được xác minh chữ ký/hạn/device_id và tra trạng thái device ở DB trong mỗi lần validate. Thiết bị đã thu hồi bị từ chối ngay, không cần chờ access token 15 phút tự hết hạn.
- Refresh kiểm tra device chưa thu hồi và hash token hiện tại phải khớp. Vì vậy refresh token cũ và refresh token bị xóa đều bị từ chối.
- Bản ghi thiết bị đã thu hồi được giữ lại làm danh sách thu hồi; không xóa vật lý để tránh mất dấu trạng thái.
- Route quản trị gỡ thiết bị chưa được dựng; service logic đã sẵn sàng để route gọi trong transaction có kiểm tra quyền sở hữu (TASK quyền sở hữu/API liên quan).

## Kiểm chứng

Chạy `python .\scripts\verify_task020_device_revocation.py` trong virtualenv dự án:

```text
Existing access and refresh tokens after revoke: PASS (both rejected)
Revocation persistence/idempotency: PASS
Temporary database: removed automatically
TASK-020 device-revocation verification: PASS
```

Script tạo device/token tổng hợp trong SQLite tạm, thu hồi rồi thử dùng lại cả hai token; DB tự xóa.
