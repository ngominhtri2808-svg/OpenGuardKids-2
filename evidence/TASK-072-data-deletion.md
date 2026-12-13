# Biên bản TASK-072 — Xóa dữ liệu theo yêu cầu

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex
- Trạng thái: Done — verifier synthetic PASS và chủ dự án xác nhận kiểm tra luồng lab đạt ngày 2026-12-05.

## Đầu ra

- Route phụ huynh xác thực/CSRF có xác nhận hai bước; xóa dữ liệu server của một child và thu hồi device.
- Tombstone offline giữ hash device ID cho tới khi agent xóa cache và ACK.
- Agent lab xóa outbox/cache policy/quota của đúng child; giữ clock high-water mark.
- TASK-080 mở rộng xóa local cache để bao gồm bộ đếm quota nhóm ứng dụng. Cần chạy lại verifier TASK-072 để xác minh thêm phần này.
- Tombstone đang chờ được giữ không thời hạn; receipt hoàn tất được dọn sau 90 ngày TASK-071.

## Chạy verifier synthetic

Trong PowerShell thường tại `G:\open`:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task072_child_data_deletion.py
```

Chủ dự án đã chạy verifier và xác nhận:

```text
Server erases one child's data immediately and blocks normal device access; other child remains: PASS
Agent cache erase is scoped to the target child and preserves another child's cache: PASS
Reconnect wipe acknowledgement finalizes deletion without restoring old events: PASS
TASK-072 synthetic verification: PASS (temporary databases removed)
```

TASK-071 verifier mở rộng đã chạy PASS ngày 2026-12-05 (temporary databases removed).

## Lab end-to-end

Chủ dự án dùng hồ sơ `TASK072-XOA-THU`, xác nhận thao tác xóa trên dashboard và nhập `XOA`. Agent báo đã xóa cache và ACK; dashboard không còn thiết bị chờ, hồ sơ thử đã biến mất và hồ sơ còn lại vẫn nguyên. Lab end-to-end PASS. Thao tác chỉ chạy trên hồ sơ thử.

## Hồi quy Agent tích hợp ngày 11/12/2026

TASK-072 chạy lại PASS. INT-06 qua HTTPS loopback cũng PASS sau khi gây lỗi SQLite ở lần xóa đầu, làm mất phản hồi ACK của lần xóa thành công và khởi động lại Agent. Máy chủ hoàn tất đúng hồ sơ thử. Agent xóa thông tin ghép đôi sau khi nhận ACK và không gửi lại outbox cũ.
