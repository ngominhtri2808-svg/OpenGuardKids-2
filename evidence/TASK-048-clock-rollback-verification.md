# Biên bản xác minh TASK-048 — Chống lùi đồng hồ

- Trạng thái: Verifier mô phỏng PASS ngày 2026-12-05; phép thử lùi đồng hồ trên máy lab còn chờ.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell, virtualenv tại `G:\open`.
- Phạm vi: Mô phỏng lùi giờ ba tiếng, ngày quota không lùi/tăng lại, ghi nhận riêng và giữ mốc sau khi mở lại SQLite.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task048_clock_rollback.py
```

Chạy bằng PowerShell thường; không cần quyền Administrator. Verifier dùng SQLite tạm và không thay đổi giờ Windows.

## Kết quả mong đợi

- `Three-hour rollback detected; quota continues on the guarded day without a reset: PASS`
- `Persistent rollback episode does not duplicate its audit record: PASS`
- `Persisted clock high-water mark protects quota date after store reopen: PASS`
- `Clock rollback audit is stored separately from the TASK-009 seven-field event schema: PASS`
- `TASK-048 simulated verification: PASS`

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05 trong Windows PowerShell tại `G:\open`. Tất cả kiểm tra mô phỏng PASS:

```text
Three-hour rollback detected; quota continues on the guarded day without a reset: PASS
Persistent rollback episode does not duplicate its audit record: PASS
Persisted clock high-water mark protects quota date after store reopen: PASS
Clock rollback audit is stored separately from the TASK-009 seven-field event schema: PASS
TASK-048 simulated verification: PASS (temporary database removed; Windows clock unchanged)
```

## Phép thử máy lab còn chờ

Checklist yêu cầu chỉnh lùi đồng hồ Windows ba giờ, kiểm tra quota không tăng lại và có bản ghi. Chưa thực hiện phép thử này. Chỉ thực hiện trong máy lab được phép, ghi lại giờ/múi giờ và số quota trước/sau; không chạy trên máy đang dùng làm việc hoặc service có tác động thật. Đảm bảo khôi phục giờ chính xác sau thử. Không đánh dấu TASK-048 Done nếu chưa có bằng chứng phép thử theo checklist hoặc chủ dự án chưa duyệt cách nghiệm thu mô phỏng thay thế.

