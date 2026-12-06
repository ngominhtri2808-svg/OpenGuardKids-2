# Biên bản TASK-065 — Xếp hạng ứng dụng

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex
- Trạng thái: Done — verifier với dữ liệu tổng hợp PASS.

## Đã triển khai

- Thêm bảng xếp hạng 10 ứng dụng dùng nhiều nhất theo tổng duration lớn hơn 0 của phiên hoàn tất trong tám tuần.
- Gộp các phiên của cùng ứng dụng, sắp giảm dần theo thời lượng; tên là khóa tie-break ổn định.
- Phạm vi child được kiểm tra qua session parent; tên app được giải mã từ ciphertext khi render và trang không được cache.
- Có trạng thái rỗng nếu chưa nhận dữ liệu ứng dụng.

## Xác minh

Chủ dự án chạy `scripts/verify_task065_top_apps.py` ngày 2026-12-05:

- Thirteen eligible apps ranked by duration; exact top-ten order: PASS
- Repeated sessions aggregate; alphabetical tie-break is deterministic: PASS
- App-start, zero-duration, old-window, and another-child events are excluded: PASS
- No-event profile returns an explicit empty ranking: PASS
- TASK-065 top-apps verification: PASS (temporary database removed; synthetic data only)

Verifier chỉ dùng database tạm và tự xóa sau khi chạy. TASK-065 Done theo tiêu chí xếp hạng. Agent lab chưa gửi event app session thật nên portal có thể vẫn hiển thị trạng thái rỗng.
