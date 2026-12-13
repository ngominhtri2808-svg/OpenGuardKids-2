# Khoá ngay, tên thiết bị và lịch tuần mẫu trên VM lab (12/12/2026)

Môi trường: VM `OpenGuardKids-Lab`, tài khoản trẻ `OpenGuardLab`, backend `https://172.30.80.1:18444` (lượt `vm-acceptance-20261211-002500`). Chỉ dùng dữ liệu tổng hợp. Không lưu ảnh màn hình; kết quả dưới đây lấy từ log văn bản, lệnh `scripts/lab_parent_ui.py status` và bảng `usage_events` của backend lab.

`scripts/lab_parent_ui.py` gọi đúng các hàm route mà dashboard dùng (khoá/mở khoá, đổi tên, lưu lịch), với phiên phụ huynh của hồ sơ lab. Script chỉ chạy được khi có khoá DPAPI của lượt lab.

## Gói cài

| Gói | SHA-256 |
| --- | --- |
| Cập nhật cho VM đã ghép đôi: `dist/vm-acceptance-20261211-002500/manual-lock-ui/OpenGuardKids-Prepared-VM-Setup.exe` | `BB017D49770E603ADDE34D7A041ED640B4EFF8AE4830587730FF06B17E6F0F9B` |
| Cài sạch TASK-084: `dist/OpenGuardKids-Agent-Lab-Setup.exe` | `44961D509CD98EACBCAF968352A9E1B7BC5E794EDB2F70A275672BED373EF8E0` |

Bản cài sạch cũ (`69F4BEB4…`) được cất ở `dist/task084-before-20261212/`.

Checkpoint VM trước khi cài: `Before manual-lock-ui upgrade 2026-12-12`; trước lần cài Tray kiểu Gia đình: `Before family-tray upgrade 2026-12-12`. Mã băm ở trên là bản cuối, đã có Tray mới (cài lần ba trong VM: setup exit 0, service chạy, Tray hiện màu Gia đình).

## Kết quả

| Bước | Kết quả | Ghi chú |
| --- | --- | --- |
| Cài bản cập nhật, giữ ghép đôi | PASS | Kiểm mã băm đạt, setup exit 0, service chạy, `Manual lock code present: True`. Cài lần hai sau khi sửa Tray, cũng đạt. |
| Khoá ngay | PASS | Lệnh `lock` chuyển từ pending sang applied trong khoảng 12 giây. |
| Trò chơi bị chặn, ứng dụng học vẫn chạy | PASS | `game-lab.exe` bị đóng kèm thông báo “Bố mẹ đã khoá trò chơi…”; `study-lab.exe` vẫn mở. Backend nhận `blocked_app` lúc 20:08:40 UTC. |
| Giữ khoá sau khi khởi động lại service | PASS | `Restart-Service` rồi mở `game-lab.exe` → bị chặn lại (`blocked_app` lúc 20:09:33 UTC). |
| Mở khoá | PASS | Lệnh `unlock` đạt applied; `game-lab.exe` chạy lại bình thường. |
| Đổi tên thiết bị | PASS | Tên mới là `Máy học của bé`, đọc lại được từ backend. |
| Lịch tuần mẫu “Sau giờ học” | PASS | Policy lên v11 (28 giờ/tuần), heartbeat của agent báo `policy_v=11`. Khôi phục lịch cũ: policy v12 (168 giờ/tuần), agent đã tải. |
| Lịch mẫu chặn ngoài giờ | PASS | Thử lúc 15:17 ngày 12/12 (lịch cho phép 17–21 giờ, policy v13): `game-lab.exe` bị đóng, thông báo ghi “Đã ngoài khung giờ được phép dùng trò chơi.” Sau đó trả lịch cũ, policy v14. |
| Chữ khoá trên Tray | PASS sau khi sửa | Lần đầu câu bị cắt hai đầu. Đã thêm `wraplength=370` trong `app/tray_agent.py`; sau khi cài lại, câu hiện đủ trên hai dòng. |

Trạng thái khi kết thúc (12/12, 15:38): đã mở khoá, lịch cũ đã khôi phục (policy v14), tên thiết bị là `Máy học của bé`.

## Chưa chạy

