# Sổ tay thực hành OpenGuard Kids trên máy ảo Windows

Ngày ghi: 06/12/2026. Dùng file này để tiếp tục lab và ghi kết quả, không xem một cửa sổ demo là bằng chứng đã quản lý thiết bị thật.

## 1. Phân biệt nơi chạy

| Nơi | Dùng để làm gì |
| --- | --- |
| Máy chính `MTRIS` | Viết mã ở `G:\open`, chạy API phụ huynh khi cần, quản lý Hyper-V và checkpoint. |
| VM `OpenGuardKids-Lab` | Máy Windows 11 Pro thử nghiệm. Chạy service, tray và các phép kiểm tra trên thiết bị trẻ. |
| PowerShell **Administrator trong VM** | Tạo tài khoản thử, cấp ACL, cài/cập nhật/khởi động service và xem Event Viewer. |
| PowerShell **thường trong VM** | Clone/cập nhật mã, tạo `.venv`, chạy verifier và tray. |
| Phiên `OpenGuardLab` trong VM | Tài khoản **Standard user** để kiểm tra quyền của trẻ; chưa kiểm tra đăng nhập/chạy tray bằng tài khoản này trong VM mới. |

`127.0.0.1` luôn là **chính máy đang chạy lệnh**. Vì vậy `127.0.0.1` trong VM không trỏ đến API đang chạy trên máy chính. Chỉ dùng IP của máy chính sau khi đã cấu hình mạng và API lab phù hợp; không đưa mật khẩu, token, mã ghép đôi hoặc khóa vào ảnh/log.

## 2. Mốc đã làm trên VM này

- VM Hyper-V Generation 2, 4096 MB Dynamic Memory, 2 vCPU, Default Switch, VHDX trên ổ G:, Secure Boot và vTPM. Windows 11 build `10.0.26300`.
- Checkpoint đã tạo: `Windows 11 moi cai`; `Windows 11 + Python 3.14 + Git`; `Lab - service va tray ket noi`. **Kiểm tra tên checkpoint trong Hyper-V Manager trước khi Apply**, vì Apply sẽ đưa VM về trạng thái cũ và bỏ các thay đổi sau mốc đó.
- Python 3.14.10 được cài cho mọi người dùng tại `C:\Program Files\Python314`; Git 2.56.1; mã nguồn ở `C:\Users\ngomi\OpenGuardKids`. `scripts/check_environment.py` đã PASS.
- `OpenGuardLab` đã được tạo bằng `net user OpenGuardLab * /add`; `net user OpenGuardLab` cho thấy tài khoản thuộc `Users`. Script `provision_task030_acl.ps1` đã cấp ACL và tạo IPC token.
- Ngày 06/12/2026, đã khởi tạo `C:\ProgramData\OpenGuardKids\agent-state.sqlite3` trên VM. `icacls` chỉ hiện `Administrators` và `SYSTEM` có Full Control. Sau khi khởi động lại service, `scripts/verify_task031_service_store.py` báo `TASK-031 service-store verification: PASS`: service đọc được policy demo từ ProgramData. `scripts/verify_task031_local_store.py` cũng PASS cho WAL và dữ liệu sau khi mở lại database tạm.
- Đã đăng nhập `OpenGuardLab` lần đầu trong VM, `whoami` là `openguardkids\openguardlab`. Khi service dừng, script `verify_task031_store_acl.ps1` chạy từ `C:\Users\Public\Documents` báo `Standard account cannot open the ProgramData database for writing: PASS`. Sau đó quay lại `ngomi`, khởi động service: `sc.exe query` báo `STATE: 4 RUNNING`, mã thoát `0`. Tray hiển thị `Service cục bộ đang chạy · demo`. Toàn bộ xác minh bổ sung của TASK-031 trên VM Windows 11 này đã PASS trong phạm vi kho SQLite/demo.
- Service `OpenGuardKidsLearningService` đã cài dưới `LocalSystem`, startup `Manual`, từng được xác nhận `STATE: 4 RUNNING`. Tray đã chuyển từ “Service chưa kết nối” sang **“Service cục bộ đang chạy · demo”**.
- VM đã `git pull` tới commit `2245ebe`. Mã mới tự chuẩn bị DLL runtime và đường dẫn import cho service khi `install`/`update`. Hai bước đó đã được áp dụng thủ công trước khi pull ở VM hiện tại.
- Service/tray hiện chỉ cho thấy vòng đời và timer demo. Chưa nối bộ đếm sử dụng, chặn tiến trình hay DNS Windows thành cơ chế thực thi trên máy trẻ.
- Ngày 07/12/2026, bài `TASK-045 --live-hour` đầu tiên trên VM **FAIL**: 2026,9 giây được tính so với 3000 giây dự kiến, sai số 973,1 giây. Chưa rõ VM nhận được bao nhiêu thao tác trong các pha dùng máy và chưa có số stopwatch cuối. Trước khi chạy lại 60 phút, chẩn đoán tín hiệu idle/khóa; xem `evidence/TASK-045-real-time-counter-verification.md`.
- Lượt `--live-hour` thứ hai ngày 07/12/2026 cũng **FAIL**: 1195,9 giây, sai số 1804,1 giây. Không chạy lại 60 phút ngay. Sau khi `git pull` bản có `--probe-seconds`, dùng probe 60 giây để kiểm tra tín hiệu idle/khóa và thời gian tính được khi di chuột trong VM.
- Probe `--probe-seconds 60` trên VM ngày 07/12/2026 **PASS** khi di chuột: 59,0/60 giây được tính, 0 mẫu khóa, 0 mẫu idle dài. Chưa biết pha nào hụt trong các lượt 60 phút; bản script mới sẽ in tổng từng pha cho lần thử sau. TASK-045 vẫn In Progress.

