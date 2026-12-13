# Biên bản nghiệm thu TASK-078 — Lượt tích hợp Windows 11

## 11/12/2026 — bộ cài tích hợp trên VM

- **INT-01 ghép đôi PASS:** Chủ dự án chạy bộ cài `61b2076a` trên `OpenGuardKids-Lab`, nhập mã dùng một lần, sau đó EXE tự đóng. Máy chủ xác nhận mã đã dùng và có đúng một thiết bị chưa thu hồi thuộc hồ sơ thử. Không ghi mã hoặc token.
- **Khởi động PASS:** Service chạy và tray dưới tài khoản chuẩn `OpenGuardLab` hiển thị policy cache đã xác minh cùng thời gian còn lại. SQLite lab xác nhận heartbeat có phiên bản policy 1 và 49 giây quota đã dùng.
- **INT-02 cập nhật trực tuyến PASS:** Lượt đầu tăng 30 lên 31 phút, tray tăng quota và heartbeat về sau báo policy phiên bản 2. Lượt đếm qua heartbeat hết hạn ở 65 giây vì heartbeat có chu kỳ riêng. Đo trực tiếp bằng tray ở lượt thứ hai: trước thao tác PUT, tray hiển thị 00:35:35. Ghi thời điểm ngay trước PUT đổi từ 31 lên 36 phút lúc 00:19:24.967 (Asia/Saigon), tray hiển thị 00:40:01 khi chụp xong lúc 00:19:36.167. Độ trễ từ lúc gửi đến lúc quan sát tối đa 11,21 giây. Đã đặt lại quota lab 31 phút sau phép đo.
- **INT-03/05 nhánh thêm giờ PASS:** Tray gửi yêu cầu 900 giây, API phụ huynh duyệt trên hồ sơ tổng hợp và máy chủ ghi ACK WSS `applied` sau 0,17 giây. Tray hiển thị phản hồi và thời gian còn lại tăng từ khoảng 29 phút lên hơn 43 phút. Máy chủ ghi nhận tray đã đọc phản hồi. Lệnh khóa/mở và lặp sau restart chưa chạy trong lượt này.
- **INT-05 nhánh báo chặn nhầm FAIL trên backend đang chạy:** Tray gửi miền thử `review.example` và nhận HTTP 429. Phiên hoạt động định kỳ có khoảng 20 lượt GET phản hồi phụ huynh và 12 lượt GET policy mỗi phút, vượt hạn mức chung 30 của nhóm xác thực. Bản sửa chuyển hai GET này sang hạn mức thông thường, giữ giới hạn đăng nhập, ghi báo cáo và ACK. Hồi quy TASK-013 với nhịp đọc tương ứng và TASK-078 loopback đều PASS. Kiểm thử lại trên backend gắn VM BLOCKED vì khóa dữ liệu và khóa ký policy của tiến trình đang chạy không khớp cấu hình khởi động hiện có.

### Lượt riêng dùng backend đã sửa

- **PASS qua HTTPS và tray IPC loopback.** Verifier gửi 20 lượt đọc phản hồi và 12 lượt đọc policy đã xác thực (304), sau đó gửi hai báo cáo thành công. Bốn quyết định được đọc và ACK. Portal hiển thị kết quả sau tải lại. ACK cộng giờ mất 0,33 giây trong lượt này. Chạy cùng verifier với logic giới hạn cũ tái hiện HTTP 429 ở luồng polling, xác nhận ca hồi quy bắt được lỗi.
- **PASS khởi động lại HTTPS.** Lượt `vm-acceptance-20261211-002500` trên cổng 18444 giữ SQLite và dùng lại bộ khóa DPAPI. Hai tiến trình HTTPS riêng lần lượt phục vụ. Tiến trình thứ hai chấp nhận access token đã cấp, trả cùng policy đã ký và ghi báo cáo từ thiết bị tổng hợp.
- **PASS kiểm tra bộ cài riêng.** EXE SHA-256 `B0EE3F8A4E384E607434AAD2B951CAA7E5D7A8DFC56D5731EFCE9976586E68C2`. ZIP SHA-256 `90BDF0A53C5AE098E67CD5A3E9CD413FB19C84312BC6ECF8292E4DB221059035`. ZIP nhúng trong EXE có cùng hash với ZIP phát hành. Script trong ZIP và lời gọi Python đi qua Windows PowerShell 5.1. Host dùng stub Tk cho phép thử đối số.
- **BLOCKED chạy trên VM.** Tài khoản tiến trình vẫn bị Hyper-V từ chối khi kiểm tra đúng VM, kể cả ngoài sandbox. Guest đang ghép với backend cũ tại cổng 18443. Chưa đo nhánh báo chặn nhầm trên Windows Service sau bản sửa.

