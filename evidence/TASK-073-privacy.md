# Biên bản TASK-073 — Tài liệu quyền riêng tư

- Ngày rà soát: 2026-12-05
- Người rà soát mã và lập tài liệu: Codex
- Trạng thái: Done — server, ProgramData và lab-agent DB đã đối chiếu trực tiếp read-only ngày 2026-12-05.

## Phạm vi đối chiếu

- Tất cả SQLAlchemy server models trong `app/models.py`.
- Các bảng SQLite được tạo trong `app/local_store.py` và local event/agent flow.
- Cookie/session, token, audit, retention và deletion logic.
- Trường demo trong browser localStorage, access/service log và DNS debug output.

## Kết quả

`PRIVACY.md` ghi bảng trường, mục đích, nơi lưu/bảo vệ, thời hạn lưu và người có thể xem. Đã mô tả các trường nhạy cảm, các trường lưu hash/ciphertext, event allow-list, local cache, browser storage, logs, tombstone xóa offline và các mục chưa có thời hạn tự dọn. Không phát hiện cột/model trong source inventory chưa có mục đích được giải thích.

Giới hạn: đây là kiểm kê theo schema/code đang có, không kết nối/đọc dữ liệu cá nhân từ database lab. TASK-073 cần chủ dự án rà lại bảng với database thực tế và quyền ACL trên máy lab; không đưa email, token, tên trẻ hoặc nội dung database vào bằng chứng.

## Kết quả đối chiếu schema hiện tại

- Server DB `data\openguard.sqlite3`: chỉ đọc `sqlite_master`/`PRAGMA table_info`; các bảng và cột khớp các model server trong `app/models.py` và các mục PRIVACY.md.
- `%ProgramData%\OpenGuardKids\agent-state.sqlite3`: có `latest_policy(singleton, revision, payload_json, updated_at)` và `pending_events(event_id, payload_json, queued_at)`. Các trường khớp định nghĩa LocalStateStore; hai bảng này hiện có mặt trong store machine-wide.
- `%LOCALAPPDATA%\OpenGuardKids\lab-agent-state.sqlite3`: có đủ bảy bảng local (`clock_guard_state`, `clock_rollback_events`, `daily_quota_state`, `latest_policy`, `pending_events`, `remote_policy`, `server_sync_state`); cột khớp `app/local_store.py` và PRIVACY.md.
- Không có hàng dữ liệu nào được truy vấn ở bất kỳ DB nào.

## Cập nhật sau TASK-080

Ngày 2026-12-06, mã LocalStateStore được bổ sung bảng `application_group_quota_state` với trường `local_day`, `group_id`, `used_seconds`, `updated_at`; `group_id` chỉ nhận `study`/`games`. Bảng được tạo tự động khi store khởi tạo, dọn sau 90 ngày và xóa cùng quota khi xử lý ticket xóa child. `PRIVACY.md` đã cập nhật. Đây là rà mã/schema khai báo; chưa chạy lại `inspect_task073_schema.py` trên các file DB lab sau thay đổi.

## Đối chiếu thủ công an toàn

PowerShell thường tại `G:\open`:

```powershell
Get-Content .\PRIVACY.md
Get-Content .\app\models.py
Get-Content .\app\local_store.py
```

Lệnh an toàn chỉ in bảng/cột, không đọc hàng dữ liệu:

```powershell
.\.venv\Scripts\python.exe .\scripts\inspect_task073_schema.py
```

Chủ dự án chạy lệnh trong PowerShell **Run as Administrator** ngày 2026-12-05 và xác nhận kết thúc `Schema-only inspection complete; no row data was queried.` Không cần chia sẻ dữ liệu hàng, email, token hay tên trẻ.