- Khởi động lại toàn bộ VM khi đang khoá, **bản cũ: FAIL** (15:30 ngày 12/12). Sau khi đăng nhập, Tray không tự mở và service phải chạy tay; `game-lab.exe` chạy được dù lệnh khoá còn hiệu lực.
- Bản `service-autostart` (SHA-256 `F4A3CC63E95782C716368DFDAB6DFBA086006F68E9A2D484D95752B1B08D17AD`, checkpoint `Before service-autostart upgrade 2026-12-12`): đã cài, setup exit 0, service `Automatic`, tác vụ `OpenGuard Kids Tray` `Ready`. Kiểm lại sau khởi động: **PASS** (15:32–15:37 ngày 12/12). VM khởi động lại khi đang khoá và chờ hơn 2 phút ở màn hình đăng nhập. Chủ dự án đăng nhập `OpenGuardLab`, không mở Tray hay chạy service; Tray và service tự chạy, heartbeat đầu lúc 15:35:23, Tray báo đang khoá. Mở `game-lab.exe` → bị đóng với lý do “Bố mẹ đã khoá trò chơi…”. Sau đó mở khoá.
- Chưa thử bấm Khoá ngay từ trình duyệt; bước này nằm ở mục 15 của [phiếu TASK-084](TASK-084-independent-run.md).

## Mã phụ huynh khi "Thoát agent" (12/12, 15:54–15:58)

Bản `exit-code`, SHA-256 `627CCA6CF7E70A69B33D419BC5B7A1C1AB0C672E6D5FB147B4F8FE90FBFCB87B`, checkpoint `Before exit-code upgrade 2026-12-12`. Mã thử ngẫu nhiên, đã xoá sau khi thử.

- PASS — cài bản mới: setup exit 0, service `Automatic`/`Running`, tác vụ mở Tray `Running`, agent gọi `GET /device/exit-code` 200.
- PASS — chọn "Thoát agent" hiện hộp "Cần mã của bố mẹ để thoát"; nhập sai báo "Mã chưa đúng. Còn 4 lần thử." và Tray vẫn chạy.
- PASS — nhập đúng: Tray thoát, sau khoảng 50 giây service ở trạng thái `Stopped` (F5-15 giữ nguyên).
- Khoá 5 phút sau 5 lần sai, kiểm khi mất mạng: chỉ kiểm bằng `scripts/verify_exit_code.py` (PASS), NOT RUN trên VM.
- Giới hạn: tắt tiến trình Tray bằng Task Manager không cần mã.

## Tray bị abort khi bấm biểu tượng (12/12, 15:59–16:18)

- FAIL bản `exit-code` — chủ dự án chọn "Thoát agent" (chưa đặt mã, được thoát ngay); Windows ghi `pythonw.exe` abort `0xC0000409` lúc 15:59:01. Tái hiện bằng bản rút gọn: hàm cửa sổ biểu tượng gọi tkinter khi Tk đang nhả GIL → `PyEval_RestoreThread` fatal. Mọi cú bấm biểu tượng đều có thể gặp. Đọc mã thấy thêm: menu biểu tượng mở làm vòng heartbeat dừng.
- Sửa: cửa sổ biểu tượng chạy ở luồng riêng, chỉ xếp lệnh cho vòng Tk. `scripts/verify_tray_icon_thread.py` PASS (400 cú bấm, menu mở 3 giây, thoát sạch, chạy hai lượt).
- PASS trên VM, bản `tray-thread` SHA-256 `83B2C9FAB80562B78FFF732C559892270292C15CCCC6D31BCBEEDB2E8F43C73A`, checkpoint `Before tray-thread upgrade 2026-12-12`: bấm biểu tượng nhiều lần không sập; menu mở hơn 70 giây, agent vẫn gửi yêu cầu và heartbeat 16:17:28.
- Nút "Khoá ngay", đặt mã thoát và thông báo trên Chrome thật: NOT RUN. Tài khoản chủ dự án đăng nhập không sở hữu thiết bị trong VM.

## Ghép lại VM với tài khoản của chủ dự án (12/12, 17:46–17:55)

Checkpoint `Before re-pair to owner account 2026-12-12`. Thông tin ghép và kho cục bộ cũ được chuyển vào `%ProgramData%\OpenGuardKids\previous-enrollment-20261212`, không xoá.