### Mở quyền Hyper-V sau đăng nhập lại

- **PASS host Hyper-V và staging.** Đã đọc VM Running, tạo checkpoint `Before acceptance 18444 2026-12-11`, chép EXE hash bắt đầu bằng `B0EE3F8A` qua Guest Service Interface và khởi động lại backend 18444. HTTPS health từ host trả 200.
- **NOT RUN chuyển enrollment và ca báo cáo.** Cần Administrator trong guest để chuẩn bị store mới và cài. Lượt này chưa thay đổi service hoặc enrollment hiện tại.
- **PASS chuyển enrollment ở lượt sau.** Chủ dự án giữ nguyên kho cũ dưới tên riêng, cài service và chạy lại lệnh `pair` trực tiếp sau HTTP 422 đầu tiên. SQLite trên backend 18444 xác nhận một mã đã dùng và một thiết bị chưa thu hồi dùng hồ sơ tổng hợp. Heartbeat và ca báo chặn nhầm còn NOT RUN tại thời điểm đối chiếu.
- **PASS Agent và cập nhật policy trên cổng 18444.** Sau khi mở tray, guest gửi heartbeat, tải policy và mở WebSocket. Qua cửa sổ quan sát, các lượt GET phản hồi (34) trả 200 và GET policy không đổi (10) trả 304. Khi đổi quota từ 31 lên 32 phút, heartbeat gửi revision 2 trong tối đa 27,0 giây. Đã trả hạn mức tổng hợp về 31 phút.
- **PASS INT-05 báo chặn nhầm sau polling trên Windows Service thật.** Người dùng gửi miền tổng hợp `review.example` trên tray. Backend 18444 ghi `POST /reports/false-block` HTTP 202. Phụ huynh đồng ý xem lại qua API và Agent ACK HTTP 204. Chênh lệch giữa `request_decisions.created_at` và `child_acknowledged_at` là 0,41 giây. Trang phụ huynh vẫn hiển thị trạng thái đã duyệt sau GET mới. Policy revision giữ ở 3. Chưa quan sát trực tiếp dòng thông báo trên tray trong lượt này.
- **PASS phần kết nối lại của INT-04 trên bản tích hợp cổng 18444.** Giữ nguyên bằng chứng outbox của chủ dự án ở lượt 10/12. Adapter của đúng VM lab được ngắt trong 66 giây. Backend xuất policy 4 và không nhận heartbeat trong cửa sổ offline. Sau khi nối lại Default Switch, Agent yêu cầu policy với version 3 và nhận HTTP 200, sau đó gửi `known_version=4` và nhận HTTP 304. Nhật ký được đọc trong 25 giây kể từ khi xác nhận kết nối, đạt ngưỡng 60 giây. Lượt này kiểm tra khôi phục mạng và tải policy. Ca outbox và thực thi luật offline giữ nguyên phạm vi bằng chứng trước đó.
- Heartbeat báo revision 4 sau 61,03 giây theo chu kỳ riêng, với usage tăng từ 493 lên 572 giây giữa hai bản ghi. Dùng log GET policy để đo lúc Agent đã nhận version mới. Hạn mức ban đầu đã được khôi phục ở revision 5.