## 3. Mở lại lab sau checkpoint hoặc sau khi tắt VM

1. Trên **máy chính**, mở Hyper-V Manager → chọn `OpenGuardKids-Lab` → **Start** (nếu đang Off) → **Connect**. Không bấm Apply checkpoint khi chỉ muốn tiếp tục phiên hiện tại.
2. Trong **VM**, mở PowerShell thường, gõ từng dòng rồi nhấn Enter:

   ```powershell
   Set-Location "$env:USERPROFILE\OpenGuardKids"
   git status --short
   .\.venv\Scripts\python.exe .\scripts\check_environment.py
   ```

   Chỉ chạy `git pull` khi muốn lấy mã mới và đã xem `git status` để không ghi đè sửa đổi tại VM.
3. Trong **VM**, mở PowerShell thường để chạy tray và **giữ cửa sổ này mở**:

   ```powershell
   Set-Location "$env:USERPROFILE\OpenGuardKids"
   .\.venv\Scripts\python.exe -m app.tray_agent
   ```

4. Mở **PowerShell Run as Administrator trong VM** ở cửa sổ khác. Kiểm tra rồi khởi động service nếu đang `STOPPED`:

   ```powershell
   sc.exe query OpenGuardKidsLearningService
   Set-Location "$env:USERPROFILE\OpenGuardKids"
   .\.venv\Scripts\python.exe -m app.windows_service start
   sc.exe query OpenGuardKidsLearningService
   ```

   Nếu lệnh `start` báo “already running”, chỉ cần xác nhận `STATE: 4 RUNNING`. Tray có thể cần vài giây để đổi sang “Service cục bộ đang chạy · demo”. Service có watchdog và có thể dừng khi tray không gửi heartbeat; vì vậy mở tray trước.

## 4. Nếu phải dựng lại từ checkpoint trước khi có mã nguồn

Các lệnh dưới đây chạy **trong VM**, từng dòng một. Nếu `OpenGuardKids` đã tồn tại thì **không clone đè**; dùng `git status`/`git pull` ở thư mục đó.

