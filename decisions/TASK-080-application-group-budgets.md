# Quyết định TASK-080 — Ngân sách nhóm ứng dụng

- Trạng thái: Triển khai hoàn tất; nghiệm thu một phần ngày 2026-12-06. Chưa đủ điều kiện Done do thiếu xác nhận portal reload và các phụ thuộc TASK-045/077 còn mở. TASK-049 đã Done.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-07, trang 5.
- Người quyết định cuối cùng: Chủ dự án.

## Hành vi đã chọn

- Hai nhóm cố định: `study` (Học tập) và `games` (Trò chơi). Phụ huynh gán từng luật ứng dụng theo `app_id`; không suy đoán nhóm từ tên file hay SHA-256.
- Mặc định `study_limit_minutes = null` (chỉ đo, không giới hạn) và `games_limit_minutes = 45` mỗi ngày. Phụ huynh có thể đổi hạn mức; số phút phải là số nguyên từ 0 đến 1440.
- Chỉ ứng dụng đã biết, có action `allow` và được gán nhóm mới được cộng vào bộ đếm. Ứng dụng bị chặn, không biết hoặc chưa gán nhóm không làm tăng hai bộ đếm.
- Bộ đếm lưu riêng theo `(local_day, group_id)` trong SQLite. Dữ liệu nhóm không gộp hoặc trừ chéo với quota tổng hiện có.
- Hạn mức hiện là kết quả đánh giá logic/bộ đếm. Không tự kết thúc ứng dụng, khóa Windows hoặc tuyên bố enforcement trên thiết bị thật.

## Triển khai

`ApplicationPolicy` mang group assignment và hai hạn mức; trang danh sách ứng dụng cho phép chọn nhóm và chỉnh hạn mức. Policy tiếp tục đi qua versioning, mã hóa và ký như policy ứng dụng hiện có. `app.application_group_quota` ghi/đánh giá thời gian theo ngày; `LocalStateStore` tạo bảng `application_group_quota_state`, dọn quá 90 ngày và xóa khi ticket TASK-072 xóa child. Policy lab hiển thị assignment và hạn mức khi áp dụng.

## Điều kiện nghiệm thu

- Verifier TASK-080 chứng minh hai nhóm có bộ đếm độc lập, ngưỡng trò chơi 45 phút, học tập không giới hạn, lưu qua reopen, qua ngày mới không thừa kế, và loại ứng dụng blocked/unknown.
- Chạy lại verifier retention TASK-071 và deletion TASK-072 sau khi thay đổi vòng đời group counter.
- Trên portal, gán một app thử vào Học tập, một app thử vào Trò chơi, lưu/reload và kiểm tra policy version cùng cấu hình. Dùng fixture/tài khoản lab; không đưa app gia đình thật vào bằng chứng.
- TASK-080 còn In Progress tới khi nghiệm thu các ca trên và hoàn tất phụ thuộc TASK-045, TASK-049, TASK-077. Không tuyên bố đo tiến trình Windows thật hoặc tự đóng game.