- **INT-07 hồi quy PASS.** Bản sửa tách ngừng xử lý policy sau 8 giây và dừng service bình thường sau 30 giây mất tray. Verifier dùng IPC và gọi trực tiếp vòng lặp `SvcDoRun` trên Windows với SCM mô phỏng. Kiểm tra SCM của bản sửa trên VM vẫn NOT RUN. Xem `evidence/TASK-029-watchdog-verification.md`.
- **INT-07 hành vi tự dừng trên VM PASS ở lượt sau.** Đã cài bản cập nhật giữ ghép đôi, kiểm tra heartbeat, sau đó chủ dự án thoát tray và quan sát SCM `Stopped`. Các biên 8/30/90 giây lấy từ verifier. Lượt VM xác nhận hành vi, chưa đo mốc thời gian chính xác.
- **INT-06 hồi quy PASS.** Trên HTTPS loopback với hồ sơ và SQLite tạm, Agent nhận ticket sau khi nối lại. Lần xóa đầu gặp lỗi SQLite giả lập và Agent chưa gửi ACK. Lần sau xóa thành công và server ghi ACK, nhưng phản hồi bị bỏ. Khi dựng lại Agent từ SQLite và DPAPI, Agent gửi lại đúng ticket và hoàn tất mà không khôi phục outbox hay policy cũ. Dashboard xác nhận hoàn tất, không còn thiết bị chờ và hồ sơ đối chứng còn nguyên. TASK-071 và TASK-072 độc lập cũng PASS. Nghiệm thu trên Windows Service trong VM cần enrollment tổng hợp dành riêng. Gói đã staged có SHA-256 `93623AFD19B56AF11B2213E455856A1D7815DAE95499F252E655A2C4F078030A`.
- **INT-03 phát lại sau restart PASS qua WSS loopback.** Hai lần duyệt riêng cộng tổng 1.800 giây. Với lần thứ hai, verifier ngắt WebSocket sau khi Agent lưu grant cục bộ nhưng trước khi gửi ACK cuối. Backend giữ trạng thái `received`, gửi lại lệnh cho Agent được dựng lại từ cùng SQLite và DPAPI rồi nhận `applied`. Sau phát lại, tổng thời gian cộng vẫn là 1.800 giây và trạng thái IPC phản ánh quota đã lưu. Lượt này không thực hiện restart trên SCM thật.
- **Heartbeat sau restart PASS qua HTTPS loopback.** Lần đầu chưa có policy cache báo `degraded`. Khi tạo lại Agent bằng kho đã ghép đôi và có hoạt động tray, heartbeat đầu tiên báo `running`, đúng revision và thời lượng SQLite. Gói cập nhật EXE SHA-256 `1A8BD4E1408F2672191162C7F7987C2C888117FFACF78BA91BB983360E5AD87B` đã chép vào VM. Chưa cài và đo bản này trên Windows Service thật.

- Ngày: 10/12/2026 (Asia/Saigon)
- Người kiểm tra: Chủ dự án
- Môi trường: Hyper-V VM Windows 11 x64; Python 3.14.10 (the HTTPS verifier reported Windows 11 build 26300)
- Phạm vi lượt này: khôi phục HTTPS sau khi host khởi động lại; enrollment mới; offline policy refresh; thử outbox khi mất mạng và reconnect.
- Bí mật: không ghi pairing code, token, private key hoặc khóa dữ liệu.

## Kết quả INT-04 — Mất mạng và khôi phục

1. Trước lượt khởi động lại, VM giữ policy đã xác minh version 25 khi mất mạng. Sau khi host/API và kết nối VM được khôi phục, VM nhận policy version 26 trong 15,26 giây. Verifier HTTPS xác nhận TLS 1.3, certificate/hostname và `/health` HTTP 200.
2. Một probe tổng hợp `app_start`, thời lượng 0 giây, được xếp trong outbox ngoại tuyến. Bộ đọc chỉ đọc báo `Pending lab outbox events: 1` và `TASK-078 outbox read: PASS`.
3. Lần gửi đầu bị HTTP 403 do device ID trong probe không khớp với thiết bị được enrollment. Không ghi nhận đây là lần nhận thành công. Probe được sao lưu; sau khi enrollment lại, device scope của đúng probe được sửa để khớp thiết bị mới.
4. Sau reconnect, bộ đọc chỉ đọc báo `Pending lab outbox events: 0` và `TASK-078 outbox read: PASS`. Agent uploader chỉ xóa hàng đợi khi phản hồi server xác nhận đầy đủ `accepted + duplicates` bằng số sự kiện đã gửi.

## Giới hạn bằng chứng

