# Sổ tay thực hành OpenGuard Kids trên máy ảo Windows

Ngày ghi: 06/12/2026. Dùng file này để tiếp tục lab và ghi kết quả, không xem một cửa sổ demo là bằng chứng đã quản lý thiết bị thật.

## Bản tích hợp ngày 10/12/2026

### Kết nối backend 18444 qua switch nội bộ

Ngày 11/12/2026, DHCP của Default Switch hết thời gian chờ trong `OpenGuardKids-Lab`. Backend cũ tiếp tục phục vụ phiên ghép đôi hiện có qua switch nội bộ `OpenGuardKids-Isolated-Lab`. Adapter `vEthernet (OpenGuardKids-Isolated-Lab)` trên host dùng `172.30.80.1/30` và adapter `OpenGuardKids-Backend` của guest dùng `172.30.80.2/30`. Cả hai adapter trên mạng riêng dùng IP tĩnh, không cần gateway hay DNS. Adapter guest nối Default Switch vẫn giữ cấu hình riêng.

Luật firewall `OpenGuardKids-Isolated-Lab-HTTPS-18444` cho phép TCP từ `172.30.80.2` tới `172.30.80.1:18444` trên đúng interface nội bộ. Từ guest, `Test-NetConnection '172.30.80.1' -Port 18444 -InformationLevel Quiet` trả `True`. Từ host, `/health` trả HTTPS 200 với chứng chỉ của hồ sơ `vm-acceptance-20261211-002500`. Heartbeat và WebSocket của Agent đã xác nhận đường mạng, chứng chỉ và ghép đôi.

### Backend riêng cho lượt nghiệm thu có thể khởi động lại

Chạy các lệnh dưới tài khoản Windows của máy host sẽ vận hành backend. Chọn mã lượt mới để tạo bộ khóa và SQLite riêng. Windows DPAPI bảo vệ các khóa ứng dụng theo tài khoản đó.

```powershell
$profile = 'vm-acceptance-' + (Get-Date -Format yyyyMMdd-HHmmss)
$python = '.\.venv\ogk-runtime\tools\python.exe'
& $python scripts/run_vm_acceptance_backend.py --profile $profile --initialize
& $python scripts/create_task078_lab_certificate.py --host-ip 172.30.80.1 --output-dir ".local-certs/$profile"
& $python scripts/build_agent_package.py --exe --lab-origin https://172.30.80.1:18444 --lab-trust ".local-certs/$profile" --output-dir "dist/$profile"
& $python scripts/run_vm_acceptance_backend.py --profile $profile --listen-address 172.30.80.1 --port 18444
```

Lượt `vm-acceptance-20261211-002500` đã có khóa, chứng chỉ và bộ cài. Để khởi động lại lượt này, chạy lệnh cuối với cùng tài khoản Windows. Cổng 18444 phục vụ lượt riêng và phiên VM đã ghép đôi trên cổng 18443 vẫn dùng cấu hình cũ.

Khi sẵn sàng chuyển VM, tạo checkpoint và dùng trạng thái guest sạch để ghép đôi với lượt mới. Từ PowerShell Administrator trên host, chạy `scripts/stage_agent_in_lab.ps1 -PreparedVmSetup -PreparedVmProfile vm-acceptance-20261211-002500`. Chỉ EXE chứa dữ liệu tin cậy công khai được chuyển. SQLite và các tệp khóa vẫn ở host.

### Bộ cài hiện có

Để cập nhật agent đã ghép với lượt 18444, dùng gói mới nhất `dist/vm-acceptance-20261211-002500/ui-tray-fixes/OpenGuardKids-Prepared-VM-Setup.exe` (SHA-256 trong `PROGRESS.md`, thêm lọc web tự bật và trả DNS cũ; checkpoint trước khi cài: `Before ui-tray-fixes upgrade 2026-12-13`). Tạo checkpoint VM. Trong PowerShell Administrator của VM, dừng `OpenGuardKidsLearningService`, chạy EXE, rồi khởi động lại service khi tray đã mở. Gói xác minh đúng backend, chứng chỉ, khóa policy, tài khoản Windows và môi trường Python hiện có. Nếu các kiểm tra đạt, EXE cập nhật thư mục mã Agent và giữ dữ liệu ghép đôi. Bản mã cũ được lưu cạnh thư mục `app` trong Program Files.

