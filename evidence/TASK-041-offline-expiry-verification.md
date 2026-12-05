# Biên bản xác minh TASK-041 — Áp dụng hết hạn ngoại tuyến

- Ngày: 2026-12-05.
- Người kiểm tra: Chủ dự án.
- Môi trường: Windows, PowerShell thường; Python môi trường `.venv`.
- Cách chạy: `scripts/verify_task041_offline_expiry.py`.
- Trạng thái: PASS theo verifier logic.

## Phạm vi

Verifier dùng SQLite tạm và thời gian UTC giả lập; không cần Administrator/service, không mở mạng.

Kết quả thực tế do chủ dự án chạy và báo lại:

- Tại N−1 giây, các quy tắc policy cache còn hiệu lực: PASS.
- Tại đúng N, hard rules bị loại khỏi policy hiệu lực, ngoại lệ an toàn còn nguyên: PASS.
- Sau N ngày, fail-open giới hạn và ngoại lệ còn qua lần mở lại store: PASS.
- Mô phỏng xác minh lại thành công khôi phục policy đã xác minh: PASS.
- Kết thúc `TASK-041 offline-expiry verification: PASS`; database tạm đã được xóa.

Giới hạn: không kiểm tra Internet vật lý, thay đổi đồng hồ hệ điều hành hoặc thực thi khóa/chặn thật. Schema ngoại lệ an toàn cụ thể thuộc TASK-042.

## Kết quả thực tế

Chủ dự án chạy `scripts/verify_task041_offline_expiry.py` trong PowerShell thường ngày 2026-12-05; toàn bộ đầu ra trên PASS. Thời gian và việc xác minh lại được mô phỏng; không kiểm tra mạng thật.