- Không lưu ảnh/log chứa nội dung ACK `accepted`/`duplicates`; cũng chưa truy vấn độc lập bảng `event_batch_keys` và `usage_events` của server để đối chiếu đúng một lần ghi. Kết quả outbox 0 chứng minh hàng chờ cục bộ đã drain theo đường ACK của agent, nhưng biên bản không khẳng định độc lập số hàng server.
- Chưa xác minh enforcement của quy tắc khi offline; lab agent chưa nối policy cache vào enforcement Windows thật.
- Đã xác minh INT-01 replay (HTTP 409), INT-02 cache còn sau khi dừng agent process, và INT-03 thời gian nhận lệnh dưới 1 giây. Còn thiếu đối chiếu tray/status sau ghép; ACK `applied` riêng và kiểm tra lệnh không lặp sau restart; INT-05 luồng request/report tích hợp trên tray; INT-06 ca xóa với child thử dùng một lần; và INT-07 watchdog tích hợp.
- Vì vậy TASK-078 vẫn In Progress; lượt này không chứng minh toàn bộ task Done.

## Kết quả INT-03 — Yêu cầu thêm thời gian và lệnh

- Ngày: 10/12/2026; Windows 11 VM, qua HTTPS và authenticated WebSocket.
- Chủ dự án đo từ lúc bấm Duyệt tới lúc agent hiện `Command add_time_15m received and applied`: dưới 1 giây, đạt ngưỡng dưới 5 giây.
- Log agent xác nhận 15 phút được ghi một lần trong lab quota cache.
- Giới hạn: đây không phải thời gian được cộng vào tray countdown; grant chưa nối Windows enforcement. Chưa lưu transcript ACK trường `applied` riêng hoặc kiểm tra chống lặp sau restart.

## Kết quả INT-02 — Cache policy sau khi dừng agent

- Ngày: 10/12/2026; Windows 11 VM.
- Sau khi dừng tiến trình lab agent, chạy `scripts/inspect_task078_policy_cache.py --expect-version 26`.
- Kết quả người kiểm tra xác nhận: `Cached policy version: 26` và `TASK-078 local policy cache read: PASS (read-only)`.
- Kết luận: policy đã xác minh vẫn còn trong SQLite sau khi agent process dừng. Đây là kiểm tra cache qua lần khởi động tiến trình, chưa phải bằng chứng service/tray chính thức nạp và thực thi cache.

## Kết quả INT-01 — Mã ghép dùng một lần

- Ngày: 10/12/2026; Windows 11 VM, enrollment qua HTTPS.
- Lượt đầu enrollment thành công. Lượt tiếp theo dùng lại đúng mã đó bị từ chối với HTTP 409 `pairing_code_consumed`, như mong đợi; không có enrollment thứ hai.
- Không lưu mã ghép hoặc credential trong biên bản.
- Sau khi sửa tray enrollment để nạp CA của lab, chủ dự án chạy tray trong VM bằng mã ghép mới và xác nhận cửa sổ tray xuất hiện. Điều này xác nhận enrollment của tray hoàn tất; chưa đối chiếu tên/device status trên portal.
- Không lưu mã ghép hoặc credential trong biên bản.

## Bản sửa tray HTTPS

- Tray enrollment trước đó không nạp `OPENGUARD_LAB_AGENT_CA_FILE`, dù verifier và lab agent đã xác minh được cùng HTTPS API. Đã cập nhật tray để dùng CA cấu hình với xác minh TLS bình thường và TLS tối thiểu 1.2; lỗi URL/TLS hiện hiển thị nguyên nhân.
- Commit `5617c14` đã push lên `main`; chủ dự án cập nhật VM và xác nhận cửa sổ tray mới xuất hiện.
- Luồng gửi báo cáo chặn nhầm được kiểm tra sau đó; xem mục INT-05 bên dưới. Phản hồi phụ huynh trên tray chưa được xác minh.

## INT-05 — Báo cáo chặn nhầm qua tray (một phần)

