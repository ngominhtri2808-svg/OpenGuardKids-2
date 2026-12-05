# TASK-047 — Ân hạn lưu bài

- Trạng thái: Đã thêm gate logic và verifier; chờ chủ dự án xác minh.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-05/TASK-047; kết quả quota TASK-043.

## Quy tắc

- Khi usage đạt hạn mức trong TASK-043, mục tiêu thông thường được phép thêm 60 giây usage đã đếm để người dùng lưu bài.
- Ở `limit + 0`, trạng thái là `save_grace` và còn 60 giây; tại `limit + 59` còn 1 giây; tại đúng `limit + 60`, trạng thái chuyển `locked`.
- Bộ đếm và trạng thái khóa đã được TASK-043 lưu theo ngày trong SQLite; mở lại store không cấp lại 60 giây.
- Ngoại lệ TASK-042, gồm hotline 111 và cuộc gọi khẩn cấp hệ điều hành, được đánh giá trước quota lock và vẫn được phép sau hạn.
- `evaluate_quota_gate()` chỉ trả quyết định logic/notice. Nó chưa hiển thị overlay thật, chưa khóa Windows, và đếm ân hạn theo usage seconds từ TASK-043 chứ chưa được nối với `UsageCounter`.

## Giới hạn

Verifier mô phỏng đủ 60 giây bằng mốc usage giả lập, xác minh persist và ngoại lệ an toàn. Checklist còn yêu cầu đối chiếu demo D1 nhưng nội dung kịch bản D1 chưa có trong workspace; không tự suy đoán hay tuyên bố đã đối chiếu kịch bản đó. Chưa thực hiện khóa Windows thật.

Để chủ dự án quan sát luồng trong khoảng 70 giây mà không khóa phiên Windows, chạy `python -m app.tray_agent --demo-save-grace`. Cửa sổ đổi nhãn sang `ĐÃ KHÓA (DEMO)` sau 60 giây rồi tự đóng sau 10 giây. Demo UI không phải enforcement Windows.
