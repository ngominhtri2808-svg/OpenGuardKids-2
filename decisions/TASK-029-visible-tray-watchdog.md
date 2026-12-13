# TASK-029 — Tự dừng khi không có biểu tượng

- Ngày cập nhật: 03/12/2026
- Trạng thái: TASK-029 Done; verifier logic và hai phép thử vòng đời Windows Service qua SCM đều đạt.
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-15, trang 7; TASK-025/028.

## Thiết kế

- Tray thoát nếu Windows không thể thêm hoặc khôi phục icon.
- Service chỉ tiếp tục sau heartbeat `/v1/status` từ tray hợp lệ. Có grace 90 giây khi service mới chạy; sau heartbeat đầu, 30 giây không có heartbeat sẽ làm `SvcDoRun` thoát bình thường.
- Cập nhật 12/12/2026: service khởi động cùng Windows. Khi tài khoản trẻ chưa đăng nhập, service chờ mà không tính giờ hay chặn; mốc 90 giây tính từ lúc trẻ đăng nhập. Không tra được phiên đăng nhập thì coi như đã đăng nhập, nên vẫn dừng khi thiếu tray.
- Cập nhật 12/12/2026 (chủ dự án chọn): nếu phụ huynh đã đặt mã thoát, lệnh "Thoát agent" cần đúng mã; service kiểm mã bằng bản băm lưu cục bộ. Tray vẫn luôn hiển thị và service vẫn tự dừng khi không có tray. Mã không ngăn được việc kết thúc tiến trình tray bằng Task Manager.
- Khi tray tự thoát hoặc bị đóng, kênh dừng theo heartbeat timeout; service không chuyển sang chế độ nền/ẩn và không thực thi giám sát hay hạn chế.
- Normal service exit dùng mã thành công để Windows failure recovery của TASK-025 không khởi động lại service khi tray vắng.

## Kết quả xác minh

Ngày 2026-12-03, chủ dự án chạy `scripts/verify_task029_watchdog.py`; biên grace 90 giây, heartbeat/timeout 30 giây, đường dừng bình thường của service và fail-visible của tray đều PASS. Biên bản: `evidence/TASK-029-watchdog-verification.md`.

Ngày 2026-12-03, chủ dự án xác nhận trên SCM thật: thoát tray khi service chạy và sau 40 giây service Stopped với exit code 0; khởi động service khi tray vắng và sau 105 giây service Stopped với exit code 0. Biên bản: `evidence/TASK-029-watchdog-verification.md`. TASK-029 Done.