- Ngày: 10/12/2026; Windows 11 VM, tray ghép qua HTTPS.
- Sau khi cập nhật tray dùng chung CA lab cho các lời gọi HTTPS, chủ dự án bấm gửi báo cáo chặn nhầm `blocked-demo.example`; dashboard phụ huynh nhận được yêu cầu.
- Phụ huynh chọn **Đồng ý xem lại**; tray hiện thông báo đã nhận quyết định trong khoảng 1 giây. Thời gian đáp ứng đạt ngưỡng dưới 5 giây.
- Ở lần thử tiếp theo, phụ huynh từ chối yêu cầu thêm giờ; tray nhận thông báo từ chối trong dưới 1 giây.
- Phụ huynh cũng từ chối một báo cáo chặn nhầm; tray nhận thông báo từ chối trong dưới 1 giây.
- Phụ huynh duyệt yêu cầu thêm giờ; chủ dự án xác nhận tray hiện thông báo ngay lập tức.
- Đã xác nhận đủ 4/4 kết quả tray: đồng ý xem lại và từ chối báo cáo chặn nhầm; duyệt và từ chối xin thêm giờ. Ba kết quả trước được quan sát trong dưới 1 giây; thời gian nhánh duyệt xin thêm giờ được ghi theo mô tả “ngay lập tức”, chưa đo bằng đồng hồ. Đồng ý xem lại không tự sửa allow-list hoặc policy.
- Còn thiếu: xác nhận trạng thái quyết định còn sau khi tải lại portal trong lượt tích hợp này.

## Tệp truy vết

### Kiểm tra bản service tích hợp ngày 10/12/2026

- PASS trên Windows 11 host, CPython 3.14.5, qua FastAPI HTTPS loopback và cơ sở dữ liệu tạm. Một mã ghép chỉ dùng một lần, replay trả 409. Server nhận heartbeat; service tải policy có chữ ký, lần tiếp theo nhận 304. Request thêm giờ đi qua outbox đúng một lần và máy chủ nhận báo chặn nhầm.
- PASS pin HTTPS/WSS và từ chối pin sai. Mở kết nối WSS thực tới backend và xác minh lifecycle ACK riêng qua verifier TASK-038. Chưa đo lock/unlock thực trên desktop.
- PASS xóa hồ sơ tổng hợp qua ticket server, xóa cache và tệp enrollment cục bộ rồi xác nhận ACK server. Verifier TASK-072 cũng PASS kiểm tra phạm vi hồ sơ khác.
- PASS kiểm tra quota offline, IPC và batch outbox giữ nguyên khi mở lại SQLite. NOT RUN ma trận mới trên VM cho hiệu lực policy trên desktop, lệnh khẩn, mất mạng thật, thời gian phản hồi, portal reload và watchdog SCM. Hyper-V từ chối quyền VM từ phiên này. TASK-078 giữ In Progress.

### Ma trận loopback có thể chạy lại

`scripts/verify_task078_loopback.py` chạy backend FastAPI, SQLite tạm, HTTPS/WSS có ghim chứng chỉ, IPC và agent thực nghiệm. Tài khoản phụ huynh cùng hai hồ sơ kiểm thử được tạo qua API. Không dùng dữ liệu cá nhân hoặc dịch vụ Windows thật.

| Ca | Kết quả |
| --- | --- |
| INT-01 | PASS consent, CSRF, đúng hồ sơ và mã ghép dùng một lần. |
| INT-02/04 | PASS giữ policy khi mô phỏng ngắt client, cache còn sau mở SQLite. Sau khi khôi phục, outbox gồm hai yêu cầu được xử lý đúng một lần trong khoảng 10 giây dù lần ACK đầu bị bỏ sau khi server commit. |
| INT-03/05 | PASS lệnh +15 phút ghi ACK `applied` và tăng quota tray. Đã đo 0,14 giây trong một lượt loopback. Bốn quyết định được đọc và ACK qua tray IPC, giao diện phụ huynh giữ kết quả sau tải lại. Hồi quy riêng xác nhận hai lệnh WSS chờ được gửi lần lượt mà không xen vào ACK. |
| INT-06 | PASS xóa hồ sơ thử khi mô phỏng client mất mạng, xóa local và ACK sau nối lại. Hồ sơ khác còn nguyên. |
| INT-07 | PASS các mẫu tray hết hạn làm worker đóng kênh lệnh. Đọc endpoint status không gia hạn hiện diện. |

Kết quả loopback xác minh luồng phần mềm. Kiểm thử thông báo và biểu tượng khay, SCM, khóa/mở khóa và mất mạng trên VM còn NOT RUN. TASK-078 tiếp tục In Progress.

