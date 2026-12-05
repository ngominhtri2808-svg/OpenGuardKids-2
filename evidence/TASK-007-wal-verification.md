# TASK-007 — Kết quả xác minh SQLite/WAL

- Ngày: 03/12/2026
- Môi trường: Windows 11 Pro 10.0.26200; CPython 3.14.10 x64; virtualenv `.venv`.
- Lệnh: chạy `scripts/verify_task007_wal.py` bằng Python trong virtualenv của dự án.
- Phạm vi: database SQLite giả lập trong thư mục tạm; không dùng database ứng dụng; tự xóa sau khi chạy.

## Kết quả

```text
WAL mode: PASS (journal_mode=wal)
Foreign keys: PASS (PRAGMA foreign_keys=1)
Foreign-key enforcement: PASS (orphan row rejected)
Concurrent reader/writer: PASS (reader snapshot stayed at 0; writer committed 30 rows before reader closed)
Database: temporary synthetic file; removed automatically
TASK-007 WAL verification: PASS
```

Kết luận: WAL hoạt động; ràng buộc khóa ngoại được bật và cưỡng chế; writer commit được 30 giao dịch trong khi reader giữ snapshot nhất quán. Kết quả chỉ chứng minh trên máy Windows 11 hiện tại.