PowerShell thường:

```powershell
Set-Location $env:USERPROFILE
git clone https://github.com/ngominhtri2808-svg/OpenGuardKids-2.git OpenGuardKids
Set-Location "$env:USERPROFILE\OpenGuardKids"
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\scripts\check_environment.py
```

PowerShell **Administrator** trong VM, chỉ khi chưa có `OpenGuardLab`/service:

```powershell
net user OpenGuardLab * /add
net user OpenGuardLab
Set-Location "$env:USERPROFILE\OpenGuardKids"
Set-ExecutionPolicy Bypass -Scope Process -Force
& .\scripts\provision_task030_acl.ps1 -ChildAccount OpenGuardLab
.\.venv\Scripts\python.exe -m app.windows_service install
```

Kiểm tra `net user OpenGuardLab`: **Local Group Memberships** phải có `Users`, không có `Administrators`. Nhập mật khẩu ở prompt, không ghi vào file. Bản mã sau commit `2245ebe` tự chuẩn bị Python DLL và file `.pth`; nếu dùng bản cũ và service báo lỗi, `git pull` trước rồi chạy `python -m app.windows_service update` trong PowerShell Administrator. Xem lỗi chi tiết ở **Event Viewer → Windows Logs → Application → Source: Python Service**.

## 5. Việc cần thực hành tiếp, theo thứ tự

Đây là các mục **chưa Done** trong `Checklist_OpenGuard_Kids.md` ngày 06/12/2026. Các verifier PASS trước đây chỉ chứng minh phạm vi ghi trong biên bản tương ứng.

| Thứ tự | Task | Làm trên lab và bằng chứng cần giữ |
| --- | --- | --- |
| 1 | **TASK-045, TASK-077** | Trong phiên người dùng Windows của VM, chạy `scripts/verify_task045_usage_counter.py --live-hour` bằng PowerShell thường. Dùng đồng hồ độc lập: 0–15 phút hoạt động, 15–20 khóa máy, 20–30 mở máy nhưng để yên, 30–60 hoạt động. Ghi số đếm, đồng hồ, sai số tối đa 30 giây; tổng hợp theo runbook D1 đã duyệt. Xem `evidence/TASK-045-real-time-counter-verification.md` và `decisions/TASK-077-time-demo-acceptance.md`. Bộ đếm này **chưa nối vào service**. |
| 2 | **TASK-032, TASK-078** | Khi API phụ huynh trên máy chính và agent lab đã kết nối mạng đúng, thử consent → tạo mã 8 ký tự → nhập mã ẩn ở agent → ghép đúng child; kiểm session/CSRF, mã hết hạn và không dùng lại. Sau đó chạy ma trận INT-01…INT-07 trong `decisions/TASK-078-integration-acceptance.md`: policy ≤60 giây, lệnh/ACK <5 giây, offline/reconnect, yêu cầu, xóa **child thử dùng một lần**, watchdog. Chưa có lượt nghiệm thu tổng hợp Windows 10 và 11. |
| 3 | **TASK-080, TASK-081** | Ở portal, lưu 2 nhóm ứng dụng cùng ngân sách, tải lại trang xác nhận version/giá trị; agent lab nhận policy và xác nhận nhóm không trừ nhầm nhau. Với thưởng giờ, tạo nhiệm vụ thử 15 phút, agent nộp, phụ huynh duyệt một lần, polling không cộng lần hai; thử một nhiệm vụ bị từ chối. Xem `evidence/TASK-080-application-group-budgets.md` và `evidence/TASK-081-reward-tasks.md`. Đây vẫn là quota cache logic, chưa cộng vào bộ đếm Windows thật. |
| 4 | **TASK-047, TASK-048** | TASK-047 đã có demo UI 60 giây nhưng chưa có khóa phiên Windows thực. TASK-048 đã PASS mô phỏng; theo quyết định chủ dự án, dùng mô phỏng cho runbook D1, **không cần đổi giờ máy chính**. Nếu muốn thử yêu cầu gốc của TASK-048, chỉ đổi giờ trong VM có checkpoint rồi khôi phục giờ chính xác. Xem biên bản từng task trước khi kết luận Done. |
| 5 | **TASK-050, TASK-051, TASK-054** | Chỉ sau khi code đã nối detector/terminator và DNS Windows vào agent, dùng ứng dụng thử và tên miền `.example` để kiểm chặn thật/allow, giải thích lý do, CNAME Google/Bing/YouTube và trình duyệt. Verifier tổng hợp và toast demo hiện có **không chứng minh** tiến trình bị kết thúc hay trình duyệt dùng DNS proxy. Không đổi DNS của máy chính. Xem các biên bản `evidence/TASK-050-*`, `TASK-051-*`, `TASK-054-*`. |
| 6 | **TASK-004** | Cần một VM **Windows 10 x64** riêng: chạy `scripts/check_environment.py` và kiểm API `/health` HTTP 200, lưu phiên bản và ảnh/output. Windows 11 VM này không thay thế bằng chứng Windows 10. |
| 7 | **TASK-083, TASK-084** | Sau các nghiệm thu trên, hoàn thiện báo cáo/hồ sơ và hướng dẫn cài, chạy, gỡ; nhờ người khác làm theo trên máy lab và ghi chỗ còn khó hiểu. |

