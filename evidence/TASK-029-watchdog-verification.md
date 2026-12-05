# Biên bản xác minh TASK-029 — Watchdog tray

- Ngày: 2026-12-03
- Người kiểm tra: Chủ dự án
- Môi trường: Windows client 25H2, build 26200.9974, 64-bit; Windows PowerShell 5.1; Python 3.14.10
- Cách chạy: PowerShell thường; verifier dùng SQLite tạm và token tổng hợp

## Kết quả

Người kiểm tra chạy `scripts/verify_task029_watchdog.py`; cả ba nhóm kiểm tra đều PASS:

- Không có tray: service-presence logic còn hợp lệ trong grace 90 giây, hết grace thì chuyển absent.
- Có heartbeat hợp lệ: presence còn đúng trước timeout 30 giây, hết timeout thì chuyển absent.
- Mã service có đường thoát bình thường khi tray vắng; mã tray có đường fail-visible nếu không thêm được icon.

Verifier kết thúc với `TASK-029 watchdog verification: PASS`.

## Xác minh SCM trực tiếp

Ngày 2026-12-03, sau khi TASK-030/031 hoàn tất, chủ dự án xác nhận hai phép thử trên service cài thật:

- Có tray và service đang chạy; thoát tray từ menu biểu tượng; sau 40 giây service ở `STOPPED`, `WIN32_EXIT_CODE = 0`. Không tự khởi động lại trong thời gian quan sát.
- Giữ tray đóng; khởi động lại service rồi chờ 105 giây; service ở `STOPPED`, `WIN32_EXIT_CODE = 0`, phù hợp grace period 90 giây và đường dừng bình thường.

Cả hai phép thử SCM đạt. Sau phép thử thứ hai, service được để ở trạng thái Stopped do tray vẫn thoát.
