# Biên bản xác minh TASK-045 — Đếm thời gian thực

## Lượt D1 ngày 11/12/2026 trên VM

**FAIL.** Đồng hồ độc lập ghi 3.602 giây, người kiểm thử nhập tham chiếu sử dụng 3.000 giây. Bộ đếm báo 3.302,9 giây và sai số 302,9 giây. Pha 15–20 ghi 296,0 giây sử dụng và chỉ 3 mẫu khóa. Pha 20–30 ghi 310,8 giây sử dụng, 3 mẫu khóa và 286 mẫu idle dài. Mốc thực tế của từng thao tác chưa được ghi trong ảnh.

Chủ dự án sau đó đính chính giá trị muốn nhập là 3.300 giây. Chênh lệch số học với giá trị đó là 2,9 giây. Tiêu chí pha khóa vẫn FAIL vì bộ đếm ghi 296,0 giây trong pha khóa. Với lịch chuẩn, tham chiếu là 3.000 giây. Bài đo mới tính từ các mốc thực tế của đồng hồ độc lập.

Đã bổ sung kiểm tra phiên Windows WTS còn hoạt động và đã mở khóa trước khi chấp nhận desktop nhận input. Kiểm thử trạng thái WTS giả lập và bộ đếm mô phỏng PASS.

**Probe 60 giây trên VM với bản sửa PASS.** Verifier trong `task045-wts-check` báo `locked=True` từ mẫu t=17, duy trì ở t=28, 39 và 50, rồi báo `locked=False` ở t=53. Bộ đếm giữ nguyên 16,0 giây trong đoạn khóa, ghi 36 mẫu khóa và kết thúc với 22,0 giây sử dụng. Bài đo 60 phút trên bản sửa vẫn NOT RUN.

Mô phỏng 300 mẫu với ba mẫu đầu báo khóa và phần còn lại báo mở tái hiện 296 giây được tính. Cùng đầu vào với tín hiệu khóa suốt pha cho 0 giây. Đây là tái hiện tại lớp bộ đếm. Log cũ chỉ có tổng theo pha, chưa lưu trạng thái WTS để xác định chính xác Windows trả gì từng giây. [OpenInputDesktop](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-openinputdesktop) · [WTSINFOEX_LEVEL1_W](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoex_level1_w)

Lượt lỗi được báo là VM offline. Verifier và nguồn tín hiệu chỉ gọi API Windows cục bộ và đồng hồ monotonic, không yêu cầu backend hoặc kết nối mạng. Điều này khác với kết nối phiên desktop. Người thử dùng menu Action của VM để khóa. Probe bản sửa xác minh trạng thái khóa/mở thực tế. Log lượt lỗi chưa đủ để khẳng định menu Action đã dẫn tới trạng thái phiên WTS nào.

## Kiểm tra tiền điều kiện trước khi đo lại

Checkpoint Hyper-V `Before TASK-045 preflight 2026-12-11` đã tạo. Bản giao diện `task045-preflight-gui` chạy trong phiên `OpenGuardLab` với PID `13032`, bắt đầu `2026-12-11T00:22:47.881486+00:00`. Log nằm tại `%LOCALAPPDATA%\OpenGuard Kids Lab\TASK-045-preflight-20261211-072236.log`.

**Kết quả preflight thật ngày 11/12/2026.** Pha khóa ghi đủ 300 mẫu khóa và cộng 0,0 giây. Chủ dự án báo bắt đầu mở khóa lúc 07:28:08. Lúc t=329 giây, Windows báo mở khóa. Lúc t=660 giây, Windows báo idle 300,7 giây, tương ứng thao tác cuối khoảng t=359,3. Bộ đếm giữ nguyên 346,3 giây qua cutoff. Lúc t=664 giây, Windows báo tuổi input 0,0 giây. Nguồn tín hiệu chỉ báo tuổi của thao tác, nên log không xác định thao tác đến từ đâu. Pha dùng lại cộng 25,0 giây. Đồng hồ hệ thống và monotonic cùng đo 695,00 giây.

