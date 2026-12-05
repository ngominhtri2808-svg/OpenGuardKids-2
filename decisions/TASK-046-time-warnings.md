# TASK-046 — Cảnh báo thời gian

- Trạng thái: Đã triển khai logic và kết nối notification tray cho countdown hiện có; chờ verifier.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-04/TASK-046.

## Quy tắc

- Cảnh báo ở các mốc còn đúng 10 phút (600 giây), 5 phút (300 giây) và 1 phút (60 giây). Nếu polling nhảy qua nhiều mốc, tracker trả các mốc đã qua; khi có policy revision mới hoặc countdown được tăng, nó bắt đầu chu kỳ cảnh báo mới.
- Tray polling status hiện có mỗi 2 giây, phát thông báo Windows cho các mốc đã vượt. Không phát cảnh báo quota khi policy remote đã hết hạn/`enforcement_enabled` false; demo countdown vẫn được phép minh họa cảnh báo.
- Tracker dùng `remaining_seconds` hiện có trong status. Nó chưa tính remaining trực tiếp từ `daily_quota` và usage counter; việc nối bộ đếm, quota và cảnh báo thuộc tích hợp agent sau này.

## Giới hạn

Verifier kiểm tra các ranh giới và nội dung thông báo bằng thời gian giả lập, không đợi đủ 10 phút và không xác nhận Windows Notification Center có hiển thị trên máy cụ thể. Tray cần đang chạy, thông báo Windows được bật, và có countdown status để thấy thông báo thật.

Để xem notification không phải chờ countdown, chạy `python -m app.tray_agent --demo-time-warnings`; chế độ này phát ba thông báo cách nhau 9 giây rồi tự thoát. Đây chỉ là demo UI, không áp dụng quota.
