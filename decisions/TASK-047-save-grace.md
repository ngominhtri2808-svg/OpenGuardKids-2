# TASK-047 — Ân hạn lưu bài

## Giới hạn khóa Windows được xác minh ngày 11/12/2026

Theo tài liệu Win32 chính thức, `LockWorkStation` chuyển người dùng sang màn hình khóa và cần đăng nhập để mở. Trong trạng thái Winlogon locked, secure desktop được hiển thị; portal và ứng dụng trên desktop trẻ không còn tương tác được. Vì vậy không thể dùng API này rồi tuyên bố NT6 vẫn truy cập được. Bản hiện tại giới hạn trò chơi theo policy, giữ desktop và ứng dụng học tập hoạt động. Để thay tiêu chí khóa toàn phiên bằng cách giới hạn ứng dụng, cần quyết định nghiệm thu rõ của chủ dự án.

**Quyết định của chủ dự án ngày 11/12/2026:** Chấp thuận phạm vi khóa ứng dụng trò chơi theo policy sau 60 giây, giữ desktop và ngoại lệ NT6 truy cập được, thay cho khóa toàn phiên Windows. Nghiệm thu TASK-047 theo bằng chứng Windows 11 VM và verifier NT6; không tuyên bố đã khóa màn hình đăng nhập hoặc đã gọi tổng đài thật.

- Trạng thái Done theo phạm vi khóa ứng dụng được chủ dự án chấp thuận ngày 11/12/2026. Mốc runtime, thông báo Tray và chặn ứng dụng tổng hợp thật trong VM đã qua kiểm thử; ngoại lệ NT6 qua verifier logic và cửa sổ học tập tiếp tục hoạt động trong VM.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-05/TASK-047; kết quả quota TASK-043.

## Quy tắc

- Khi usage đạt hạn mức trong TASK-043, mục tiêu thông thường được phép thêm 60 giây usage đã đếm để người dùng lưu bài.
- Ở `limit + 0`, trạng thái là `save_grace` và còn 60 giây; tại `limit + 59` còn 1 giây; tại đúng `limit + 60`, trạng thái chuyển `locked`.
- Bộ đếm và trạng thái khóa đã được TASK-043 lưu theo ngày trong SQLite; mở lại store không cấp lại 60 giây.
- Ngoại lệ TASK-042, gồm hotline 111 và cuộc gọi khẩn cấp hệ điều hành, được đánh giá trước quota lock và vẫn được phép sau hạn.
- Agent runtime dùng `UsageCounter`, ghi thời gian qua `record_daily_usage()` và gửi trạng thái ân hạn tới Tray. Tray hiển thị số giây còn lại và gửi thông báo khi bắt đầu khoảng lưu bài. App Controller áp dụng giới hạn thời gian cho trò chơi lab đã được phân loại rõ trong policy.

## Giới hạn

Verifier mô phỏng xác minh SQLite và ngoại lệ an toàn. Bài đo bổ sung chạy runtime với thời gian thật và tín hiệu hoạt động tổng hợp. Khóa bằng màn hình đăng nhập Windows có thể làm gián đoạn cổng trường và cứu hộ trong desktop của trẻ. Việc triển khai khóa toàn phiên cần có đường truy cập NT6 hoạt động trong trạng thái đó. Chi tiết thử nghiệm ở [biên bản TASK-047](../evidence/TASK-047-save-grace-verification.md).

Để chủ dự án quan sát luồng trong khoảng 70 giây mà không khóa phiên Windows, chạy `python -m app.tray_agent --demo-save-grace`. Cửa sổ đổi nhãn sang `ĐÃ KHÓA (DEMO)` sau 60 giây rồi tự đóng sau 10 giây. Demo UI không phải enforcement Windows.