**Preflight FAIL** vì đoạn idle trên ngưỡng có 4 mẫu, dưới ngưỡng 15. Tổng 335,3 giây của pha này bao gồm thời gian mở khóa trước thao tác cuối và thời gian sử dụng sau khi có thao tác trở lại. Verifier mới dành thêm 60 giây cho pha idle, yêu cầu ít nhất 15 mẫu idle liên tục và kiểm trực tiếp phần thời gian bộ đếm cộng sau mẫu vượt ngưỡng. Hồi quy giả lập xác nhận thao tác cuối ở t=359 có thể đạt khi giữ idle, và từ chối khi có input mới ở t=664 hoặc khi chỉ thấy vài mẫu khóa. Bản `task045-preflight-gui-v2` đã chép vào VM. Preflight bản mới và live-hour vẫn NOT RUN.

Chế độ **Kiểm tra riêng idle (06:15)** dùng lại cùng nguồn tín hiệu Windows và bộ đếm. Chế độ giữ VM mở khóa, đòi ít nhất 15 mẫu liên tục trên ngưỡng, kiểm tra lượng thời gian cộng trong khoảng đó và xác minh đếm lại khi có thao tác từ 05:50. Dùng kết quả này cùng bằng chứng 300 mẫu khóa, mốc mở khóa và đồng hồ từ PID `13032` để hoàn tất các kiểm tra tiền điều kiện. Hồi quy mô phỏng PASS.

Lượt `task045-idle-check` PID `15868` **FAIL**. Log `TASK-045-preflight-20261211-074415.log` ghi 349,0 giây được tính trong pha 350 giây, 0 mẫu khóa và 0 mẫu vượt ngưỡng idle. Đồng hồ hệ thống và monotonic cùng đo 375,00 giây. Log này chỉ ghi chuyển trạng thái nên chưa thể xác định lúc tuổi thao tác đặt lại trong pha.

Lượt `task045-idle-diagnostics` PID `2220` **PASS**, bắt đầu `2026-12-11T00:54:12.014823+00:00`. Log `TASK-045-preflight-20261211-075359.log` ghi tuổi thao tác mỗi 30 giây. VMConnect thu nhỏ trong pha idle. Tại t=300 giây bộ đếm đạt 300,0 giây, giữ nguyên ở t=330 giây và trong đủ 50 mẫu idle liên tiếp của pha đo. Thời gian cộng sau ngưỡng là 0,00 giây. Khi gửi thao tác trở lại, mẫu t=358 báo tuổi thao tác 0,1 giây. Pha dùng lại cộng 16,1 giây, tổng 316,1 giây. Đồng hồ hệ thống và monotonic đều đo 375,00 giây. Kết quả này cùng bằng chứng đủ 300 mẫu khóa, cộng 0,0 giây và quan sát mở khóa từ PID `13032` đáp ứng các kiểm tra preflight thực. Bài 60 phút vẫn NOT RUN.

Từ PowerShell thường trong VM:

```powershell
$task045Log = Join-Path $env:LOCALAPPDATA ("OpenGuardKids-TASK045-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".log")
Start-Transcript -Path $task045Log
try {
    & "$env:ProgramFiles\OpenGuardKids\.venv\Scripts\python.exe" -u 'C:\Users\Public\Documents\OpenGuardKids-LabSetup\task045-preflight-gui-v2\scripts\verify_task045_usage_counter.py' --preflight
} finally {
    Stop-Transcript
}
```

Theo đồng hồ độc lập, khóa lúc 00:20, mở khóa lúc 05:20 và dùng lại lúc 12:10. Phép thử kết thúc lúc 12:35, tự ghi PID, mốc UTC, lần đổi trạng thái, số mẫu và thời gian theo từng pha. So sánh đồng hồ Windows với monotonic là kiểm tra sơ bộ. Bài 60 phút vẫn cần tham chiếu độc lập. Chỉ chạy bài 60 phút khi preflight thật đạt.

