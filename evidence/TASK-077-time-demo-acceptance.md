# Biên bản TASK-077 — Nghiệm thu thời gian D1

- Trạng thái: Done. Chủ dự án ký biên bản tổng hợp D1 ngày 11/12/2026 theo runbook đã duyệt.
- Ngày lập runbook: 2026-12-06.
- Người lập: Codex.
- Người kiểm tra tổng hợp: Chủ dự án, ký ngày 11/12/2026.
- Môi trường tổng hợp: Windows 11, Python 3.14.10, theo các biên bản thành phần; mỗi phép thử có môi trường riêng trong evidence tương ứng.

## Ma trận bằng chứng hiện có

| Thành phần | Trạng thái | Bằng chứng |
| --- | --- | --- |
| TASK-043 quota 3 phút + 60 giây grace | Verifier logic PASS | `evidence/TASK-043-daily-quota-verification.md` |
| TASK-044 lịch tuần | Verifier logic PASS; chưa thực thi khóa Windows | `evidence/TASK-044-weekly-schedule-verification.md` |
| TASK-045 usage counter | Mô phỏng và live-hour PASS. Chủ dự án đối chiếu bằng đồng hồ điện thoại, sai số ≤30 giây | `evidence/TASK-045-real-time-counter-verification.md` |
| TASK-046 cảnh báo | Verifier PASS; notification 10/5/1 phút đã được chủ dự án xác nhận | `evidence/TASK-046-time-warnings-verification.md` |
| TASK-047 grace 60 giây | Verifier PASS; UI demo đã quan sát; khóa Windows/D1 còn chờ | `evidence/TASK-047-save-grace-verification.md` |
| TASK-048 clock rollback | Verifier mô phỏng PASS; chủ dự án chọn mô phỏng cho D1, không đổi đồng hồ Windows thật | `evidence/TASK-048-clock-rollback-verification.md` |

## Việc còn chờ

1. Chạy bài đo 60 phút của TASK-045 và lưu số đo đồng hồ độc lập. Lệnh và các mốc dùng máy/khóa/idle nằm trong biên bản TASK-045.
2. Sau khi bài đo đạt, đối chiếu kết quả với runbook tạm đã được chủ dự án duyệt ngày 2026-12-06; ghi số đo, sai số và môi trường thực tế.
3. Cập nhật kết quả tổng hợp và video demo nếu được yêu cầu rồi mới chuyển checklist sang Done. Phạm vi TASK-048 trong D1 là mô phỏng, theo quyết định của chủ dự án.

Chưa có bài đo tổng hợp mới được chạy trong TASK-077. Các PASS thành phần ở bảng trên giữ nguyên phạm vi prototype của từng task.

## Kiểm tra mã tích hợp ngày 10/12/2026

- PASS logic và IPC trên Windows 11, CPython 3.14.5. Service nhận mẫu từ tray, tính quota ngày kể cả khi trạng thái server offline, bỏ qua mẫu khóa và bỏ hiệu lực policy hết hạn. Các verifier TASK-043–048 đều chạy ở chế độ mô phỏng.
- BLOCKED bài live-hour/D1 do phiên thực thi không có quyền truy cập VM Hyper-V. Hai lần đo cũ vẫn là FAIL. Triển khai khóa Windows và xác minh NT6 cùng khóa còn mở. TASK-077 giữ In Progress.

### Lượt tiếp tục trên workspace

- PASS `scripts/verify_task077_managed.py`. Mô phỏng một giờ qua `AgentRuntime.observe_activity` cho 2.999/3.000 giây kỳ vọng, sai số 1 giây. Quan sát các mốc 10/5/1 phút, quota còn sau khi mở lại SQLite và ghi nhận một lần đồng hồ mô phỏng lùi 3 giờ.
- PASS mô phỏng hạn mức 180 giây, ân hạn từ 60 còn 1 giây và trạng thái hết hạn ở giây 240. Lịch đổi trạng thái đúng mẫu tại ranh giới ô 30 phút. Tăng/hạ quota trong ngày giữ thời gian đã dùng.
- PASS kiểm thử callback: quota hết hạn chặn ứng dụng lab có SHA-256 được xếp nhóm trò chơi, giữ quy tắc cho phép của ứng dụng học và tiếp tục cho phép trò chơi sau lệnh cộng giờ. PID và đường dẫn nằm trong phạm vi dữ liệu tạm của agent.
- NOT RUN đo hoạt động Windows bằng đồng hồ độc lập, khóa/mở khóa phiên và quan sát cảnh báo trong VM. Mô phỏng trên đây giữ TASK-077 In Progress.

Ngày 11/12/2026, đã chép verifier TASK-045 cập nhật vào VM. Verifier yêu cầu nhập thời lượng và thời gian sử dụng theo đồng hồ độc lập, kiểm tra đã quan sát khóa phiên và idle khi mở khóa. Chạy mô phỏng và xác minh nhập số PASS. Bài đo 60 phút vẫn NOT RUN.

Lượt 60 phút kế tiếp trên VM FAIL với sai số 302,9 giây. Sau khi bổ sung kiểm tra WTS, probe 60 giây trong cùng VM PASS với 36 mẫu khóa, bộ đếm giữ 16,0 giây trong pha khóa và tiếp tục sau khi mở khóa. Chưa đo lại 60 phút trên bản sửa. [Biên bản chi tiết](TASK-045-real-time-counter-verification.md)

