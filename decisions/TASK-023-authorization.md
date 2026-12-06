# TASK-023 — Vai trò và ma trận quyền

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-13, trang 7; giao thức TASK-006.
- Trạng thái: Ma trận quyền tối thiểu và helper kiểm soát phía server hoàn thành cho bản lab.

## Ma trận quyền

| Thao tác | Parent | Child-view | Admin |
| --- | --- | --- | --- |
| Liệt kê hồ sơ trẻ | Có, chỉ qua query theo parent | Không | Không mặc định |
| Sửa policy | Có, chỉ trẻ thuộc parent | Không | Không mặc định |
| Quản lý thiết bị | Có, chỉ trẻ thuộc parent | Không | Không mặc định |
| Tạo mã ghép đôi | Có, kèm consent/CSRF và giới hạn ownership | Không | Không mặc định |
| Gửi lệnh | Có, chỉ thiết bị thuộc trẻ của parent | Không | Không mặc định |
| Xem báo cáo | Có, chỉ trẻ thuộc parent | Chỉ báo cáo child_id của chính mình | Không mặc định |
| Xem audit | Có, chỉ dữ liệu thuộc parent | Không | Chỉ khi có grant `audit:view:any` rõ ràng |
| Quản trị nền tảng | Không | Không | Có |

Admin không có quyền đọc dữ liệu gia đình theo mặc định; quyền audit là grant riêng. Không có quyền admin mặc định nào trao quyền sở hữu dữ liệu. Role/grant phải được tạo từ session hoặc cấu hình phía server, không tin role gửi từ client. Parent role permission vẫn bắt buộc query ownership scope (TASK-024).

## Triển khai

- `app/security/authorization.py`: enum Role/Action, immutable Principal, `is_allowed`, `authorize` và FastAPI dependency `require_action`.
- Tạo pairing code là thao tác phụ huynh được phép; route ghép đôi áp dụng action `PAIRING_CODE_CREATE`, còn consent và ownership được kiểm soát ở luồng tương ứng.
- Child-view cần `child_id` được xác thực gắn với identity; dependency report đọc `child_id` từ path param `child_id` và chỉ cho phép khớp chính mình.
- Bản hiện tại chưa có route đăng nhập, child-view identity hay admin provisioning; dependency `get_principal` sẽ nối với authentication khi API được dựng. Không truyền Principal từ request body/query.

## Kiểm chứng

Chạy `python .\scripts\verify_task023_authorization.py` trong virtualenv:

```text
Parent/child-view/admin role matrix: PASS
Child-view report scope: PASS (self only)
Admin least privilege/explicit audit grant: PASS
Forbidden action enforcement: PASS
TASK-023 authorization verification: PASS
```
