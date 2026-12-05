# TASK-008 — Quan hệ phụ huynh, trẻ và thiết bị

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F4-01, trang 6.
- Trạng thái: Hoàn thành.

## Mô hình

```mermaid
erDiagram
    PARENT ||--o{ CHILD : manages
    CHILD ||--o{ DEVICE : uses
    PARENT {
        string id PK
        bytes email_lookup_hash UK
        bytes email_ciphertext
        string password_hash
    }
    CHILD {
        string id PK
        string parent_id FK
        bytes display_name_ciphertext
    }
    DEVICE {
        string id PK
        string child_id FK
        json fingerprint_minimal
        bytes device_secret_hash
        bytes refresh_token_hash
        datetime revoked_at
    }
```

Trong code, quan hệ SQLAlchemy nằm ở `app/models.py`: một `Parent.children`, mỗi `Child.devices`. Truy vấn của phụ huynh phải đi qua `Child.parent_id`; không lấy quyền chỉ từ `child_id` hoặc `device_id` phía client.

## Truy vấn có kiểm tra sở hữu

`app/repositories.py` có ba hàm:

- `list_children_for_parent`: chỉ lấy trẻ thuộc parent đã xác thực.
- `get_child_for_parent`: trả `None` nếu child không tồn tại hoặc thuộc parent khác, tránh tiết lộ child ID hợp lệ.
- `list_devices_for_parent`: JOIN qua child và lọc `Child.parent_id` trước khi trả thiết bị.

## Phép kiểm tra dữ liệu giả

Lệnh: `python .\scripts\verify_task008_ownership.py` trong virtualenv dự án. Script dùng database tạm và xóa tự động.

```text
Parent/child relation: PASS (2 parents; A has 2 children, B has 1)
Parent/device ownership: PASS (A sees 3 devices; B sees 2)
Cross-parent lookup: PASS (foreign child ID returned no result)
Foreign-key integrity: PASS (orphan child rejected)
Fixture isolation: PASS (2 parents, 3 children, 5 devices; synthetic only)
Database: temporary synthetic file; removed automatically
TASK-008 ownership verification: PASS
```

Không dùng thông tin cá nhân. Các trường ciphertext trong fixture là byte giả chỉ để thỏa schema; encryption thật thuộc TASK-021.