- Trạng thái: Chờ chủ dự án xác minh; TASK-045 vẫn In Progress.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell trong phiên người dùng tương tác, virtualenv tại `G:\open`.
- Bộ kiểm tra nhanh: mô phỏng một giờ, khóa/idle, ngưỡng 5 phút và sai số tối đa 30 giây.
- Bài lab nghiệm thu: chạy một giờ thực, gồm đoạn khóa máy và idle; so sánh counter với đồng hồ độc lập.

## Chạy mô phỏng nhanh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py
```

## Lượt 60 phút trên Windows 11 ngày 11/12/2026

**Đã lấy đủ mẫu, nghiệm thu FAIL vì pha hoạt động bị gián đoạn.** PID `15076`, bắt đầu `2026-12-11T01:01:36.210987+00:00`, log `%LOCALAPPDATA%\OpenGuard Kids Lab\TASK-045-preflight-20261211-080124.log`. Đồng hồ hệ thống và monotonic đều đo 3.600,00 giây. Tổng bộ đếm 2.910,4 giây.

| Pha | Số giây được tính | Mẫu khóa | Mẫu idle quá ngưỡng |
| --- | ---: | ---: | ---: |
| 00–15 phút | 896,0 | 3 | 0 |
| 15–20 phút | 0,0 | 300 | 0 |
| 20–30 phút | 349,3 | 9 | 241 |
| 30–60 phút | 1.665,1 | 0 | 134 |

Tín hiệu khóa ở t=897, mở ở t=1209. Bộ đếm giữ nguyên 896,0 giây trong đoạn này. VMConnect được thu nhỏ trong pha idle theo lịch. Windows báo vượt ngưỡng ở t=1559 và ghi nhận thao tác trở lại ở t=1804. Trong pha cuối, kênh điều khiển gián đoạn khi chủ dự án đổi phiên đăng nhập Codex sau khi tài khoản trước hết hạn mức. Windows báo idle ngoài lịch ở t=2514, thao tác trở lại ở t=2644. Lượt này không đủ điều kiện đối chiếu sai số nghiệm thu theo lịch chuẩn. Bộ chấm đã được cập nhật để từ chối pha hoạt động có mẫu idle vượt ngưỡng. Hồi quy chấp nhận lịch đạt và từ chối lịch gián đoạn, kể cả khi sai số tổng trong giới hạn.

## Lượt đo lại ngày 11/12/2026, PID 9076

**REAL_LAB_PASS — xác nhận thủ công bằng đồng hồ điện thoại.** Codex điều khiển VM Windows 11 và chủ dự án mở khóa ở phút 20. Bộ ghi từ gói `task045-idle-diagnostics` bắt đầu `2026-12-11T02:04:01.115758+00:00` và lưu `%LOCALAPPDATA%\OpenGuard Kids Lab\TASK-045-preflight-20261211-090347.log`. Đồng hồ hệ thống và monotonic trong VM đều đo 3.600,00 giây. Bộ đếm báo 3.014,3 giây.

| Pha | Số giây được tính | Mẫu khóa | Mẫu idle quá ngưỡng |
| --- | ---: | ---: | ---: |
| 00–15 phút | 899,0 | 0 | 0 |
| 15–20 phút | 0,0 | 300 | 0 |
| 20–30 phút | 322,6 | 9 | 268 |
| 30–60 phút | 1.792,7 | 0 | 7 |

Windows báo khóa ở t=900, mở ở t=1209, idle vượt ngưỡng ở t=1532 và đếm lại ở t=1807. Bảy mẫu idle trong pha cuối đều nằm ở đầu pha, trước thao tác tiếp tục. Chênh lệch với lịch danh định 3.000 giây là 14,3 giây. Máy chính chỉ thấy kết quả đã hoàn tất lúc 10:06:00, nên phương pháp đối chiếu mốc bằng máy chính chưa đủ dữ liệu. Verifier workspace đã thêm dòng tiến độ mỗi phút, ghi UTC hoàn tất trong log VM và tách số mẫu nối từ pha idle theo lịch. Kiểm thử mô phỏng với 7 mẫu nối và ca phát sinh idle ngoài lịch PASS.

Chủ dự án xác nhận đã đo bằng đồng hồ điện thoại độc lập và xác nhận trực tiếp: “Tôi xác nhận lệch không quá 30 giây”. Biên bản ghi sai số tuyệt đối **≤30 giây theo xác nhận thủ công**, chưa có số đọc hoặc danh sách mốc thô từ điện thoại. Kết quả nghiệm thu áp dụng cho lượt PID `9076` ngày 11/12/2026.

## Chạy bài lab Windows một giờ

Bản `task045-live-progress` đã chép vào VM. Khi ghi một giờ, cửa sổ báo tiến độ mỗi phút và ghi thời điểm kết thúc UTC trong log. Mốc kết thúc UTC trong guest hỗ trợ đối chiếu với phép đo thực hiện độc lập trên máy chính.

Bản `task045-live-collector` trong VM có nút **Ghi mẫu Windows (60:00)** và lưu log tại `%LOCALAPPDATA%\OpenGuard Kids Lab`. Mốc tham chiếu được ghi trên máy chính trong khi điều khiển VM. Mỗi mốc `start`, `lock`, `unlock`, `last_input`, `resume`, `finish` trong `host_marks_utc_ms` là một cặp giới hạn thời gian epoch, tính bằng mili giây. `guest_observations` chứa `measured_seconds`, `lock_phase_samples`, `idle_phase_long_samples` và `active_phase_long_idle_samples` (tổng số mẫu idle quá ngưỡng của hai pha hoạt động) từ log thực. Chạy `python scripts/verify_task045_usage_counter.py --host-reference <tệp-json>` trên máy chính. Bộ đối chiếu cộng nửa độ rộng của từng khoảng vào giới hạn sai số và chỉ báo PASS khi sai số kể cả độ bất định không quá 30 giây và pha hoạt động không bị gián đoạn. Nếu không quan sát được đủ mốc độc lập, giữ trạng thái chưa nghiệm thu.

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py --live-hour
```

