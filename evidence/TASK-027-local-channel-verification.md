# Biên bản xác minh TASK-027 — Kênh cục bộ

- Ngày: 2026-12-03
- Người kiểm tra: Chủ dự án
- Môi trường: Windows client 25H2, build 26200.9974, 64-bit; Windows PowerShell 5.1; Python 3.14.10
- Cách chạy: PowerShell thường, verifier cô lập; database tạm và bearer token tổng hợp

## Kết quả

Verifier `scripts/verify_task027_local_channel.py` kết thúc thành công với dòng `TASK-027 isolated local-channel verification: PASS`.

- Cấu hình bind ngoài loopback bị từ chối.
- Không có bearer token và bearer token sai đều nhận HTTP 401.
- Status và policy với token đúng nhận HTTP 200.
- Event hợp lệ nhận HTTP 202; event ngoài schema nhận HTTP 400.
- Body vượt giới hạn nhận HTTP 413.
- Database tạm được dọn thành công khi verifier kết thúc.

## Phạm vi

Biên bản xác nhận kênh cục bộ cô lập với dữ liệu thử. Việc service Windows sử dụng kho/token ProgramData và giao diện tray giao tiếp end-to-end sẽ được xác nhận trong lượt tích hợp sau khi hoàn thành TASK-030/031.
