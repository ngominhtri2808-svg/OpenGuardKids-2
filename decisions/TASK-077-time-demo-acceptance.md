# Quyết định TASK-077 — Nghiệm thu thời gian D1

- Trạng thái: Chủ dự án duyệt runbook tạm và phạm vi mô phỏng TASK-048 ngày 2026-12-06; ký biên bản nghiệm thu D1 ngày 2026-12-11. TASK-077 Done.
- Người quyết định cuối cùng: Chủ dự án.
- Phụ thuộc: TASK-043 đến TASK-048.

## Căn cứ

Checklist yêu cầu quota 3 phút, lịch, bộ đếm 1 giờ, cảnh báo, ân hạn 60 giây và chống lùi đồng hồ. Nội dung kịch bản trình diễn “D1” được ghi là chưa có trong workspace; không có video D1 hoặc tiêu chí bổ sung được cung cấp.

## Bằng chứng thành phần đã có

| Task | Đã xác minh | Giới hạn còn lại |
| --- | --- | --- |
| 043 — quota | Verifier logic PASS: mốc 180 giây bắt đầu grace, khóa logic tại 240 giây; đổi weekday/weekend, SQLite reopen | Chưa nối usage counter vào quota/agent để chạy một luồng thật |
| 044 — lịch | Verifier logic PASS: lưới 7×48, rollover, ranh giới phát hiện trong 5 giây | Chưa nối polling lịch vào agent/khóa Windows |
| 045 — counter | Verifier mô phỏng một giờ PASS, sai số 1 giây theo kết quả đã gửi | Bài live-hour Windows 60 phút, gồm khóa máy/idle và đồng hồ độc lập, chưa chạy |
| 046 — cảnh báo | Verifier PASS và chủ dự án xác nhận đã thấy notification 10/5/1 phút trong demo | Chưa chứng minh mốc cảnh báo lấy từ quota/counter tích hợp |
| 047 — grace | Verifier logic PASS và đã quan sát UI demo chuyển sang trạng thái `ĐÃ KHÓA (DEMO)` sau 60 giây | Chưa khóa session Windows thật; D1 gốc chưa có |
| 048 — clock guard | Verifier mô phỏng lùi 3 giờ PASS | Chưa có bài thử lùi đồng hồ Windows trong môi trường lab riêng |

Chi tiết gốc: các biên bản TASK-043 đến TASK-048 trong `evidence/`.

## Runbook D1 tạm thời

Có thể dùng ngưỡng hiện có để dựng kịch bản kiểm thử cá nhân nếu chủ dự án chấp thuận thay cho D1 gốc:

1. Đặt hạn mức tổng hợp 3 phút; kiểm tra 180 giây bắt đầu cửa sổ lưu 60 giây và 240 giây chuyển trạng thái logic.
2. Đặt lịch có một ranh giới cho phép/khóa; xác nhận evaluator phát hiện ranh giới trong tối đa 5 giây. Không bật khóa Windows trong bước logic.
3. Chạy `verify_task045_usage_counter.py --live-hour` đủ 60 phút với đồng hồ độc lập theo chỉ dẫn trong biên bản TASK-045.
4. Xác nhận ba notification 10/5/1 phút đã có bằng chứng từ TASK-046; không chờ lại nếu mục tiêu chỉ là tổng hợp kết quả thành phần.
5. Chạy demo grace 60 giây nếu cần ghi lại lần nữa; UI demo không khóa phiên Windows.
6. Xác nhận clock rollback bằng verifier mô phỏng. Bài lùi giờ hệ điều hành chỉ thực hiện trong VM/lab có thể khôi phục snapshot và theo quy trình riêng; không chỉnh đồng hồ máy làm việc.

Chủ dự án đồng ý dùng runbook này để nghiệm thu ngày 2026-12-06, và chọn kiểm tra TASK-048 bằng mô phỏng, không đổi đồng hồ Windows thật. Đây không phải nội dung D1 gốc hoặc video.

## Điều kiện để nghiệm thu TASK-077

- Xác nhận dùng runbook trên thay cho kịch bản D1 gốc, hoặc cung cấp nội dung D1 từ giảng viên.
- Bổ sung kết quả live-hour TASK-045 và quyết định phạm vi kiểm thử TASK-048 trên lab an toàn.
- Lưu biên bản cuối có ngày, Windows/Python, phép đo đồng hồ độc lập, kết quả kỳ vọng/thực tế, lỗi và lần kiểm tra lại. Đính kèm video chỉ khi kịch bản/video đã được duyệt.
- Không tuyên bố enforcement Windows thật từ các verifier logic hoặc demo UI.