- PASS — chủ dự án tự lấy và nhập mã ghép; thiết bị `e36d3f38` thuộc hồ sơ trẻ `7fd61ef0`, service và Tray `Running`.
- PASS — chủ dự án lưu hạn mức trên dashboard Chrome lúc 17:53:13; Tray hiện "Thời gian còn lại: 03:59:32", heartbeat báo policy v1.
- FAIL (đọc mã) — hồ sơ chưa xếp ứng dụng nào vào nhóm Trò chơi thì khoá không chặn gì, nhưng dashboard vẫn ghi "Trò chơi đang bị khoá". Đã sửa: thẻ trẻ và câu trả lời của lệnh khoá cảnh báo, kèm liên kết chọn trò chơi. `scripts/verify_manual_lock.py` PASS; chưa nhìn thấy cảnh báo trên Chrome thật.
- PASS — chủ dự án xếp `game-lab` vào Trò chơi (policy v2) và bấm Khoá ngay trên Chrome thật: lệnh tạo 18:01:04,94, agent ACK `applied` 18:01:05,18 (0,25 giây, dưới ngưỡng 5 giây). Chưa đo thời gian đóng một trò chơi đang mở sẵn lúc bấm khoá.
- PASS — mở `game-lab.exe` khi đang khoá: cửa sổ bị đóng trong vài giây, Tray báo "Bố mẹ đã khoá trò chơi".
- PASS — mã thoát đặt từ Chrome thật: Tray hỏi "Cần mã của bố mẹ để thoát"; chọn "Ở lại" thì agent chạy tiếp. Không biết và không nhập mã của chủ dự án.
- Mở khoá từ Chrome: NOT RUN.
- Thông báo trên Chrome: CHƯA CHẠY. Máy chủ không nhận `GET /parent/pending-summary` nào, tức quyền thông báo chưa được cấp hoặc nút chưa bật. Nút trước đây im lặng khi hộp hỏi quyền bị bỏ qua; `static/js/notify.js` nay ghi "Chưa được phép báo — bấm lại".
- Nút thông báo nay có dòng trạng thái ngay bên dưới (đã bật / đang tắt / đang chờ / bị chặn), do chủ dự án báo bấm xong không biết đã mở chưa. `static/js/notify.js`, `static/css/family.css` (bản `20261212h`). PASS trên dashboard demo với quyền giả lập; NOT RUN trên Chrome thật.
- 18:08–18:12 — chủ dự án báo nút ghi "Đang báo yêu cầu mới"; máy chủ nhận `GET /parent/pending-summary` mỗi phút. Yêu cầu thêm 15 phút gửi từ Tray đã tới máy chủ (`unlock_request`) và dashboard đã hỏi lại sau đó. Thông báo có hiện trên màn hình hay không: chờ chủ dự án xác nhận.
- Mở khoá từ Chrome: chưa có kết quả. Chủ dự án báo đã bấm nhưng máy chủ không nhận lệnh `unlock` nào, VM vẫn khoá. Trên dashboard demo, nút Mở khoá gửi lệnh bình thường.
- PASS — Mở khoá từ Chrome thật (sau khi tải lại trang): lệnh tạo 18:15:27,28, agent ACK `applied` 18:15:27,45 (0,17 giây). `game-lab.exe` mở lại và chạy quá 12 giây không bị đóng.
- Thông báo trình duyệt: chủ dự án báo "có thấy", nhưng lúc đó bảng thông báo đang mở là của VM, không phải máy host. Chưa ghi PASS cho tới khi xác nhận thông báo Chrome trên máy host.
- PASS — chủ dự án xác nhận thấy thông báo của Google Chrome trên máy host cho yêu cầu xin thêm 15 phút (quan sát của chủ dự án).
- PASS — Khoá ngay khi `game-lab` đang mở: lệnh tạo 18:17:49,52 (giờ máy chủ), ACK 18:17:49,97, sự kiện `blocked_app` 18:17:50,85 (giờ VM), tức khoảng 1,33 giây, dưới ngưỡng 5 giây. Đồng bộ giờ Hyper-V đang bật; chưa đo sai lệch đồng hồ giữa hai máy. Một lượt đo.

> Dọn file 13/12/2026: các gói cài cũ nhắc trong tài liệu này đã xoá khỏi `dist/`. SHA-256 được giữ để đối chiếu.
