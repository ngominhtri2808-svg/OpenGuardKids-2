# Biên bản xác minh TASK-039 — Chạy ngoại tuyến

- Ngày: 2026-12-05.
- Người kiểm tra: Chủ dự án.
- Môi trường: Windows, PowerShell thường; Python môi trường `.venv`.
- Cách chạy: `scripts/verify_task039_offline_policy.py`.
- Trạng thái: PASS theo verifier logic.

## Phạm vi

Verifier dùng SQLite tạm, khóa Ed25519 tổng hợp và thời gian giả lập; không cần Administrator, không cài service, không mở mạng và tự xóa database sau khi chạy.

Kết quả thực tế do chủ dự án chạy và báo lại:

- Cache policy cũ được nâng cấp mà không mất dữ liệu: PASS.
- Policy remote đã ký thay demo cache: PASS.
- Lỗi mạng giữ policy đã xác minh và timer tiếp tục giảm: PASS.
- Tại mốc 7 ngày chuyển fail-open có giới hạn và giữ ngoại lệ an toàn: PASS.
- Khi kết nối phục hồi, policy mới có chữ ký hợp lệ thay cache: PASS.
- Kết thúc `TASK-039 offline-policy verification: PASS`; database tạm đã được xóa, signing key không in ra.

Giới hạn: không rút cáp/mất Internet thật, không kiểm tra WSS/TLS hoặc anti-clock-rollback, và không thi hành enforcement trên Windows. Việc nối transport định kỳ vào tray/service thuộc bước tích hợp.

## Kết quả thực tế

Chủ dự án chạy `scripts/verify_task039_offline_policy.py` trong PowerShell thường ngày 2026-12-05; toàn bộ đầu ra trên PASS. Kiểm thử dùng thời gian giả lập và callback, không rút cáp mạng hay gọi Internet thật.
