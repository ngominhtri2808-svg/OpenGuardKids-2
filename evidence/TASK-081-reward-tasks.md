# Biên bản xác minh TASK-081 — Nhiệm vụ và thưởng giờ

- Ngày: 2026-12-06 (Asia/Saigon).
- Môi trường: Windows, Python 3.14 trong virtualenv `G:\open\.venv`; SQLite tạm.
- Người triển khai/kiểm tra tự động: Codex.
- Trạng thái: Done (11/12/2026, chủ dự án xác nhận) — xem mục "Nghiệm thu trên VM Windows 11" bên dưới.

## Kết quả tự động

`scripts/verify_task081_reward_tasks.py` chạy PASS:

```text
Parent creates a scoped, encrypted task with a fixed 15-minute reward: PASS
Unsubmitted task and foreign parent approval are rejected: PASS
Child submission, one parent approval, and idempotent retries: PASS
Local credit adds exactly 900 seconds; reload, child and day isolation: PASS
Conflicting replay rejected and child deletion removes local reward: PASS
Server child deletion removes reward task: PASS
TASK-081 reward-task verification: PASS (temporary databases removed; no real child data)
```

TASK-071, TASK-072 và TASK-043 chạy lại PASS sau thay đổi. Ca TASK-081 cũng đặt quota logic vào trạng thái khóa trước khi duyệt, sau đó xác nhận grant 15 phút mở lại quota logic mà không ghi hai lần. FastAPI OpenAPI có bốn đường dẫn `reward-tasks`; template phụ huynh nạp được. Các phép này dùng dữ liệu giả trong database tạm, không chứng minh đã cộng giờ trên Windows thật.

## Bài lab còn chờ

1. Phụ huynh vào `/parent/dashboard` → **Nhiệm vụ và thưởng giờ**, tạo nhiệm vụ thử 15 phút, ghi mã nhiệm vụ trong trang.
2. Trên agent lab đã ghép đôi đúng hồ sơ, chạy `python -m app.policy_lab_agent --enroll --submit-task TASK_ID` với mã ghép đôi mới nhập vào prompt ẩn; hoặc dùng credential lab đã cấp qua biến môi trường, không đưa token vào chat. Xác nhận nhiệm vụ chuyển sang chờ duyệt.
3. Phụ huynh duyệt một lần. Agent in `Applied one-time task reward: 15 minutes (lab quota cache only).`; lần polling kế tiếp không in lại dòng này. Tải lại portal vẫn thấy `Đã duyệt`.
4. Dùng nhiệm vụ thử thứ hai và chọn từ chối; xác nhận không có grant. Nếu agent không hoạt động hoặc token hết hạn, ghi lỗi cụ thể và kiểm tra lại.

Giới hạn: bộ đếm thưởng cục bộ chưa được nối với Windows usage sampler; kết quả tự động hiện chỉ bảo đảm mức quota logic tăng 900 giây đúng một lần.

## Nối vào Windows Service ngày 11/12/2026 — PASS ở lớp runtime

Trước lượt này chỉ `policy_lab_agent` đọc nhiệm vụ đã duyệt; `AgentRuntime` của Windows Service chưa cộng thưởng. Đã bổ sung:

- `AgentRuntime._sync_reward_tasks` chạy cuối mỗi `sync_once`, đọc `/device/reward-tasks`, kiểm phạm vi trẻ, cộng mỗi nhiệm vụ `approved` đúng một lần vào ngày cục bộ đầu tiên thấy nó (`reuse_recorded_day=True` để lần giao lại qua nửa đêm không lỗi). Quota service dùng `reward_seconds` sẵn có.
- IPC Tray: `reward_tasks` chỉ trả `id`, `title`, `status`, `reward_minutes`; `submit_reward_task` chỉ nhận UUID.
- Tray managed có nút **Con đã làm xong nhiệm vụ**: báo nhiệm vụ `assigned` cũ nhất; phụ huynh vẫn phải duyệt.

```text
Service sync credits only the approved task, 900 seconds: PASS
Repeat sync and service restart do not credit the task again: PASS
Other-child and malformed rows are rejected without credit: PASS
Tray IPC lists minimal task fields and submits only a UUID task ID: PASS
TASK-081 managed reward verification: PASS (temporary database removed; synthetic tasks only)
```

Hồi quy PASS: `verify_managed_agent`, TASK-026, 029, 047, 077, 078 loopback, 081. Gói `dist/OpenGuardKids-Agent-Lab-Setup.exe` build lại, SHA-256 `A0E2962A8FBBB373C8ADD81801DDA5567ACD12D47E2894AC4F9432ACB54C625F`; ZIP `CAB01D0F705A27B26098000D851574D2A2752A096914E6A78CABCD0767CDDA08`.

NOT RUN: bấm nút Tray và thấy quota tăng 15 phút trong VM. Cần cài gói mới vào VM.

## Nghiệm thu trên VM Windows 11 ngày 11/12/2026 — PASS

