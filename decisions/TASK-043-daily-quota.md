# TASK-043 — Hạn mức ngày

- Trạng thái: Đã chốt thiết kế cho prototype; chờ chủ dự án chạy verifier.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-01/TASK-043.

## Quy tắc

- Policy dùng `daily_quota.weekday_minutes` và `daily_quota.weekend_minutes`; mỗi giá trị là số nguyên phút từ 0 đến 1440, không nhận trường lạ.
- Ngày trong tuần được phân loại theo ngày lịch địa phương do caller của agent truyền vào; thứ Hai–thứ Sáu là ngày thường, thứ Bảy–Chủ nhật là cuối tuần. Quy ước timezone cụ thể của thiết bị và giao diện phụ huynh chưa được triển khai.
- Khi usage chạm hạn mức, bắt đầu 60 giây ân hạn để lưu bài. Tại đúng hạn mức + 60 giây, trạng thái quota chuyển sang locked. Ví dụ hạn mức 3 phút: 180 giây bắt đầu ân hạn, 239 giây còn 1 giây, 240 giây khóa.
- Usage và trạng thái khóa được ghi theo ngày trong SQLite. Bộ đếm không vượt quá mốc khóa và trạng thái khóa của ngày đó không bị xóa bởi lần ghi tiếp theo; ngày mới có hàng trạng thái riêng.
- `app/daily_quota.py` chỉ tính/trả trạng thái quota. Nó chưa kết thúc ứng dụng, khóa Windows hay nối vào Windows Service; ngoại lệ an toàn TASK-042 được xử lý riêng.

## Phạm vi xác minh

Verifier dùng ngày và mức quota tổng hợp, xác nhận weekday/weekend, ân hạn 60 giây, lưu bền sau khi mở lại store, chuyển ngày và từ chối policy sai. Không chờ thời gian thực và không khóa máy.
