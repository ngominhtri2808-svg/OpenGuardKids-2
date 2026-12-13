# Biên bản xác minh TASK-047 — Ân hạn lưu bài

## Kết luận nghiệm thu ngày 11/12/2026

**Done theo phạm vi chủ dự án chấp thuận:** Sau ân hạn 60 giây, chặn ứng dụng trò chơi có SHA-256 theo policy; giữ desktop và ứng dụng học tập hoạt động. Lượt Windows 11 VM xác nhận game bị kết thúc tại 2040 giây và study vẫn mở; backend ghi `blocked_app`. Verifier quota/NT6 và DNS safety PASS bằng dữ liệu tổng hợp. Không áp dụng `LockWorkStation`, không gọi tổng đài thật và không tuyên bố khóa toàn phiên Windows. Quyết định ở `decisions/TASK-047-save-grace.md`.

## Lượt VM chung với TASK-050 ngày 11/12/2026

Verifier `python -m scripts.verify_task047_nt6_path` PASS ngày 11/12: tại quota đã khóa, ngoại lệ trường học/cứu hộ/111/OS được phép qua gate; DNS quyết định allow cho hai miền an toàn dù có luật block, game vẫn bị chặn. Đây là bằng chứng tích hợp ở lớp quyết định, không chứng minh truy cập từ màn hình khóa Windows.

Checkpoint `Before TASK-047-050 lab app run 2026-12-11`; policy ký v7 quota 33 phút và hai ứng dụng tổng hợp theo SHA-256 trong `LabApps`. `game-lab` mở được trước khi hết quota, Tray báo có 60 giây lưu bài. Quan sát khoảng giữa ân hạn game vẫn mở; sau mốc 60 giây cửa sổ game biến mất, `study-lab` vẫn mở. Backend nhận event `blocked_app` lúc `11:53:22Z`; heartbeat v7 báo quota đã dùng 2040 giây lúc `11:53:26Z`, bằng 1980 + 60. Không lưu ảnh quan sát VM. Logic 60 giây và verifier vẫn PASS. TASK-047 còn In Progress vì chưa có khóa toàn phiên Windows bảo toàn ngoại lệ NT6 và chưa đối chiếu đủ demo D1.

- Ngày xác minh logic: 2026-12-05
- Trạng thái: Verifier logic PASS; TASK-047 vẫn In Progress vì chưa đo 60 giây thật/quan sát khóa và chưa có nội dung demo D1.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell và virtualenv tại `G:\open`.
- Phạm vi: 60 giây ân hạn, khóa đúng ranh giới, ngoại lệ an toàn, trạng thái SQLite sau khi mở lại.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task047_save_grace.py
```

Chạy trong PowerShell thường, không cần quyền Administrator. Thời gian 60 giây được mô phỏng; không cần chờ và không khóa Windows.

## Kết quả cần thấy

- `The complete 60-second save window ends at the exact lock boundary: PASS`
- `Mandatory child helpline and OS emergency calls remain allowed: PASS`
- `Grace progress and locked state persist across SQLite reopen: PASS`
- `TASK-047 save-grace verification: PASS`

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05; các kiểm tra mô phỏng PASS:

```text
The complete 60-second save window ends at the exact lock boundary: PASS
Mandatory child helpline and OS emergency calls remain allowed: PASS
Grace progress and locked state persist across SQLite reopen: PASS
TASK-047 save-grace verification: PASS (simulated 60 seconds; no Windows lock performed)
```

## Demo giao diện 60 giây

Đã thêm demo quan sát trạng thái cho phép lưu bài rồi chuyển sang khóa trong giao diện OpenGuard:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-save-grace
```

Chủ dự án đã chạy demo và gửi ảnh cho thấy sau 60 giây cửa sổ hiển thị `Đã hết 60 giây • trạng thái khóa (demo)` cùng `Quyền truy cập thông thường: ĐÃ KHÓA (DEMO)`. UI tự đóng sau đó. Demo chỉ đổi trạng thái trong ứng dụng; không khóa phiên Windows.

## Còn chờ / giới hạn

Ngày 2026-12-11, Codex chạy lại verifier, đủ 60 giây mô phỏng, ngoại lệ khẩn cấp và lưu trạng thái qua SQLite đều PASS. Nghiệm thu vẫn cần đo 60 giây với Agent thật và xác minh hành vi khóa cuối ân hạn cùng các ngoại lệ bắt buộc trong VM.

## Agent runtime và Tray ngày 2026-12-11

**Bản nâng cấp chạy được trên Windows 11 lab.** Sau khi chủ dự án khởi động `OpenGuardKidsLearningService`, Tray hiển thị giờ còn lại từ chính sách. Backend nhận heartbeat HTTP 200 và policy HTTP 304 từ IP guest, đồng thời chấp nhận WebSocket. SQLite lab ghi `running`, policy v5 và 840 giây đã dùng (18:16:17 giờ Việt Nam). Kết quả xác minh service, Tray và ghép đôi cũ. Ca thông báo lúc bắt đầu 60 giây và thực thi cuối ân hạn trong phiên khách vẫn NOT RUN.

**Thông báo, countdown và trạng thái kết thúc trên Windows 11 PASS.** Lượt dùng quota thật của policy v5, với Service và Tray đã cài. Giờ máy chính theo UTC+7: 18:31:38 còn 01:38 quota; 18:33:17 thấy thông báo lưu bài bật lên và Tray còn 59 giây; 18:34:15 còn 3 giây; 18:34:18 hiện `Đã hết hạn mức và thời gian lưu bài`. Nút xin thêm 15 phút vẫn khả dụng. Các mốc quan sát theo lần lấy trạng thái; kết quả runtime riêng là 60,02 giây. Kết thúc tiến trình thật, khóa phiên và các ngoại lệ NT6 thực tế còn chờ.

`scripts/verify_task077_managed.py --real-grace` dùng đồng hồ monotonic thật và SQLite tạm, với mẫu hoạt động tổng hợp ở đầu vào của `AgentRuntime`. Sau **60,02 giây**, trạng thái chuyển sang hết ân hạn. Chính sách đưa trò chơi thử vào nhóm bị chặn và giữ ứng dụng học tập được phép. Lớp thực thi tiến trình được thay bằng mock để kiểm tra chính xác cấu hình mà runtime gửi. Đây là PASS ở lớp runtime. Khóa phiên Windows và kết thúc tiến trình thật vẫn NOT RUN.

Tray nhận `grace_seconds` từ service và báo một lần khi bắt đầu khoảng lưu bài khả dụng. Verifier xác nhận thông báo không lặp theo từng lượt polling. Bộ cài nâng cấp đã qua kiểm tra PowerShell 5.1 và rollback của installer, được chép vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\task047-grace-notice` sau checkpoint `Before TASK-047 grace notice 2026-12-11`. Chưa chạy bộ cài trong VM. Kênh Computer Use báo `native pipe is unavailable` và chưa có phiên PowerShell Direct đã xác thực.

Verifier không chờ đủ 60 giây thật và không thực thi khóa Windows. Chủ dự án đã quan sát demo UI chuyển trạng thái. Checklist nhắc đối chiếu demo D1 nhưng nội dung D1 chưa có trong workspace. Vì vậy, đã nghiệm thu logic và demo UI; chưa nghiệm thu khóa Windows thật hoặc đối chiếu D1. TASK-047 còn In Progress theo phạm vi checklist hiện tại.