Trên `OpenGuardKids-Lab` đã có bộ cài Agent và bản verifier chép sẵn. Từ PowerShell thường của phiên tương tác, có thể chạy trực tiếp:

```powershell
& "$env:ProgramFiles\OpenGuardKids\.venv\Scripts\python.exe" 'C:\Users\Public\Documents\OpenGuardKids-LabSetup\task045-wts-stopwatch\scripts\verify_task045_usage_counter.py' --live-hour
```

Chạy trong PowerShell thường, không cần quyền Administrator. Khi script nhắc, bật đồng hồ độc lập. Ghi mốc thực tế lúc khóa, mở khóa, thao tác lại và lúc kết thúc. Phút 0–15 dùng máy, phút 15–20 khóa máy, phút 20–30 mở máy rồi để yên, phút 30–60 dùng máy. Trong hai pha dùng máy, có ít nhất một thao tác mỗi 4 phút để tránh ngưỡng idle.

Khi kết thúc, nhập lần lượt mốc kết thúc, khóa, mở khóa, thao tác cuối trước khi để yên và thao tác lại. Có thể nhập phút:giây hoặc số giây. Verifier tự tính tham chiếu, kiểm tra số mẫu khóa so với thời gian khóa ghi độc lập trong pha 15–20, kiểm tra idle khi mở khóa và so sai số với ngưỡng 30 giây. Với các mốc 15:00, 20:00, 20:00, 30:00 và kết thúc 60:02, tham chiếu là 3.002 giây. Kiểm thử tính toán và kiểm tra dữ liệu nhập PASS.

## Kết quả ngày 07/12/2026 trên VM Windows 11

Chủ dự án chạy `--live-hour` trong PowerShell thường của VM `OpenGuardKids-Lab`, đường dẫn mã `C:\Users\ngomi\OpenGuardKids`. Verifier mô phỏng đầu lượt PASS. Script đi qua đủ mốc 15/20/30 phút và kết thúc cửa sổ đo 3600 giây. Kết quả live:

