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

## Đối chiếu bản tích hợp ngày 11/12/2026

- Đã sửa cấu hình của Windows Service để mốc ngừng xử lý policy là 8 giây và mốc dừng service bình thường là 30 giây sau mẫu hoạt động tray cuối cùng. Service có 90 giây chờ tray trước mẫu đầu tiên.
- Verifier gửi POST hoạt động qua IPC, kiểm tra GET trạng thái không gia hạn tín hiệu và xác nhận các biên 8/30/90 giây. Chạy chính vòng lặp `SvcDoRun` với đồng hồ và SCM mô phỏng xác nhận dừng bình thường ở giây 30.
- Bộ cài EXE x64 mới đã được build. SHA-256 `A6AC84A2AED4A344C0E261D2CC71B3DC66BCCFD668FD36013B0977A36EDB884F`. Kiểm tra PowerShell 5.1 trên host dùng stub Tk cho phép thử đối số. Trạng thái SCM trên VM sau khi mất tray vẫn NOT RUN cho bản này.

- **Bản cập nhật giữ ghép đôi đã staged.** EXE SHA-256 `5AFBDB7505431A054BF93785596105B13CE17665038505890497F9BB26B4E7D6`. Bộ xác minh Windows PowerShell 5.1 đã thử hoán đổi mã và khôi phục sau lỗi giả lập. Thông số ghép đôi công khai và phụ thuộc khớp chính xác gói VM 18444 hiện tại. Hyper-V xác nhận checkpoint và chép tệp PASS. Cài trong guest và đo trạng thái SCM thật vẫn NOT RUN.
- **Cập nhật trong VM PASS ở lượt sau.** Ảnh người kiểm thử cho thấy EXE cập nhật mã Agent, giữ phiên ghép đôi và trả về trước khi khởi động service. Backend nhận heartbeat HTTP 200 và chấp nhận WebSocket trên cùng thiết bị. Trạng thái SCM sau khi tray thoát vẫn cần đo.
- **SCM trên VM PASS cho hành vi tự dừng.** Chủ dự án chọn `Thoát agent` trong tray và xác nhận `Get-Service OpenGuardKidsLearningService` trả `Stopped`. Heartbeat cuối đã 71 giây tuổi lúc đối chiếu từ backend. Giới hạn 30 giây được kiểm trong verifier dùng đồng hồ mô phỏng. VM chưa ghi thời điểm thoát tray và thời điểm dừng service bằng đồng hồ độc lập.

## Xác minh SCM trực tiếp

Ngày 2026-12-03, sau khi TASK-030/031 hoàn tất, chủ dự án xác nhận hai phép thử trên service cài thật:

- Có tray và service đang chạy; thoát tray từ menu biểu tượng; sau 40 giây service ở `STOPPED`, `WIN32_EXIT_CODE = 0`. Không tự khởi động lại trong thời gian quan sát.
- Giữ tray đóng; khởi động lại service rồi chờ 105 giây; service ở `STOPPED`, `WIN32_EXIT_CODE = 0`, phù hợp grace period 90 giây và đường dừng bình thường.

Cả hai phép thử SCM đạt. Sau phép thử thứ hai, service được để ở trạng thái Stopped do tray vẫn thoát.