Preflight thực tế sau bản sửa đã đạt qua hai lượt trên cùng VM. Lượt khóa ghi 300 mẫu và cộng 0,0 giây. Lượt idle cách ly ghi 50 mẫu liên tiếp trên ngưỡng, cộng 0,00 giây sau ngưỡng và tiếp tục đếm khi thao tác. Chờ bài đo 60 phút với đồng hồ độc lập để hoàn tất tiêu chí thời lượng. [Biên bản chi tiết](TASK-045-real-time-counter-verification.md)

Lượt 60 phút sau preflight lấy đủ 3.600,00 giây và ghi 0,0 giây ở pha khóa. Tiêu chí nghiệm thu thời lượng còn mở vì pha hoạt động cuối có 134 mẫu idle ngoài lịch khi kênh điều khiển gián đoạn. [Biên bản lượt đo](TASK-045-real-time-counter-verification.md)

Lượt tiếp theo PID `9076` ghi 3.014,3 giây, gồm 0,0 giây trong pha khóa. Windows dừng đếm trong lúc idle và tiếp tục khi có thao tác. Chủ dự án đo bằng đồng hồ điện thoại độc lập và xác nhận sai số ≤30 giây, hoàn tất TASK-045. [Biên bản lượt đo](TASK-045-real-time-counter-verification.md)

- **PASS NT6 ở lớp policy.** `verify_task077_managed.py` kiểm tra quota đã hết ân hạn và lịch đã đóng cùng lúc. Bộ lọc Agent vẫn lập ngoại lệ chính xác cho miền trường học/cứu hộ đã cấu hình, miền đối chứng bị chặn và bộ đánh giá không chặn 111 hoặc cuộc gọi khẩn cấp. Không thực hiện cuộc gọi, khóa Windows hoặc đổi DNS trong phép thử. Bài D1 mô phỏng vẫn đạt 2.999/3.000 giây.

## Biên bản tổng hợp D1 ngày 11/12/2026 — chủ dự án đã ký

Kịch bản: runbook D1 tạm đã được chủ dự án duyệt ngày 06/12/2026 thay cho D1 gốc (không có nội dung D1 hay video từ giảng viên trong workspace). Môi trường: host Windows 11 Pro 10.0.26300, Python 3.14.10 trong `.venv`; lab VM `OpenGuardKids-Lab` Windows 11 cho các ca thực tế. Người lập: Claude Code. Người ký: chủ dự án, ngày 11/12/2026.

| Ngưỡng F1 | Kỳ vọng | Thực tế | Kết quả | Bằng chứng |
| --- | --- | --- | --- | --- |
| Quota 3 phút | Ân hạn bắt đầu tại 180 s, khóa tại 240 s | Mô phỏng service đúng mốc; VM policy v7: chặn `game-lab` tại 1980 + 60 = 2040 s | PASS | TASK-043, TASK-050, `verify_task077_managed.py` |
| Lịch tuần | Đổi trạng thái tại ranh giới ô 30 phút, phát hiện ≤5 s | Đúng mốc trong verifier | PASS (logic) | TASK-044 |
| Bộ đếm 1 giờ | Sai số ≤30 s so với đồng hồ độc lập | VM: 3.014,3 s, khóa cộng 0,0 s, idle dừng đếm; chủ dự án xác nhận sai số ≤30 s bằng đồng hồ điện thoại | PASS (REAL_LAB) | TASK-045 |
| Cảnh báo 10/5/1 phút | Ba mốc hiển thị | Verifier PASS; chủ dự án đã thấy notification | PASS | TASK-046 |
| Ân hạn 60 s | Tray báo lưu bài, khóa ứng dụng sau 60 s | VM: còn 59 s lúc 18:33:17, hết hạn 18:34:18; game bị kết thúc, study vẫn mở | PASS (phạm vi khóa ứng dụng đã duyệt) | TASK-047, `decisions/TASK-047-save-grace.md` |
| Chống lùi đồng hồ | Phát hiện lùi 3 giờ, không mất quota | Verifier mô phỏng PASS; không đổi đồng hồ thật theo quyết định chủ dự án | PASS (mô phỏng) | TASK-048 |
| NT6 khi đã khóa | Cổng trường, cứu hộ, 111, cuộc gọi khẩn cấp vẫn được phép; game bị chặn | Quota + DNS đúng thứ tự ngoại lệ | PASS (logic) | `verify_task047_nt6_path.py`, TASK-042 |

Chạy lại ngày 11/12/2026 trên host, tất cả exit 0: `verify_task043_daily_quota`, `verify_task044_weekly_schedule`, `verify_task046_time_warnings`, `verify_task047_save_grace`, `verify_task047_nt6_path`, `verify_task048_clock_rollback`, `verify_task077_managed` (2.999/3.000 s), `verify_task042_safety_exceptions`.

Lỗi và kiểm tra lại: hai lượt live-hour TASK-045 trước FAIL (973,1 s; 1.804,1 s), một lượt FAIL 302,9 s; đã sửa kiểm tra WTS/idle và lượt PID `9076` đạt. `verify_task047_nt6_path.py` thiếu đường dẫn `app` khi chạy trực tiếp; đã sửa và chạy lại PASS.

Giới hạn không tuyên bố: không khóa toàn phiên Windows (thay bằng khóa ứng dụng theo policy), không gọi 111 thật, không đổi đồng hồ hay DNS host, không có video D1. Lịch tuần và NT6 kiểm ở lớp logic.

Kết luận: TASK-077 Done. Chủ dự án ký biên bản ngày 11/12/2026 với các giới hạn nêu trên.
