# Biên bản TASK-071 — Tự xóa sau 90 ngày

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex
- Trạng thái: Done — verifier hiện tại PASS ngày 2026-12-05, gồm cả receipt/tombstone TASK-072.

## Đã triển khai

- API chạy dọn history lúc khởi động và mỗi 24 giờ.
- Windows Service chạy dọn local event outbox/quota/clock rollback history/cache cũ lúc khởi động và định kỳ.
- Cập nhật TASK-080 bổ sung dọn `application_group_quota_state` theo mốc 90 ngày; verifier TASK-071 cần chạy lại để xác minh phần bổ sung.
- Event upload quá 90 ngày bị từ chối, ngăn client cũ khôi phục dữ liệu đã xóa.
- Giữ profile/account/device, policy mới nhất, policy còn được event mới tham chiếu và clock high-water mark.
- Dữ liệu kiểm chứng nằm trong thư mục tạm; script không mở database lab.

## Chạy xác minh

Trong PowerShell thường tại `G:\open`:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task071_retention.py
```

Kết quả mong đợi gồm PASS cho dữ liệu server trước/sau cutoff, thứ tự xóa quan hệ, dữ liệu cấu hình được giữ, local outbox/quota/cache và kết thúc `TASK-071 synthetic retention verification: PASS`.

## Kết quả

Chủ dự án chạy lệnh trên PowerShell tại `G:\open` và xác nhận:

```text
Server-side before/after 90-day cleanup, foreign-key ordering, and retained current data: PASS
Local outbox/quota/cache cleanup preserves recent rows and the clock high-water mark: PASS
TASK-071 synthetic retention verification: PASS (temporary databases removed)
```

Lần chạy này dùng verifier đã mở rộng: xóa receipt hoàn tất quá 90 ngày, giữ receipt còn hạn và không xóa tombstone còn thiết bị chờ ACK.

Verifier chỉ dùng database tạm và xác nhận đã xóa dữ liệu tạm sau khi chạy. Không chạy purge lên database lab thật trong bước xác minh này.