- Quyết định/runbook: `decisions/TASK-078-integration-acceptance.md`
- Checklist: `Checklist_OpenGuard_Kids.md`
- Event probe tổng hợp: `2d6bb71c-1305-4cd5-83f2-ca352cec2eef`
- Bằng chứng sửa probe: bản sao lưu cục bộ trong `%LOCALAPPDATA%\OpenGuardKids\backups`; không đưa nội dung payload hoặc bí mật vào biên bản này.

## Lượt VM ngày 11/12/2026 tối (Claude Code, Computer Use)

- **INT-03 không lặp sau restart SCM: PASS.** Sau khi cộng thưởng 900 giây (TASK-081), `Restart-Service` lúc 16:42:29Z; `reward_grants` trong `agent-state.sqlite3` vẫn 1 bản ghi; heartbeat tiếp theo dừng ở 2940 giây = 1980 + 900 + 60 giây ân hạn.
- **INT-07 watchdog trên SCM thật: PASS.** Tắt toàn bộ tiến trình Tray lúc 16:43:47.214Z; SCM báo `Stopped` lúc 16:44:18.861Z, tức 31,6 giây. Theo `decisions/TASK-029-visible-tray-watchdog.md`, mất heartbeat 30 giây làm `SvcDoRun` thoát; 1,6 giây còn lại là chu kỳ vòng lặp 1 giây cộng bước dọn dẹp (khôi phục DNS lab, đóng runtime).
- **Tray chạy một phiên: đã sửa và PASS.** Mở shortcut hai lần trước đây tạo hai Tray (hai biểu tượng/thông báo; thời gian dùng không bị đếm đôi vì service tính theo đồng hồ monotonic của chính nó). `app/tray_agent.py` nay giữ mutex `Local\OpenGuardKidsTray`. Gói `task078-tray-single` (SHA-256 `A55CCBB1…5E64`) cài PASS; mở Tray hai lần chỉ còn một cặp tiến trình. Hồi quy TASK-026/029/081 PASS.
- **Policy v8 qua heartbeat**: agent báo `policy_v=8` trong vòng chưa tới 90 giây sau khi ký.

## INT-06 xóa dữ liệu trẻ trên Windows Service thật — PASS (11/12/2026, 17:00–17:05Z)

- Chuẩn bị: checkpoint `Before TASK-078 INT-06 deletion 2026-12-11`. `scripts/lab_int06_deletion.py setup` tạo hồ sơ tổng hợp `924236da…` ("INT-06 xoa thu (lab)") cùng phụ huynh lab, policy ký v1 (quota 120 phút) và mã ghép đôi một lần có consent. Mã chỉ ghi vào tệp, chép vào guest và tự xóa sau khi dùng; không hiện trên màn hình hay chat.
- Trong guest: dừng service và Tray, chuyển `device-enrollment.dpapi` và `agent-state.sqlite3` của hồ sơ chính sang `C:\ProgramData\OpenGuardKids\int06-backup` (SHA-256 `AEF1270D545C…`, `551FAEFDA601…`). Ghép đôi thiết bị thử `618a0c2c…` bằng `pair_device`, mở Tray, khởi động service. Kho cục bộ có policy của hồ sơ thử, quota, trạng thái đồng bộ và đồng hồ.

| Mốc (UTC) | Sự kiện | Kết quả |
| --- | --- | --- |
| 17:01:51 | Luật tường lửa guest chặn đi tới `172.30.80.1` | `Test-NetConnection` 18444 = False; service Running |
| 17:02:18 | Phụ huynh yêu cầu xóa (cùng lớp dịch vụ route dashboard dùng) | Server xóa ngay policy, tên hồ sơ (`key_id=deleted`), thu hồi thiết bị; giữ 1 phiếu chờ thiết bị. Hai hồ sơ khác không đổi |
| 17:02:56 | Vẫn offline | Dữ liệu cục bộ còn nguyên (đúng thiết kế: agent chỉ xóa khi nhận phiếu) |
| 17:02:58.20 | Bỏ luật tường lửa | — |
| 17:02:59.77 | Agent nhận phiếu bằng access token cũ, xóa kho, gửi ACK, xóa enrollment | **1,57 giây** sau khi nối mạng; các bảng `remote_policy`, `daily_quota_state`, `reward_grants`, `pending_events`, `server_sync_state`, `clock_guard_state` = 0; service `Stopped` |
| 17:02:59.71 (server) | ACK | Phiếu xác nhận, yêu cầu `completed`; hàng hồ sơ và thiết bị thử bị xóa hẳn; chỉ còn tombstone không định danh (`child_id=None`) |