Nếu đã có gói `OpenGuardKids-Prepared-VM-Setup.exe` trong `dist/<profile>/` (script tự chọn bản mới nhất, kể cả trong thư mục con), chạy `scripts/stage_agent_in_lab.ps1 -PreparedVmSetup -PreparedVmProfile <profile>` (ví dụ `vm-acceptance-20261211-002500`) trong PowerShell Administrator trên host để chuyển một EXE vào VM. Bản cũ ở gốc `dist/` (10/12) đã xoá ngày 12/12/2026, nên luôn ghi rõ profile. Gói được ràng buộc với tên máy khách trong metadata và mang kèm thông số công khai của máy chủ lab. Nó nâng cấp tại chỗ service OpenGuard Kids LocalSystem đang dừng, giữ bản sao đăng ký SCM trong ProgramData và dừng trước khi ghép thiết bị nếu gặp lỗi. Nhập mã ghép đôi của hồ sơ thử mới ngay khi được hỏi. Dữ liệu và khóa bí mật của server vẫn ở máy chủ.

Các mốc bên dưới ghi kết quả của bản demo trước đó. Với mã hiện tại, dùng bộ cài và quy trình ở [README.md](README.md#cài-và-chạy-bản-tích-hợp-trong-lab). Chuẩn bị checkpoint và một hồ sơ tổng hợp riêng để thử xóa; chạy tray trong tài khoản chuẩn và dùng chế độ VMConnect cơ bản để kiểm thử App Controller theo phiên console. Từ bản mã 12/12/2026 tối, ứng dụng thử có thể nằm ở bất kỳ thư mục nào; bộ cài trước đó chỉ xét `LabApps`, nơi Administrator đặt tệp. Dùng policy ký có SHA-256 của tệp thử. Quan sát kết thúc tiến trình và giải thích trên tray. Với DNS, bắt đầu bằng truy vấn trực tiếp `nslookup blocked-demo.example 127.0.0.1` trong VM đang bật proxy. Chỉ thiết lập resolver của VM sau khi ghi cấu hình ban đầu và có cách khôi phục khi service dừng.

Xem [tiến độ và blocker](PROGRESS.md) trước khi chạy lại. Bài đo một giờ và các thao tác ảnh hưởng Windows cần phiên VM tương tác có quyền.

Khi thử quota/lịch, dùng một ứng dụng tổng hợp với quy tắc cho phép và nhóm trò chơi. Quan sát ứng dụng học tập có quy tắc cho phép, ứng dụng trò chơi sau ân hạn hoặc ngoài lịch, và hiển thị lý do trên tray. Duyệt thêm 15 phút, kiểm rằng quota đổi trên tray và thử lại ứng dụng trong giờ cho phép. Ca này kiểm soát ứng dụng lab; khóa và mở khóa phiên Windows thuộc ca nghiệm thu riêng.

### Kết nối DNS IPv4 và khôi phục trong VM

Từ bản 12/12/2026 (`dns-auto`), service tự chuyển DNS khi trẻ đăng nhập và biểu tượng khay hoạt động, dùng DNS của mạng hiện tại làm upstream, và trả DNS cũ khi trẻ đăng xuất, khi dừng hoặc khi gỡ. Đổi chế độ trong PowerShell Administrator, tại thư mục `$env:ProgramFiles\OpenGuardKids`, rồi khởi động lại service: `.venv\Scripts\python.exe -m app.windows_service set-dns-upstream auto|off|<IPv4>`. Giá trị IPv4 chỉ mở proxy, không tự đổi DNS của Windows.

Lệnh dưới đây dùng khi thử thủ công hoặc cần khôi phục. Nếu service bị hỏng và VM mất mạng, chạy dòng Restore. Xác định tên máy khách và chỉ số adapter qua `hostname` và `Get-NetAdapter` trong VM. Dùng PowerShell Administrator trong VM.

```powershell
& "$env:ProgramFiles\OpenGuardKids\lab_dns.ps1" -Mode Apply -ExpectedGuestName <ten-may-khach> -InterfaceIndex <chi-so>
& "$env:ProgramFiles\OpenGuardKids\lab_dns.ps1" -Mode Restore
```

Ở chế độ IPv4 cố định, chạy dòng Apply khi bắt đầu đo và Restore khi kết thúc. Thêm `-WhatIf` để xem trước thao tác. Backup giữ cấu hình IPv4 ban đầu, gồm chế độ tự động hoặc danh sách DNS tĩnh. Service gọi Restore khi dừng có kiểm soát và script gỡ dừng service rồi gọi Restore trước khi gỡ SCM. Tắt Windows không trả DNS ngay: lần khởi động sau, service trả DNS cũ trước khi trẻ đăng nhập. Ca trình duyệt cần ghi rõ trạng thái DNS mã hóa và resolver IPv6 đang dùng. Tham chiếu [Microsoft Learn về cmdlet DNS](https://learn.microsoft.com/en-us/powershell/module/dnsclient/set-dnsclientserveraddress?view=windowsserver2025-ps).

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
- (06/12/2026) Service/tray khi đó chỉ cho thấy vòng đời và timer demo. Từ 11/12/2026 service đã thực thi bộ đếm, khóa ứng dụng và DNS proxy; xem mục “Điều khiển VM và DNS”.
- Ngày 07/12/2026, bài `TASK-045 --live-hour` đầu tiên trên VM **FAIL**: 2026,9 giây được tính so với 3000 giây dự kiến, sai số 973,1 giây. Chưa rõ VM nhận được bao nhiêu thao tác trong các pha dùng máy và chưa có số stopwatch cuối. Trước khi chạy lại 60 phút, chẩn đoán tín hiệu idle/khóa; xem `evidence/TASK-045-real-time-counter-verification.md`.
- Lượt `--live-hour` thứ hai ngày 07/12/2026 cũng **FAIL**: 1195,9 giây, sai số 1804,1 giây. Không chạy lại 60 phút ngay. Sau khi `git pull` bản có `--probe-seconds`, dùng probe 60 giây để kiểm tra tín hiệu idle/khóa và thời gian tính được khi di chuột trong VM.
- Probe `--probe-seconds 60` trên VM ngày 07/12/2026 **PASS** khi di chuột: 59,0/60 giây được tính, 0 mẫu khóa, 0 mẫu idle dài. Chưa biết pha nào hụt trong các lượt 60 phút; bản script mới sẽ in tổng từng pha cho lần thử sau. (Cập nhật: TASK-045 Done sau bài đo 60 phút đạt sai số ≤30 giây.)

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

Cập nhật 12/12/2026: 83/84 TASK Done. Bảng cũ ngày 06/12 đã được thay bằng danh sách còn lại.

| Thứ tự | Task | Việc còn lại |
| --- | --- | --- |
| 1 | **TASK-084** | Một người khác làm theo `evidence/TASK-084-handoff.md` trên VM có checkpoint: cài sạch bằng `dist/OpenGuardKids-Agent-Lab-Setup.exe` (SHA-256 trong `evidence/TASK-084-independent-run.md`), ghép đôi, thử dashboard và Tray, gỡ và kiểm DNS trở về cũ; ghi máy thử, bản Windows, mã băm, giờ, kết quả và người kiểm tra. |
| 2 | **TASK-004 (tùy chọn)** | Chỉ khi cần nghiệm thu nguyên văn đề bài gốc: VM **Windows 10 x64** riêng, chạy `scripts/check_environment.py` và kiểm `/health` HTTP 200. Không thuộc cổng Done của bản hiện tại. |
| — | **Dọn VM** | Đã xong 12/12/2026: xóa shortcut `game-lab`/`study-lab`, `int06-test-state`, `C:\ogk`; không còn luật tường lửa thử, bản sao lưu hay tệp mã ghép đôi. Giữ shortcut `OGK-Tray.cmd` để mở Tray. |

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

### Điều khiển VM và DNS (cập nhật 11/12/2026)

- Computer Use: cấp quyền cho `C:\Windows\system32\VmConnect.exe` (tier full). Dán clipboard và "Type clipboard text" không vào được guest; gõ từng phím. Chép script vào guest bằng `Copy-VMFile ... -DestinationPath C:\ogk\...` (thư mục tạm, đã dọn ngày 12/12; chép lại khi cần) rồi chạy `powershell -ep bypass -f c:\ogk\<script>.ps1` trong PowerShell Administrator (chủ dự án nhập PIN UAC). Không bấm nút Revert trên thanh công cụ VMConnect.
- Tray dưới `OpenGuardLab`: shortcut `C:\Users\Public\Desktop\OGK-Tray.cmd` chạy `pythonw.exe app\tray_agent.py` từ Program Files. Tray chỉ chạy một phiên mỗi phiên đăng nhập.
- Default Switch trong VM đã nhận DHCP (`172.25.223.30/20`, DNS `172.25.208.1`, có Internet). Resolver ICS này chỉ phục vụ UDP; proxy tự chuyển TCP→UDP.
- Bản trước `dns-auto` — bật proxy DNS cho enrollment đã ghép không có upstream: `& "$env:ProgramFiles\OpenGuardKids\.venv\Scripts\python.exe" -m app.windows_service set-dns-upstream 172.25.208.1` (chạy trong thư mục `$env:ProgramFiles\OpenGuardKids`, Administrator), rồi khởi động lại service. Kiểm `Resolve-DnsName blocked-demo.example -Server 127.0.0.1`.
- Thử trình duyệt: `& "$env:ProgramFiles\OpenGuardKids\lab_dns.ps1" -Mode Apply -ExpectedGuestName $env:COMPUTERNAME -InterfaceIndex <ifIndex của route mặc định>`; khi xong `-Mode Restore`. Policy chặn thử ký bằng `scripts/prepare_task051_dns_policy.py --apply` trên host.
- Thao tác phụ huynh lab không qua form (nhiệm vụ/thưởng): `scripts/lab_reward_task.py --profile vm-acceptance-20261211-002500 status|create|approve|reject`.
- INT-06 (xóa hồ sơ thử): `scripts/lab_int06_deletion.py --profile ... setup --code-file <tệp> --parent-of-device <id thiết bị chính>` / `delete CHILD_ID` / `status [CHILD_ID]`. Trong guest: sao lưu enrollment và `agent-state.sqlite3` của hồ sơ chính trước khi ghép thiết bị thử, khôi phục sau khi xóa.
- Thử offline: luật tường lửa guest `OGK-INT06-offline` (chặn đi tới `172.30.80.1`), quota tạm bằng `PYTHONPATH=. python scripts/prepare_task047_050_policy.py --apply --quota-minutes N`; nhớ đặt lại 33 phút. Usage chỉ tính khi có thao tác trong VM.
- Checkpoint gần nhất: `Before task081-tray-status upgrade 2026-12-12`.
- VM có thể tự khởi động lại vì Windows Update (đã xảy ra ~18:15Z ngày 11/12). Từ bản `service-autostart`, service và Tray tự mở lại sau khi `OpenGuardLab` đăng nhập. Với bản cũ hơn (service Manual): mở Tray bằng `OGK-Tray.cmd` rồi chạy `Start-Service OpenGuardKidsLearningService` trong PowerShell Administrator.

## Máy chủ lab tự chạy khi đăng nhập Windows (host)

Chạy bằng PowerShell thường, dưới đúng tài khoản Windows đã tạo khóa của lượt lab. `Install` đăng ký tác vụ; `Status` xem tình trạng; `Stop` dừng hẳn cho đến khi chạy `Install` lại; nếu bị đóng ngoài ý muốn, tác vụ tự bật lại trong khoảng 5 phút; `Remove` gỡ tác vụ và giữ nguyên dữ liệu. Sau khi sửa mã máy chủ, chạy `Stop` rồi `Install` để nạp mã mới.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\lab_backend_autostart.ps1 -Mode Status -BackendProfile vm-acceptance-20261211-002500
```