```text
Expected active time: 3000 seconds
Counter active time: 2026.9 seconds
Absolute error: 973.1 seconds
RuntimeError: Live one-hour counter error exceeded 30 seconds: 973.1
```

**Kết quả: FAIL; TASK-045 vẫn In Progress.** Ảnh người dùng cung cấp cho thấy kết quả console, nhưng chưa có số cuối của stopwatch độc lập hoặc ghi chép thời điểm khóa/mở khóa và mức tương tác thực tế trong hai pha dùng máy. Vì vậy chưa thể quy lỗi cho bộ đếm hay thao tác lab. Nếu VM không nhận input liên tục trong các pha 0–15 và 30–60, bộ đếm sẽ dừng sau 5 phút idle; script hiện chỉ in tổng cuối, chưa cho biết pha nào mất thời gian. Cần chẩn đoán tín hiệu khóa/idle trong VM trước khi chạy lại bài 60 phút. Không dùng kết quả này để đánh dấu Done.

## Lượt đo lại ngày 07/12/2026

Chủ dự án chạy lại `--live-hour` trên VM. Console báo `Counter active time: 1195.9 seconds`, `Absolute error: 1804.1 seconds` và `RuntimeError: Live one-hour counter error exceeded 30 seconds: 1804.1`. **FAIL lần hai; TASK-045 vẫn In Progress.** Chưa có số cuối stopwatch hoặc quan sát từng pha, nên chưa kết luận nguyên nhân. Phép lấy mẫu riêng sau lượt đầu báo `workstation_locked: False`, `idle_seconds: 0.109` tại thời điểm đang thao tác; mẫu tức thời đó không giải thích được cả giờ trước.

Đã bổ sung `--probe-seconds 60` để in tín hiệu khóa/idle và thời gian được tính mỗi 10 giây khi di chuột trong VM. Lệnh này chỉ để chẩn đoán, không thay thế nghiệm thu 60 phút. Bài `--live-hour` cũng in tổng theo từng pha sau khi hoàn tất để thấy pha nào hụt thời gian.

## Probe 60 giây trên VM ngày 07/12/2026

Chủ dự án cập nhật mã và chạy `--probe-seconds 60`, di chuột trong VM. Các mẫu `t=0,10,20,30,41,51` đều báo `locked=False`; `idle` nằm trong khoảng 0,0–5,5 giây. Tổng cuối: `counted=59.0s`, `locked_samples=0`, `long_idle_samples=0`. **PASS cho tín hiệu hoạt động trong VM ở trạng thái mở khóa và đang thao tác.** Probe không kiểm trạng thái khóa/idle >5 phút và không xác định pha nào của hai lượt 60 phút trước bị thiếu. Chưa đánh dấu TASK-045 Done.

## Giới hạn

Script đo trực tiếp tín hiệu input trong phiên Windows và chạy bộ đếm riêng để đối chiếu. Agent tích hợp dùng cùng bộ đếm qua IPC từ tray đến Windows Service. Không ghi nội dung phím gõ hay dữ liệu cá nhân.

## Kiểm tra verifier ngày 11/12/2026

- **PASS mô phỏng.** Kiểm thử với đồng hồ giả xác nhận verifier chấp nhận đúng pha, từ chối khóa sai pha, idle sai pha và sai số vượt 30 giây. Các mốc 15/20/30 phút được in ngay cả khi chuyển hướng đầu ra.
- **BLOCKED truy cập phiên tương tác.** Hyper-V xác nhận `OpenGuardKids-Lab` đang chạy và chép verifier đã cập nhật thành công. Computer Use báo `native pipe unavailable`; phiên công cụ chưa có phiên PowerShell vào máy khách.
- **NOT RUN lượt live-hour mới.** Chưa có thời lượng và số sử dụng từ đồng hồ độc lập. Hai lượt ngày 07/12 vẫn FAIL.