- Môi trường: VM `OpenGuardKids-Lab` (Windows 11, tài khoản chuẩn `OpenGuardLab`), backend lab `vm-acceptance-20261211-002500` tại `https://172.30.80.1:18444`. Người kiểm tra: Claude Code (Computer Use trên cửa sổ VM, PowerShell Administrator do chủ dự án mở bằng UAC).
- Nâng cấp: dừng service, chạy `task081-reward-sync\OpenGuardKids-Prepared-VM-Setup.exe` (SHA-256 `8A56EC40…1FB8E` khớp), exit 0, giữ ghép đôi; mở Tray dưới `OpenGuardLab`, service `Running` dưới `LocalSystem`. Heartbeat đầu tiên sau nâng cấp: `running`, policy v7, 2040 giây (đã hết quota 1980 + 60 giây ân hạn).
- Phía phụ huynh dùng `scripts/lab_reward_task.py` trên host: gọi đúng lớp dịch vụ `create_reward_task`/`decide_reward_task` mà route portal dùng, với khóa DPAPI của hồ sơ. Không nhập mật khẩu vào form nào. Trang portal trên trình duyệt không được thao tác trong lượt này.

| Bước | Kết quả |
| --- | --- |
| Tạo nhiệm vụ 15 phút `3596002f…` | `assigned` |
| Tray đang báo "Đã hết hạn mức và thời gian lưu bài", bấm **Con đã làm xong nhiệm vụ** | Tray: "Đã báo xong … Chờ phụ huynh duyệt 15 phút thưởng."; server `submitted` |
| Duyệt lúc 16:26:15Z | Agent ghi grant 16:26:17Z (2 giây); `reward_grants` = 1 bản ghi, 900 giây |
| Tray sau đồng bộ | Từ hết hạn mức sang còn 00:13:13, giảm đều (00:12:43 sau 30 giây). Heartbeat 16:26:48Z: dùng 2071 giây → giới hạn 2880 = 1980 + 900, đúng một lần |
| Khởi động lại service (SCM) lúc 16:42:29Z | `reward_grants` vẫn 1, không cộng lặp |
| Hết hạn mức lại | Heartbeat 2940 giây = 2880 + 60 giây ân hạn, Tray báo hết hạn mức |
| Ca từ chối: nhiệm vụ 10 phút `d5b12d8b…`, Tray báo xong, phụ huynh từ chối 16:48:46Z | Sau hơn một chu kỳ đồng bộ, `reward_grants` vẫn 1; Tray vẫn hết hạn mức |

Kết luận: tiêu chí "hoàn thành nhiệm vụ hợp lệ, cộng đúng số phút một lần" đạt trên Windows Service thật, kể cả sau restart và ca từ chối. Lưu ý P2: dòng trạng thái nhiệm vụ trên Tray giữ chữ "Chờ phụ huynh duyệt" sau khi đã duyệt/từ chối; quota hiển thị đúng. Chủ dự án rà soát và xác nhận **Done** ngày 11/12/2026.

## Sửa P2: Tray hiện kết quả quyết định (12/12/2026) — PASS trên VM

- Lỗi: sau khi phụ huynh duyệt/từ chối, Tray vẫn ghi "Chờ phụ huynh duyệt".
- Sửa: service giữ trạng thái nhiệm vụ của lần đồng bộ gần nhất; nhiệm vụ chỉ được báo `approved` sau khi grant đã ghi vào kho cục bộ. Thao tác IPC chỉ đọc `reward_task_status` (chỉ nhận UUID) trả trạng thái đó, không gọi thêm server. Tray hỏi mỗi 5 giây khi có nhiệm vụ đã báo xong và thay dòng trạng thái bằng kết quả. Thay đổi: `app/agent_runtime.py`, `app/tray_agent.py`; verifier `scripts/verify_task081_managed_reward.py` thêm 2 nhóm kiểm tra (PASS). Hồi quy 026, 029, managed agent, 078 loopback, 047 NT6, 054, 075 PASS.
- Gói `dist/vm-acceptance-20261211-002500/task081-tray-status` (SHA-256 `73B6A45AF519478921320ED2A6314693F5755F16C8A335454468948638665288`), `verify_prepared_setup.py` PASS; checkpoint `Before task081-tray-status upgrade 2026-12-12`; cài trong VM exit 0, giữ ghép đôi. Bộ cài sạch build lại `69F4BEB44AD56D86B9F89B8A2AF12BE0FAB34A35B1AAC9D4720052826E1787DC`.
- VM: nhiệm vụ 5 phút `38760d7a…` báo xong → duyệt 17:48:57Z → grant 300 giây ghi 17:49:01Z, Tray đổi thành "Phụ huynh đã duyệt “Tap ve 5 phut (lab)”. Đã cộng 5 phút thưởng." trong vòng 10 giây, thời gian còn lại 00:19:25 → 00:24:11. Nhiệm vụ `2e35d152…` báo xong → từ chối 17:49:24Z → Tray "Phụ huynh chưa đồng ý nhiệm vụ “Tuoi cay (lab, tu choi)”. Không cộng thêm thời gian."; không có grant mới (`reward_grants` = 2: 900 giây cũ và 300 giây mới).

> Dọn file 13/12/2026: các gói cài cũ nhắc trong tài liệu này đã xoá khỏi `dist/`. SHA-256 được giữ để đối chiếu.