- Cách ly: ảnh chụp số liệu hai hồ sơ khác (policy 8/1, nhiệm vụ 2/0, thiết bị và heartbeat) giống hệt trước và sau.
- Khôi phục: `i4` đưa enrollment và kho chính về (mã băm khớp bản sao lưu; `reward_grants` = 1 còn nguyên), kho rỗng của hồ sơ thử để tại `int06-test-state`. Mở Tray và service; heartbeat hồ sơ chính 17:04:38Z `running`, policy v8.

## Tổng hợp INT-01…07 trên VM Windows 11

| Ca | Kết quả trên VM |
| --- | --- |
| INT-01 ghép đôi | PASS, mã dùng lại trả 409 |
| INT-02 cập nhật policy/cache | PASS, tray áp quota mới ≤ 11,21 giây; cache còn khi dừng agent |
| INT-03 lệnh và không lặp | PASS, ACK 0,17 giây; restart SCM không cộng lặp |
| INT-04 mất mạng/khôi phục | PASS: kết nối lại ≤ 25 giây; thực thi quota/ứng dụng khi offline và outbox 10 sự kiện gửi một lần sau 1,7 giây (mục dưới) |
| INT-05 yêu cầu/báo chặn nhầm | PASS 4/4 quyết định, ACK 0,41 giây |
| INT-06 xóa dữ liệu | PASS (mục trên) |
| INT-07 watchdog | PASS, `Stopped` sau 31,6 giây |

**Kết luận: Done** — chủ dự án duyệt biên bản và xác nhận ngày 12/12/2026.

## INT-04 thực thi luật khi offline trên Windows Service thật — PASS (11/12/2026, 17:24–17:31Z)

- Checkpoint `Before TASK-078 INT-04 offline enforcement 2026-12-12`. Hồ sơ chính, policy ký v8 có hai quy tắc ứng dụng tổng hợp (`game-lab` nhóm games, `study-lab` nhóm study) và quota 33 phút. Usage chỉ tính khi có thao tác, nên trong lượt thử có click định kỳ vào vùng trống desktop VM.
- 17:24:40 ký policy tạm v9 (quota 8 phút, đã dùng 322 giây). Tray áp ngay: còn 00:02:17.

| Mốc (UTC) | Sự kiện | Kết quả |
| --- | --- | --- |
| 17:24:56 | Luật tường lửa guest chặn đi tới `172.30.80.1` | `Test-NetConnection` = False; Tray "Mất kết nối máy chủ • đang dùng policy cache" |
| 17:25 | Mở `game-lab` và `study-lab` dưới `OpenGuardLab` | Cả hai chạy |
| ~17:27 | Hết quota 480 giây | Tray "Thời gian lưu bài còn lại" (ân hạn 60 giây) |
| 17:28:03 | Hết ân hạn (540 giây) | `game-lab` bị đóng, `study-lab` vẫn chạy; Tray "Đã hết hạn mức và thời gian lưu bài." |
| 17:28:26 | Mở lại `game-lab` khi vẫn offline | Bị đóng ngay; thông báo "Ứng dụng game-lab bị chặn… Người đặt luật: Phụ huynh." |
| 17:29:14 | Kiểm tra văn bản | backend unreachable; chỉ `study-lab`; `daily_quota_state` 540 giây `locked=1`; policy cache v9; outbox 10 sự kiện |
| 17:29:56 → 17:29:57.81 | Bỏ luật tường lửa | Outbox về 0 sau **1,7 giây**; vẫn khóa; heartbeat 17:29:57 `running`, 540 giây, policy v9 |

- Server nhận đúng 10 bản ghi thời điểm 17:25:20–17:29:08 (app_start/app_stop và 2 `blocked_app` lúc 17:28:03 và 17:28:26), khớp số sự kiện trong outbox, không trùng.
- 17:31:05 ký v10 khôi phục quota 33 phút (giữ nguyên luật ứng dụng và lọc miền).