Lệnh riêng cho bài đo 1 giờ, chạy trong **PowerShell thường của VM**:

```powershell
Set-Location "$env:USERPROFILE\OpenGuardKids"
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py --live-hour
```

Lệnh chẩn đoán nhanh trước khi đo lại, chạy trong **PowerShell thường của VM** sau khi cập nhật mã, rồi di chuột trong VM mỗi 5–10 giây:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py --probe-seconds 60
```

Probe in `locked`, `idle`, `counted` mỗi 10 giây và tổng cuối. Đây không phải bài nghiệm thu 60 phút. Nếu VM mở khóa và được thao tác đều, `locked=False`, `idle` thường dưới 10 giây và `counted` tăng gần 60 giây. Nếu không như vậy, xử lý tín hiệu VM trước khi đo một giờ nữa.

**Còn chờ tray dưới tài khoản trẻ:** `OpenGuardLab` đã đăng nhập và PASS phép thử không ghi được database; mã nguồn hiện nằm trong profile `ngomi`. Không nới ACL của kho ProgramData để chữa lỗi truy cập mã nguồn. Trước khi thử tray dưới tài khoản trẻ, cần cách cài đặt chung mà tài khoản Standard user đọc/chạy được; sau đó chạy `scripts/verify_task030_acl.ps1` dưới tài khoản trẻ và giữ nguyên giới hạn ghi database/token.

## 6. Mẫu ghi kết quả sau mỗi buổi lab

Ghi vào biên bản `evidence/TASK-...md` của task tương ứng; không sửa trạng thái checklist thành Done chỉ vì lệnh khởi động hoặc verifier mô phỏng PASS.

```text
Ngày/giờ (Asia/Saigon):
Task và ca thử:
Máy: Windows edition/build, Python, git commit:
Tài khoản chạy: Administrator / người dùng thường / OpenGuardLab:
Checkpoint trước thử:
Lệnh hoặc thao tác đã chạy:
Kỳ vọng:
Kết quả thực tế và thời gian đo:
PASS/FAIL; lỗi và cách kiểm lại:
Ảnh hoặc đường dẫn evidence (đã che bí mật):
```

Để lấy commit ở VM: `git rev-parse --short HEAD`. Để xem Windows build: `winver`. Tạo checkpoint mới **trước** phép thử có thể làm hỏng môi trường VM; đặt tên có ngày và mục đích, rồi xác nhận checkpoint xuất hiện trong Hyper-V Manager.
