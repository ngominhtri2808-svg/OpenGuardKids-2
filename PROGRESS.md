# Tiến độ OpenGuard Kids

Cập nhật ngày 13/12/2026. Checklist có 83 Done và 1 In Progress (084). TASK-051, 054, 081 Done ngày 11/12/2026; TASK-078 Done ngày 12/12/2026 (chủ dự án xác nhận).

## Windows x64 Alpha — 13/12/2026

- **PASS build và xác minh artifact.** Bộ cài và ZIP trong `dist/release-x64` mang CPython 3.14.10, Tcl/Tk 9, VC runtime và wheel native x64. EXE SHA-256 `970A16874C19A1ED97BADFC4618A3250DA41B542641B6A981AE8B869ED746039`. Smoke test nạp Python/Tcl/SQLite/OpenSSL/pywin32 từ payload, kiểm hình thức PE và đối chiếu resource với ZIP.
- **Tích hợp.** Quy trình standalone mới có UAC, kiểm TLS/pin trước khi ghi cấu hình, SCM tự động, tray limited, shortcut, cập nhật bản standalone và gỡ. IPC tray dùng kết nối trực tiếp và từ chối redirect. DNS bản x64 chỉ bật khi trẻ là phiên Windows duy nhất. Setup lab cũ vẫn có quy trình riêng.
- **Hồi quy 81 PASS, 0 FAIL, 3 NOT RUN.** PASS lint, type check builder và pip-audit cho 26 gói Python đã ghim. Thêm CI Windows x64, NOT RUN trên GitHub. EXE unsigned. Chưa có chứng thư production hoặc endpoint production được giao để xác minh. [Biên bản x64](evidence/windows-x64-release-20261213.md)
- **BLOCKED cài sạch x64.** Đã chuyển EXE đã xác minh và trust công khai tới `C:\Users\Public\Documents\OpenGuardKids-LabSetup\2d66f189`. VM hiện ở bản cũ đã ghép. Có checkpoint “Windows 11 moi cai”. Lượt mới cần phiên Administrator trong VM sạch và biên bản độc lập. Windows 10, máy vật lý và TASK-084 còn mở.
- **Bàn giao.** [Build](BUILD_GUIDE.md), [cài/gỡ](INSTALLATION_GUIDE.md), [tương thích](WINDOWS_COMPATIBILITY_REPORT.md), [ma trận](WINDOWS_TEST_MATRIX.md), [bảo mật](SECURITY_AUDIT_REPORT.md) và [checklist phát hành](RELEASE_CHECKLIST.md).

## Đối chiếu đề bài gốc ngày 12/12/2026

- **F3 (đã bổ sung phần tên miền 12/12, xem Trạng thái hiện tại):** Lúc rà soát, báo cáo top 10 tên miền chỉ đọc sự kiện `domain_query`, trong khi Windows Agent tích hợp chỉ ghi `blocked_domain`. Verifier TASK-066 nạp sự kiện tổng hợp trực tiếp vào DB. Báo cáo ứng dụng và App Controller chỉ xét ứng dụng trong `LabApps`. Xem `app/agent_runtime.py`, `app/services/usage_reports.py` và `scripts/verify_task066_top_domains.py`.
- **Nhật ký cho trẻ (F4/NT5, đã bổ sung 12/12):** Lúc rà soát, trang chỉ hiện quota, lịch, danh sách ứng dụng và tên miền. Thao tác khóa/mở khóa trò chơi đã ghi nhật ký phụ huynh nhưng chưa xuất hiện ở trang trẻ. Bảng dữ liệu `PRIVACY.md` cũng chưa mô tả `device_labels`. Xem `app/routes/child_view.py` và `app/routes/parent_audit.py`.
- **Phạm vi F1/F2 bản cá nhân:** Windows 11 lab chặn ứng dụng theo chính sách và dùng khóa trò chơi thay khóa phiên Windows theo quyết định đã duyệt. Windows 10 x64 vẫn NOT RUN so với đề gốc. D1 dùng kịch bản thay thế đã duyệt. Mốc lịch ≤5 giây, lùi đồng hồ 3 giờ và NT6 có bằng chứng logic/mô phỏng. VM đã xác nhận chặn game ngoài lịch, chưa đo đúng lúc chuyển ô lịch. Xem `evidence/TASK-077-time-demo-acceptance.md`.
- **F4, độ trễ:** TASK-078 ghi PASS cho quota mới (≤11,21 giây) và ACK cộng giờ (0,17 giây). Lượt khóa ngay trên VM ngày 12/12 ghi khoảng 12 giây; đo lại 13/12: trò chơi đóng sau 1,0–2,1 giây, đạt ngưỡng 5 giây. Luồng từ dashboard thật trên Chrome bị BLOCKED trong lượt đã lưu vì tài khoản thử không sở hữu thiết bị VM. Kiểm thử điện thoại đã có cho bố cục demo, cần bằng chứng riêng cho dashboard thật qua HTTPS. Xem `evidence/TASK-078-integration-acceptance.md` và `evidence/manual-lock-ui-vm.md`.
- **TASK-084 In Progress:** Thiếu người chạy độc lập và biên bản cài sạch–dùng–gỡ. Bộ cài đã đóng gói lại từ mã tối 12/12. Phiếu chạy đã sửa ngưỡng theo đề gốc (quota 60 giây, khóa ngay 5 giây). Mục cuối checklist vẫn mang kết luận mẫu, chưa có ký xác nhận bàn giao.
- **Xác minh lượt rà soát:** Đã đọc tài liệu gốc, đối chiếu mã và biên bản, kiểm hash bộ cài và đối chiếu bốn tệp nguồn trong ZIP. NOT RUN kiểm thử mới trên VM. Hai verifier còn NOT RUN trong hồi quy ghi nhận là `031_service_store` và `032_http_csrf`. Bước tiếp theo là nối nguồn dữ liệu báo cáo thật, hoàn thiện lịch sử cho trẻ và xác minh lại độ trễ trước lượt TASK-084.

## Trạng thái hiện tại

- **Trang "Cài lên máy của con" (13/12): mã xong, HTTPS với DB tạm PASS, demo PASS, tải từ backend 18444 PASS. Trang phụ huynh sau đăng nhập trên 18444 và cài trong VM: NOT RUN.**
  - Trang phụ huynh có từng bước, mã chứng chỉ, mã ghép. Trang công khai `/install` tải ZIP ba file, không có khoá riêng, không cần đăng nhập trên máy của trẻ. Bộ cài EXE không đổi, vẫn chỉ chạy trong VM Hyper-V.
  - File: `app/routes/install_guide.py`, `app/services/installer_download.py`, `templates/parent_install.html`, `templates/install_download.html`, `static/js/pairing.js` (tách từ `dashboard.js`), `scripts/run_https.py`. Bài kiểm mới `scripts/verify_install_guide.py`; 12 bài liên quan và `verify_parent_navigation.py` PASS. Chưa chạy lại toàn bộ hồi quy.
  - Backend 18444 khởi động lại lúc 13:06 ngày 13/12: `/install` 200, ZIP đúng mã băm bộ cài, đúng chứng chỉ và khoá công khai; VM tự kết nối lại, WebSocket mở. Bản sao DB: `data/vm-acceptance-20261211-002500/backup-before-install-page/`. Tiếp theo: thử tải và cài từ trang này trong VM trước khi giao TASK-084. Bản trước khi sửa: `.backup/install-page-20261213/`.

- **Nâng cấp toàn bộ UI/UX (13/12): mã xong. Hồi quy 81 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`). Backend thật với DB tạm 60/60 PASS. Đã nâng cấp VM 12:43 và 12:51, Tray mới và chặn trò chơi PASS. Điện thoại thật NOT RUN.** Gói VM mới nhất `ui-tray-fixes` `A54A0E1871BD8E9E70E3E3CD0968D1520C0E04277AEA8E9C5F0CE9FD67431E02`, checkpoint `Before ui-tray-fixes upgrade 2026-12-13`. Bộ cài sạch chưa làm lại. Ba lỗi hiển thị của Tray (biểu tượng thanh tác vụ, tên thông báo, cửa sổ báo cáo) đã sửa, kiểm trên VM PASS. `family.css`, `app.css`, `family.js`, `child-switch.js` đã thay bằng `tokens.css`, `parent.css`, `child.css`, `ui.js`, `shell.js`, `dashboard.js`. Bản trước khi sửa: `.backup/ui-redesign-before-20261213/`. Chi tiết: `UI_UX_REDESIGN_REPORT.md`.

- **Bốn chỉnh sửa giao diện điện thoại (13/12): demo PASS; backend thật, điện thoại thật NOT RUN.** Lịch gọn hơn, nút Lưu luôn thấy, nút duyệt ngắn, báo chưa lưu ở Ứng dụng và Trang web. Hồi quy gộp 78 PASS, 1 FAIL (`054_dns_answers`, lỗi mở cổng trên host, chạy lại PASS 3/3), 3 NOT RUN. Backend 18444 chưa khởi động lại. Chi tiết: `evidence/ui-10-items-20261212.md`. Bản trước khi sửa: `.backup/ui-4-items-20261213/`.

- **Sáu cải tiến giao diện (13/12): demo và DB tạm PASS; backend thật, điện thoại thật NOT RUN.** Báo chưa lưu, màu nút, thông báo nổi, trang Yêu cầu chung, đổi bé tại trang, dải đầu trang. Hồi quy 79 PASS, 0 FAIL, 3 NOT RUN. Trang Yêu cầu chung và ô đổi bé cần khởi động lại backend 18444. Chi tiết: `evidence/ui-10-items-20261212.md`. Bản trước khi sửa: `.backup/ui-6-items-20261213/`.

- **Điều hướng dưới đáy và chọn giờ từ – đến trên điện thoại (12/12): demo PASS, điện thoại thật và backend thật NOT RUN.** Hồi quy 79 PASS, 0 FAIL, 3 NOT RUN. File và chi tiết: `evidence/ui-10-items-20261212.md`. Bản trước khi sửa: `.backup/ui-bottom-nav-20261212/`.

- **Cải tiến giao diện 10 mục (12/12, tối): mã xong, demo PASS. VM và backend thật NOT RUN.** Lịch tuần đổi màu, duyệt nhanh trên dashboard, menu điện thoại, trang web dạng danh sách, Tray mới. File, kết quả: `evidence/ui-10-items-20261212.md`. Bản trước khi sửa: `.backup/ui-before-10-items-20261212/`.
  - `verify_task078_loopback`: đã sửa, PASS 3/3 lượt. Lỗi do bài kiểm: agent gửi một lô mỗi 5 giây, `quota_warning` phát sinh sau khi chốt lô đi ở lô kế tiếp. Bài kiểm nay xác nhận cả lô đó tới server. Không đổi mã agent. 7 bài liên quan PASS.
  - Đã đóng gói cùng bản `assignment-gaps`; Tray mới chạy trên VM, backend 18444 đã khởi động lại. Khung duyệt nhanh trên backend thật: NOT RUN.

- **Bổ sung phần thiếu so với đề gốc (12/12, 20:35): đã đóng gói, nâng cấp VM và khởi động lại backend 18444 bằng mã mới. Hồi quy mã cuối (13/12): 81 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`) trong 83 bài. VM: ca 1–7 và duyệt báo chặn nhầm PASS.**
  - Chặn và thống kê mọi ứng dụng của trẻ; lọc theo nhóm 6–11 tuổi; trang trường học/cứu hộ luôn mở; ngân sách nhóm; ba loại sự kiện thời gian; nhật ký đủ loại; nút báo cáo trên Tray. Thêm sau đó: cửa sổ giải thích khi chặn và nút Gỡ máy (`scripts/verify_block_window_unpair.py` PASS); máy ghép sau nhận lệnh khoá và duyệt báo chặn nhầm mở luôn trang (`scripts/verify_parent_followups.py` PASS). Danh sách file, giới hạn và mười ca VM: `evidence/assignment-gaps-20261212.md`.
  - VM đang chạy bộ cài sạch bên dưới. Gói cập nhật đã cài trước đó: `dns-shutdown` `9D707554A4037E48A0E78D1EFC84216D2CE6E7D92B424EFB5B2439BF6A91FF84`. Bộ cài sạch `25ED1481E3F3CD45A1BEBFBDE63CC57E054AEB44CAA88D32B2159498D94022BD`: hỏi bằng tiếng Việt, tự tìm file, cho nhập lại; đã gỡ và cài sạch trên VM 13/12, PASS; thiết bị hiện tại là `a6299567`. Còn TASK-084 do người độc lập chạy.
  - Sửa thêm khi chạy VM: Tray không còn tự thoát khi thanh tác vụ bận chốc lát; cửa sổ nhắc giờ ghi đúng "sắp hết giờ". File: `app/tray_agent.py`, `app/agent_runtime.py`.
  - Khởi động lại VM (13/12, 02:28): service, Tray, khoá, lọc web tự trở lại và DNS gốc có sẵn trước khi đăng nhập: PASS. Khoá ngay đến lúc trò chơi đóng: 1,0–2,1 giây, PASS.
  - Backend 18444 tự chạy khi chủ dự án đăng nhập Windows (`scripts/lab_backend_autostart.ps1`, chế độ `Status`/`Stop`/`Remove`). Khởi động lại máy host: NOT RUN.
  - NOT RUN trên VM: gỡ máy rồi ghép lại (cần chủ dự án nhập mã); ghép thêm máy khi đang khoá (cần máy thứ hai).
  - Việc tiếp theo: ca gỡ máy cùng chủ dự án, rồi giao TASK-084 cho người chạy độc lập.
- **DNS lọc web tự bật và tự trả (12/12, 18:45–19:04): PASS trên VM.**
  - Bật sau khoảng 3–5 giây khi Tray hoạt động; trả DNS cũ khi dừng service và khi gỡ, kể cả service đã chết. Service bị kill tự chạy lại trong 6/32/61 giây. File: `app/dns_switch.py`, `app/windows_service.py`, `scripts/lab_dns.ps1`, `scripts/install_agent.ps1`, `scripts/uninstall_agent.ps1`, `scripts/verify_dns_switch.py`.
  - Gói của lượt này: `dns-auto` `CBEBA642041B149AE65E7571633F6BC7FF71CE29E38C34890267C5E923ED3A29`.
  - Ca khởi động lại máy: đã chạy 13/12, xem mục `assignment-gaps` ở trên.

- **Báo cáo tên miền thật và lịch sử khoá cho trẻ (12/12, 18:25–18:45): PASS.**
  - Agent gửi `domain_query`: một miền mỗi 5 phút, chỉ khi trẻ đang dùng máy; không ghi miền trường học/cứu hộ. Trang của trẻ hiện các lần khoá/mở khoá.
  - File: `app/dns_filter.py`, `app/agent_runtime.py`, `app/routes/child_view.py`, `app/services/pairing_codes.py` (đồng ý `device-pairing-v2`), `app/tray_agent.py`, `scripts/verify_domain_visits.py`, `scripts/lab_parent_ui.py` (lệnh `domains`), `PRIVACY.md`.
  - Hồi quy 76 PASS, 0 FAIL, 2 NOT RUN. PASS trên VM; bằng chứng `evidence/TASK-066-top-domains.md`.
  - Gói: VM `domain-visits` `1409A216…8163` (đã cài), cài sạch `559C237F…064F`. Bộ cài sạch mới chưa cài thử trên VM.
  - Giới hạn lúc đó: bộ cài không tự chuyển DNS (đã sửa ở bản `dns-auto`).

- **Ghép lại VM với tài khoản chủ dự án (12/12, 17:46–17:55): PASS.** Thiết bị `e36d3f38`, hồ sơ trẻ `7fd61ef0`; hạn mức từ Chrome đã tới Tray. Dữ liệu ghép cũ giữ trong `previous-enrollment-20261212`.
  - Đã sửa: dashboard cảnh báo khi chưa có ứng dụng nào thuộc nhóm Trò chơi, vì khi đó khoá không chặn gì. File: `app/routes/parent_policies.py`, `templates/parent_dashboard_real.html`, `app/dashboard_demo.py`, `scripts/verify_manual_lock.py`. Bốn verifier liên quan PASS; hồi quy toàn bộ lúc 18:25: 75 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`).
  - PASS trên Chrome thật (18:01): Khoá ngay ACK sau 0,25 giây, `game-lab` bị đóng, mã thoát được hỏi trong Tray. Mở khoá PASS (18:15, ACK 0,17 giây, `game-lab` chạy lại). Thông báo Chrome trên máy host PASS (chủ dự án xác nhận). Trò chơi đang mở bị đóng khoảng 1,33 giây sau khi bấm khoá (một lượt, ngưỡng 5 giây): PASS. `static/js/notify.js` báo rõ khi chưa được cấp quyền.

- **Kiểm tiếp trên VM (12/12, 15:16–15:21).**
  - Backend 18444 dừng lúc 03:50 do máy host tắt bình thường, không phải lỗi; đã chạy lại, `/health` 200, agent tự kết nối lại.
  - PASS: lịch mẫu chặn `game-lab` ngoài giờ với đúng lý do. Đã trả lịch cũ (policy v14).
  - FAIL với bản cũ: sau khi khởi động lại VM, Tray và service không tự chạy nên `game-lab` mở được dù đang khoá.
- **Service tự khởi động cùng Windows (12/12, chủ dự án chọn).**
  - Service `Automatic`. Trước khi trẻ đăng nhập hoặc sau khi trẻ đăng xuất, service chỉ chờ, không tính giờ và không chặn. Trẻ đã đăng nhập mà thiếu Tray thì vẫn tự dừng theo mốc 90/30 giây (F5-15 giữ nguyên).
  - Bộ cài tạo tác vụ `OpenGuard Kids Tray`, mở Tray khi đúng tài khoản trẻ đăng nhập, quyền thường; trình gỡ xoá tác vụ. Bản cập nhật cũng chuyển service Manual cũ sang Automatic.
  - Gói: cập nhật VM `service-autostart` `F4A3CC63…17AD` (đã cài trong VM), cài sạch TASK-084 `7E0BC84E…A797`.
  - `verify_task025_service_definition.py` và `verify_task029_watchdog.py` thêm phần kiểm mới: PASS. Hồi quy 73 PASS, 2 NOT RUN, 0 FAIL.
  - PASS trên VM: khởi động lại khi đang khoá, chủ dự án đăng nhập `OpenGuardLab`; Tray và service tự chạy, `game-lab` bị chặn. Đã mở khoá sau khi thử.
  - Giới hạn còn lại: nếu trẻ bấm "Thoát agent" ở Tray, service dừng theo F5-15 và chỉ chạy lại ở lần khởi động Windows sau.
- **Sửa Tray bị sập khi bấm biểu tượng (12/12).**
  - Cửa sổ biểu tượng chuyển sang luồng riêng (`app/tray_agent.py`); menu đang mở không còn làm dừng heartbeat. Kiểm thử mới `scripts/verify_tray_icon_thread.py`.
  - `app/local_channel.py`: đọc bỏ một phần thân yêu cầu quá lớn trước khi trả 413, hết lỗi ngắt kết nối chập chờn (`verify_task027_local_channel.py` 10/10).
  - Hồi quy: 74 PASS, 1 FAIL (`verify_task027_local_channel`, đã sửa và chạy lại PASS), 2 NOT RUN. Sau bản sửa cuối chỉ chạy lại 7 bộ liên quan, đều PASS.
  - Gói: VM `tray-thread` `83B2C9FA…C73A` (đã cài, PASS trên VM), cài sạch `F7FF8A17…6F34`.
  - BLOCKED: thử dashboard trên Chrome thật, vì tài khoản đang đăng nhập không sở hữu thiết bị trong VM.
- **Mã phụ huynh khi "Thoát agent" (12/12, chủ dự án chọn).**
  - Dashboard: thẻ của trẻ có ô đặt/đổi/xoá mã 4–8 chữ số. Server chỉ lưu bản băm scrypt (`child_exit_codes`, bảng mới tự tạo), gửi cho máy trẻ qua `GET /device/exit-code`.
  - Agent lưu bản băm cục bộ nên kiểm được khi mất mạng; sai 5 lần thì chờ 5 phút. Chưa đặt mã thì thoát như cũ.
  - File: `app/exit_code.py`, `app/routes/exit_codes.py`, `app/agent_runtime.py`, `app/local_store.py`, `app/local_channel.py`, `app/tray_agent.py`, `templates/parent_dashboard_real.html`, `scripts/verify_exit_code.py`.
  - Hồi quy 74 PASS, 2 NOT RUN, 0 FAIL. Giao diện đặt/xoá mã trên bản demo: PASS.
  - Gói: VM `exit-code` `627CCA6C…B87B` (đã cài), cài sạch `6CF6F5B5…D7E3`. Checkpoint `Before exit-code upgrade 2026-12-12`.
  - PASS trên VM: hộp hỏi mã, mã sai bị từ chối, mã đúng thì Tray thoát và service tự dừng. Mã thử đã xoá; phụ huynh cần tự đặt mã. Bằng chứng: `evidence/manual-lock-ui-vm.md`.
  - Giới hạn còn lại: trẻ vẫn tắt được tiến trình tray bằng Task Manager, sau đó service dừng theo F5-15.

- **Mục 4–8 đã đề xuất (12/12, chủ dự án chọn).**
  - 4. Tray của trẻ dùng màu "Gia đình" (nền kem, tiêu đề và nút san hô, ô thời gian vàng; nút đang tắt màu nhạt) trong `app/tray_agent.py`. Trang của trẻ vốn đã dùng `family.css`. Đã cài lên VM (checkpoint `Before family-tray upgrade 2026-12-12`): PASS khi nhìn trực tiếp.
  - 5. Demo trả lời `/auth/session` (200, `authenticated: false`), `/auth/csrf`, `/auth/login`, `/auth/register`; trang đăng nhập chỉ chuyển trang khi phiên thật. Console demo không còn lỗi 404/401.
  - 6. Chữ "lab" theo biến `OGK_ENVIRONMENT` (`app/deployment.py`): mặc định lab; `production` ẩn nhãn "Môi trường lab" và đổi ghi chú trang đăng ký.
  - 7. Thông báo trình duyệt khi có yêu cầu mới, chỉ bật khi phụ huynh đồng ý: `static/js/notify.js`, API `/parent/pending-summary` (chỉ số đếm, đúng phụ huynh, 401 khi chưa đăng nhập). Trình duyệt trong app chặn thông báo nên luồng bật/báo/tắt được thử bằng `Notification` giả: PASS.
  - 8. Trang Thời lượng có biểu đồ cột 7 ngày, vạch hạn mức hằng ngày (theo cài đặt hiện tại) và màu đỏ khi vượt; nhãn ngắn trên điện thoại. Đã thử với dữ liệu lab thật (chỉ đọc).
  - Gói làm lại: cập nhật VM `BB017D49…0F9B`, cài sạch TASK-084 `44961D50…F8E0`. Mã cache static `?v=20261212f`. Backend 18444 đã khởi động lại: `/health` 200.
  - Kiểm thử: `verify_parent_navigation.py` và `verify_parent_overview.py` thêm phần kiểm cho 5 mục: PASS.
  - Hồi quy: 73 PASS, 2 NOT RUN như trước, 0 FAIL.

- **Đóng gói và nghiệm thu Khoá ngay trên VM (12/12, chủ dự án chọn mục 1–3).**
  - Gói cập nhật VM: `dist/vm-acceptance-20261211-002500/manual-lock-ui/OpenGuardKids-Prepared-VM-Setup.exe`, SHA-256 `BB017D49…0F9B`; đã cài trong VM, giữ ghép đôi. Checkpoint trước khi cài: `Before manual-lock-ui upgrade 2026-12-12`.
  - Gói cài sạch TASK-084 làm lại: `dist/OpenGuardKids-Agent-Lab-Setup.exe`, SHA-256 `44961D50…F8E0`; bản cũ `69F4BEB4…` cất ở `dist/task084-before-20261212/`. Phiếu [TASK-084](evidence/TASK-084-independent-run.md) cập nhật mã băm và thêm bước 15–17: Khoá ngay, đặt tên thiết bị, lịch tuần mẫu.
  - Nghiệm thu trên VM ([biên bản](evidence/manual-lock-ui-vm.md)):
    - PASS: khoá/mở khoá; trò chơi bị chặn còn ứng dụng học vẫn chạy; vẫn khoá sau khi khởi động lại service; đổi tên thiết bị; lịch mẫu lên policy v11 rồi khôi phục v12.
    - NOT RUN: khởi động lại cả VM khi đang khoá; bấm Khoá ngay từ trình duyệt.
  - Sửa Tray: câu "Bố mẹ đã khoá trò chơi…" bị cắt hai đầu. Thêm `wraplength` trong `app/tray_agent.py`; đã cài lại trên VM và câu hiện đủ.
  - Mới: `scripts/lab_parent_ui.py`, công cụ lab gọi đúng các route của dashboard (status/lock/unlock/rename/schedule-preset/schedule-restore). Cần khoá DPAPI của lượt lab.
  - VM để ở trạng thái đã mở khoá, lịch cũ, tên thiết bị `Máy học của bé`.
  - Hồi quy sau khi sửa Tray: 73 PASS, 2 NOT RUN như trước, 0 FAIL.

- **Dashboard phụ huynh nhóm cuối (7–9) (12/12, chủ dự án chọn).**
  - Trang đăng ký dùng bố cục có hình minh hoạ gia đình như trang đăng nhập; giữ nguyên form, id, CSRF và ghi chú lab. Bản cũ lưu ở `.backup/frontend-before-family-theme-20261212/parent_register.before-art.html`.
  - Thông báo nổi: `static/js/family.js` theo dõi các dòng trạng thái (`role=status`/`aria-live`) và hiện toast xanh "✓ Đã …" hoặc đỏ "! Không …" ở góc màn hình trong 4 giây. Toast có `aria-hidden` để trình đọc màn hình không đọc hai lần; dòng trạng thái cũ vẫn giữ. Bỏ qua trạng thái đang chạy ("Đang …") và mã ghép đôi.
  - Chế độ tối: nút "Giao diện tối / sáng" trong menu trái (dashboard và 13 trang con). Mặc định theo hệ điều hành; lựa chọn lưu ở `localStorage` (`ogk-theme`, chỉ lưu chữ light/dark). Script đổi màu nền/chữ/viền sáng của từng phần tử sang màu tối cùng sắc độ, không cần sửa CSS từng trang. Đã quét 15 trang demo: không còn vùng nền sáng lớn, không chữ nào tương phản dưới 3:1.
  - Nút "Xoá toàn bộ dữ liệu hồ sơ" tách khỏi các liên kết, nằm riêng trong khung "Vùng nguy hiểm" có lời cảnh báo (mục 4 đã đề xuất).
  - Tăng mã cache `family.css`/`family.js` lên `?v=20261212e`. `verify_parent_navigation.py` thêm kiểm tra toast/chế độ tối/trang đăng ký/vùng nguy hiểm: PASS.
  - Hồi quy: 73 PASS, 2 NOT RUN như trước, 0 FAIL. Chỉ đổi template/static nên backend 18444 không cần khởi động lại.
- **Dashboard phụ huynh nhóm 4–6: menu chung, gom cài đặt, lịch tuần dễ dùng (12/12, chủ dự án chọn).**
  - Menu trái dùng chung (`templates/_parent_sidebar.html`, CSS trong `family.css`) trên 13 trang phụ huynh: Tổng quan gia đình → tên trẻ → nhóm Thời gian (Hạn mức, Lịch tuần, Nhiệm vụ & thưởng) / Nội dung (Ứng dụng, Trang web) / Báo cáo & yêu cầu → Bảo mật tài khoản; đánh dấu trang đang mở. Điện thoại: menu thành thanh cuộn ngang. Dashboard: menu liệt kê từng trẻ kèm số yêu cầu chờ, bấm để nhảy tới thẻ.
  - Thẻ trẻ: thay hai nút "Cài đặt / Hoạt động" và danh sách ẩn bằng 3 nhóm luôn hiện (Thời gian, Nội dung, Báo cáo) có số chờ duyệt; "Quản lý hồ sơ" giữ báo cáo cho trẻ, chuyển giao, nhật ký, xoá dữ liệu.
  - Lịch tuần: bấm-kéo để tô/xoá nhiều ô; mẫu nhanh (cả ngày, 17:00–21:00, 08:00–21:00, khoá cả ngày, chép T2 sang T3–T6) áp cho cả tuần/ngày thường/cuối tuần/một ngày; tổng giờ mỗi ngày; điện thoại xem từng ngày dạng lưới 4 cột; ô có nhãn đọc được ("Thứ Hai, 17:00–17:30"). Dữ liệu gửi lên giữ nguyên dạng 7×48.
  - Route nhật ký (`parent_audit.py`) truyền thêm tên trẻ cho menu. Sửa câu lỗi thời ở trang Nhiệm vụ.
  - Verifier mới `scripts/verify_parent_navigation.py` PASS; `verify_parent_overview.py` thêm kiểm tra menu/nhóm, PASS.
  - Hồi quy: 73 PASS, 2 NOT RUN như trước, 0 FAIL. Template có hiệu lực ngay trên backend 18444; backend đã khởi động lại lần hai ngày 12/12 để trang Nhật ký hiện tên trẻ: `/health` 200, `family.css` có menu mới, agent VM kết nối lại kênh lệnh.
- **Dashboard phụ huynh: tổng quan, yêu cầu chờ, lời thường (12/12, chủ dự án chọn nhóm 1–3).**
  - Tổng quan đầu trang: số hồ sơ, máy đang kết nối, yêu cầu chờ duyệt, hồ sơ đang khoá trò chơi. Mỗi thẻ trẻ có thanh "Hôm nay X / Y phút" (heartbeat gần nhất so với hạn mức của ngày theo giờ VN) và chip yêu cầu chờ (xin thêm giờ chưa quyết định, báo chặn nhầm `pending`, nhiệm vụ `submitted`); biểu tượng "Yêu cầu của trẻ" có huy hiệu số.
  - Thiết bị hiện tên do phụ huynh đặt (bảng mới `device_labels`, tên mã hoá; `PUT /parent/devices/{id}/name` có CSRF, chỉ chủ hồ sơ, tối đa 40 ký tự, ghi nhật ký `device.rename`) hoặc "Máy tính N"; dòng phụ "Ghép ngày …", "Đã nhận cài đặt mới nhất / Đang chờ máy nhận cài đặt mới". Xoá dữ liệu hồ sơ xoá cả tên thiết bị.
  - Bỏ từ kỹ thuật trên các trang phụ huynh (policy/agent/version/hash → "cài đặt", "máy của trẻ", "bản số N", "dấu vân tay (SHA-256)"); sửa hai câu đã lỗi thời (trang Tên miền nói DNS chưa chặn thật; trang Ứng dụng nói chưa tự đóng ứng dụng).
  - File: `app/services/parent_overview.py` (mới), `app/models.py`, `app/routes/parent_policies.py`, `app/routes/parent_audit.py`, `app/services/child_data_deletion.py`, 9 template phụ huynh, `app/dashboard_demo.py`; verifier mới `scripts/verify_parent_overview.py` (PASS); cập nhật chữ kỳ vọng trong `verify_managed_agent.py`, `verify_task080_portal_reload.py`.
  - Hồi quy: 72 PASS (gồm 2 verifier mới), 2 NOT RUN như trước (`031_service_store`, `032_http_csrf`), 0 FAIL.
  - Backend 18444 đã khởi động lại 12/12 (cùng hồ sơ `vm-acceptance-20261211-002500`): `/health` 200; route đổi tên/khoá ngay trả 401 khi chưa đăng nhập (đã có route); bảng `device_labels` đã tạo; agent VM kết nối lại WebSocket lệnh và đồng bộ bình thường.
- **Nút "Khoá ngay" trên dashboard (12/12, chủ dự án yêu cầu).**
  - Server: `POST /parent/children/{child_id}/manual-lock/{lock|unlock}` (CSRF, cùng origin, HTTPS/loopback, chỉ hồ sơ của phụ huynh). Xếp một lệnh `lock`/`unlock` (payload rỗng, hạn giao 7 ngày) cho mỗi thiết bị chưa thu hồi; bấm lặp không tạo lệnh trùng; ghi nhật ký `child.manual_lock`. Dashboard hiện trạng thái khoá và tình trạng giao lệnh.
  - Agent: nhận lệnh qua kênh WebSocket sẵn có, lưu `parent_lock_state` trong SQLite (giữ qua restart/offline; lệnh cũ hơn không ghi đè lệnh mới). Khi khoá, nhóm Trò chơi bị đóng/chặn như lúc hết hạn mức; ứng dụng học tập, desktop và ngoại lệ NT6 giữ nguyên (đúng phạm vi TASK-047). Tray báo "Bố mẹ đã khoá trò chơi". Xoá dữ liệu hồ sơ xoá cả trạng thái khoá.
  - File: `app/routes/parent_policies.py`, `app/routes/parent_audit.py`, `app/local_store.py`, `app/agent_runtime.py`, `app/tray_agent.py`, `templates/parent_dashboard_real.html`, `app/dashboard_demo.py`, verifier mới `scripts/verify_manual_lock.py` (PASS).
  - Hồi quy sau khi thêm: 71 PASS (gồm `verify_manual_lock.py`), 2 NOT RUN như trước, 0 FAIL.
  - **NOT RUN trên VM:** backend 18444 cần khởi động lại để có route mới; agent trong VM cần gói cài mới. Chưa nghiệm thu thực tế.
- **Giao diện "Gia đình" (12/12, chủ dự án yêu cầu đổi toàn bộ frontend).**
  - Đổi bảng màu chàm lạnh của 20 template và `static/css/app.css` sang tông ấm (san hô, kem, mận) bằng ánh xạ theo sắc độ; màu chữ giữ độ tương phản không thấp hơn bản cũ. Màu ngữ nghĩa (xanh lá/vàng/đỏ) giữ nguyên.
  - Thêm lớp chủ đề chung `static/css/family.css` (nạp cuối mọi trang): nền kem có đốm màu, phông bo tròn, hero/thẻ/nút/ô nhập đồng bộ, màu riêng cho từng hồ sơ trẻ, tôn trọng `prefers-reduced-motion`. Link CSS có `?v=20261212` để trình duyệt không giữ bản cũ.
  - Không đổi markup, chữ, JavaScript hay route thật. Sửa lỗi cũ: mô tả dưới tiêu đề trang bị thụt trái 50px. Demo thêm `/login-preview`, `/register-preview`; dữ liệu mẫu `/parent-preview` có danh sách thiết bị khớp số đếm.
  - Kiểm tra: 20 trang xem trên demo (desktop + mobile 375px) không vỡ bố cục; backend 18444 phục vụ `family.css` HTTP 200. Hồi quy 72 verifier sau khi đổi: 70 PASS, 2 NOT RUN (`031_service_store` cần tham số VM, `032_http_csrf` cần server cổng 8000), 0 FAIL — giống lượt trước. Demo chuyển các link của backend thật (`/parent/dashboard`, `/auth/totp`, trang hồ sơ trẻ…) sang trang xem trước tương ứng. Bản sao trước khi đổi: `.backup/frontend-before-family-theme-20261212/`.
- **Lượt VM tối 11/12 (Claude Code, Computer Use trên VMConnect).**
  - Nâng cấp `task081-reward-sync` (SHA-256 khớp, exit 0, giữ ghép đôi), Tray dưới `OpenGuardLab`, service Running/LocalSystem.
  - **TASK-081 PASS trên VM:** Tray báo hoàn thành → duyệt → grant 900 giây đúng một lần sau 2 giây, quota mở lại (giới hạn 2880 = 1980 + 900); restart service không lặp; ca từ chối không cộng. Thao tác phụ huynh qua `scripts/lab_reward_task.py` (lớp dịch vụ của portal, không nhập mật khẩu). P2: dòng trạng thái nhiệm vụ trên Tray không cập nhật sau quyết định.
  - **TASK-051/054 PASS trên VM:** policy ký v8 (`scripts/prepare_task051_dns_policy.py`), enrollment đặt upstream `172.25.208.1`. Sửa `app/dns_filter.py`: SafeSearch trả kèm địa chỉ của đích; SERVFAIL giữ câu hỏi; TCP upstream bị từ chối thì dùng UDP. Truy vấn 127.0.0.1 20/20 đúng; resolver Windows và Edge: chặn `example.net` kèm giải thích Tray; Google/Bing/YouTube báo chế độ an toàn bị khóa bởi mạng. DNS adapter đã khôi phục.
  - **TASK-078 INT-06 PASS trên VM:** hồ sơ tổng hợp riêng, xóa khi offline, nối lại 1,57 giây agent xóa kho + ACK + xóa enrollment, server hoàn tất, hồ sơ khác không đổi; đã khôi phục ghép đôi chính (checkpoint `Before TASK-078 INT-06 deletion 2026-12-11`).
  - **TASK-078 INT-04 offline PASS trên VM:** chặn backend, hết quota + ân hạn → `game-lab` bị đóng/chặn khi mở lại, `study-lab` chạy; nối lại outbox 10 sự kiện gửi trong 1,7 giây, server nhận đúng 10. Policy tạm v9 (8 phút), đã khôi phục v10 (33 phút). Checkpoint `Before TASK-078 INT-04 offline enforcement 2026-12-12`.
  - **TASK-078 thêm trên VM:** không cộng lặp sau `Restart-Service`; watchdog SCM `Stopped` 31,6 giây sau khi mất Tray; sửa Tray chạy trùng bằng mutex `Local\OpenGuardKidsTray` (VM PASS).
  - Mã mới: lệnh `python -m app.windows_service set-dns-upstream IPV4|off`, `scripts/verify_task054_dns_answers.py`, `scripts/lab_reward_task.py`, `scripts/prepare_task051_dns_policy.py`; cập nhật kỳ vọng `verify_task075_filter_acceptance.py`.
  - Hồi quy PASS: 054 mới, 051, 075, 047 NT6, 078 loopback, 081, 026, 029, managed agent; `verify_prepared_setup.py` PASS cho cả hai gói.
  - Gói mới nhất (12/12): VM `dist/vm-acceptance-20261211-002500/task081-tray-status/…Setup.exe` `73B6A45AF519478921320ED2A6314693F5755F16C8A335454468948638665288` (đang cài trong VM). Bộ cài sạch `dist/OpenGuardKids-Agent-Lab-Setup.exe` `69F4BEB44AD56D86B9F89B8A2AF12BE0FAB34A35B1AAC9D4720052826E1787DC`, ZIP `FA4BF5AAE76D6237C1B2AECC74CEA6BC8EE1FEF131B547F0781F5A5929F0771A`.
  - **Sửa P2 Tray (12/12):** Tray hiện kết quả duyệt/từ chối nhiệm vụ (IPC `reward_task_status` đọc từ lần đồng bộ, approved chỉ sau khi grant đã ghi); VM PASS cả hai ca; verifier 081 mở rộng PASS.
  - Checkpoint: `Before TASK-051-054 DNS proxy 2026-12-11`. Đã hoãn khởi động lại do Windows Update trong VM (hẹn 23:30).
  - File đổi: `app/dns_filter.py`, `app/agent_runtime.py`, `app/windows_service.py`, `app/tray_agent.py`, các script trên, evidence 051/054/078/081/083/084, checklist, LAB_WINDOWS_VM.md, README.md.

- **TASK-083/084 cập nhật 11/12 tối.** Báo cáo ghi TASK-077 Done đã ký và CNAME SafeSearch 5/5. Hướng dẫn bàn giao trỏ tới gói `task081-reward-sync` (SHA-256 `8A56EC40…1FB8E`) và bộ cài sạch `A0E2962A…C625F`, thêm bước thử thưởng giờ. Liên kết nội bộ PASS. Hai task giữ In Progress chờ lượt VM và lượt chạy độc lập. Backend 18444 chưa nhận request nào từ VM (172.30.80.2).

- **Lượt tiếp tục chiều 11/12 (Claude Code).**
  - TASK-077: 8 verifier D1 chạy lại PASS. Đã lập biên bản tổng hợp theo runbook đã duyệt trong `evidence/TASK-077-time-demo-acceptance.md`. Chủ dự án đã ký ngày 11/12 → **TASK-077 Done**. Sửa `verify_task047_nt6_path.py` (thiếu `sys.path` khi chạy trực tiếp).
  - TASK-080: thêm `scripts/verify_task080_portal_reload.py`. Nhóm và hai ngân sách còn nguyên sau lưu, tải lại và sau khi sửa quota tạo version mới: PASS. TASK-080 Done sau khi 077 được ký.
  - TASK-054: launcher `app.safe_search_dns` trên 127.0.0.1:15353 trả CNAME strict đúng 5/5 (Google, google.com.vn, Bing, YouTube, m.YouTube): PASS. Trình duyệt trong VM NOT RUN. TASK-051 đã đạt tiêu chí 50/20 qua TASK-075; còn resolver Windows trong VM.
  - TASK-081: Windows Service (`AgentRuntime`) trước đây không cộng thưởng đã duyệt. Đã thêm đồng bộ một lần, IPC `reward_tasks`/`submit_reward_task` và nút Tray "Con đã làm xong nhiệm vụ". `scripts/verify_task081_managed_reward.py` PASS.
  - Hồi quy PASS: managed agent, TASK-026 (sửa marker cũ), 029, 042–048, 051, 069, 071, 072, 074, 075, 077, 078 loopback, 080, 081.
  - Gói: `dist/OpenGuardKids-Agent-Lab-Setup.exe` SHA-256 `A0E2962A…C625F`. Gói nâng cấp lượt 18444 `dist/vm-acceptance-20261211-002500/task081-reward-sync/OpenGuardKids-Prepared-VM-Setup.exe` SHA-256 `8A56EC40034DB01D96BF2EB52E8FC3413A34274CB228AB4A32CBF34B9721FB8E`, `verify_prepared_setup.py` PASS.
  - VM: `Get-VM` nay truy cập được. Tạo checkpoint `Before TASK-081 reward sync upgrade 2026-12-11`, chép EXE vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\task081-reward-sync\` bằng Copy-VMFile. Backend 18444 khởi động lại, HTTPS `/health` 200 với CA lab. Cài EXE trong guest NOT RUN: chưa có phiên quản trị guest (PowerShell Direct cần credential, không có Computer Use trong phiên này).

- **TASK-047 Done theo phạm vi chủ dự án duyệt ngày 11/12.** Khóa ứng dụng trò chơi theo policy sau đúng 60 giây ân hạn, giữ desktop và study hoạt động để không cắt đường NT6. Lượt VM với policy v7 và event `blocked_app` PASS; verifier 047, 042 và `verify_task047_nt6_path.py` PASS. Quyết định ghi tại `decisions/TASK-047-save-grace.md`; không tuyên bố khóa toàn phiên Windows hoặc đã gọi 111 thật. TASK-077 vẫn mở cho nghiệm thu D1 tổng hợp.

- **TASK-047 đường quyết định NT6 tích hợp PASS ở lớp logic.** Thêm `scripts/verify_task047_nt6_path.py`: tại quota 180 + 60 giây đã khóa, portal trường, cứu hộ, 111 và cuộc gọi khẩn cấp vẫn được phép; DNS proxy ưu tiên portal/cứu hộ trước luật chặn, game vẫn bị chặn. Verifier PASS ngày 11/12. Không dùng màn hình đăng nhập Windows theo quyết định phạm vi ở trên.

- **Giới hạn khóa toàn phiên đã được quyết định.** Verifier 047 và 042 PASS, gồm 111/cuộc gọi khẩn cấp và thứ tự ngoại lệ ở lớp logic. Không gọi `LockWorkStation` vì nó cắt desktop trẻ; chủ dự án duyệt khóa ứng dụng theo policy thay cho màn hình đăng nhập đối với TASK-047.

- **TASK-050 Done trên Windows 11 VM.** Đã build hai GUI tổng hợp bằng `scripts/build_task047_050_lab_apps.ps1`, chép EXE vào `LabApps`, chạy qua shortcut dưới tài khoản chuẩn. Policy ký v6/v7 chỉ nhận SHA-256 fixture. `game-lab` bị kết thúc khi quota hết, Tray hiện lý do, backend nhận `blocked_app` lúc 11:50:27Z và 11:53:22Z; `study-lab` vẫn mở. Checkpoint `Before TASK-047-050 lab app run 2026-12-11`. Verifier 047/050 PASS. Xem `evidence/TASK-050-blocked-application-verification.md`.

- **TASK-047 thêm bằng chứng thực thi ứng dụng nhưng vẫn In Progress.** Policy v7 quota 33 phút: `game-lab` mở trước quota, còn chạy giữa ân hạn 60 giây, rồi bị chặn ở heartbeat 2040 giây = 1980 + 60. Khóa toàn phiên Windows, ngoại lệ NT6 và đối chiếu đủ D1 chưa nghiệm thu. Script `scripts/prepare_task047_050_policy.py` chuẩn bị policy lab có ký và xác minh hash; quota v7 đang áp trên hồ sơ VM tổng hợp. Thư mục Public trong VM giữ gói fixture và shortcut. Không lưu ảnh quan sát VM.

- **TASK-047 thông báo và countdown trên VM PASS.** Agent dùng quota thật của policy v5. Chiều 11/12, Tray hiện thông báo lưu bài và còn 59 giây lúc 18:33:17, còn 3 giây lúc 18:34:15, rồi báo hết hạn mức và thời gian lưu bài lúc 18:34:18. Nút xin thêm giờ vẫn khả dụng. Chặn tiến trình thật và xác minh NT6 ở cuối ân hạn còn chờ, TASK-047 giữ In Progress.

- **Bộ cài thông báo hoàn tất nâng cấp.** `scripts/AgentSetup.cs` hiển thị kết quả thành công và nhắc mở Tray trước khi chạy service. EXE `dist/vm-acceptance-20261211-002500/task047-setup-feedback/OpenGuardKids-Prepared-VM-Setup.exe` đã build và qua verifier PowerShell 5.1, giữ ghép đôi và rollback. Đang dùng bản đã cài để đo ân hạn trên VM, chưa thay bằng EXE này.

- **Windows Service và Tray đã hoạt động sau nâng cấp TASK-047.** Chủ dự án khởi động service bằng Administrator trong VM. Từ IP VM `172.30.80.2`, backend 18444 nhận heartbeat HTTP 200, policy HTTP 304 và chấp nhận WebSocket trên hồ sơ ghép đôi cũ. SQLite lab xác nhận `running`, policy v5, 840 giây đã dùng tại 18:16:17 ngày 11/12. Tray hiển thị thời gian còn lại và các nút yêu cầu hoạt động. Đây là PASS sau nâng cấp cho kết nối và đồng bộ. Đo ân hạn đầy đủ và thực thi cuối ân hạn trên VM vẫn NOT RUN.

- **TASK-047 đã có dấu vết nâng cấp trong VM, Tray mở được.** Sau khi chủ dự án chạy EXE, Explorer ghi thời điểm cập nhật `C:\Program Files\OpenGuardKids\app` lúc 18:07 và có thư mục `app-before-*`. Đã mở Tray từ bản cài trong tài khoản VM. Task Manager xác nhận `OpenGuard Kids Learning Service` đang `Stopped`, nút Start trả `Access denied` dưới quyền hiện tại. Cần khởi động dịch vụ từ phiên Administrator đã mở trong VM và đối chiếu heartbeat với backend 18444. Chưa nghiệm thu ân hạn trên bản cài.

- **Đường TCP VM → backend cũ đã PASS.** Chủ dự án gán IPv4 cho adapter guest và xác nhận `Test-NetConnection 172.30.80.1 -Port 18444` trả `True` sau khi mở firewall theo phạm vi lab. Máy chính kiểm HTTPS bằng CA cũ vẫn trả 200. Chưa thấy heartbeat từ guest trong log lượt khởi động này, bộ cài TASK-047 chưa chạy. Đã khôi phục endpoint khớp gói `task047-grace-notice` và giữ cấu hình ghép đôi cũ.

- **Đường mạng nội bộ VM đã lên, TCP 18444 còn chờ firewall.** Host đọc ARP `172.30.80.2` ở trạng thái `Reachable` với đúng MAC `00155D21DC03`. Backend vẫn lắng nghe `172.30.80.1:18444`. Các luật OpenGuard Kids hiện có chỉ mở cổng `8443` cho địa chỉ cũ, không khớp lượt này. Thử thêm luật giới hạn interface lab, IP guest và cổng 18444 bằng công cụ bị Windows từ chối quyền quản trị. Cần đặt luật trong PowerShell Administrator trên máy chính và kiểm tra lại từ guest.

- **Đã khôi phục backend cũ trên switch lab.** Chủ dự án gán `172.30.80.1/30` trên adapter host `vEthernet (OpenGuardKids-Isolated-Lab)`. Kiểm tra lại ActiveStore cho thấy `Preferred`. Backend hồ sơ `vm-acceptance-20261211-002500` đã khởi động lại PID `4380`, HTTPS `/health` trả 200 lúc `2026-12-11T10:49:28Z` với CA ghép đôi cũ. Chờ gán địa chỉ `172.30.80.2/30` lên adapter guest MAC `00155D21DC03` trong VM và kiểm tra đường kết nối thật.

- **Đã khôi phục điều khiển VM cho TASK-047.** Computer Use kết nối phiên VMConnect mới, quan sát desktop khách và mở đúng thư mục `task047-grace-notice`. Bộ cài EXE đã thấy trong VM. Chờ xác nhận chạy bộ cài cục bộ theo yêu cầu của công cụ.

- **Backend lab cũ không tới được.** `https://172.30.80.1:18444/health` hết thời gian chờ. Default Switch hiện có địa chỉ `172.28.32.1`, khác địa chỉ HTTPS ghi trong cấu hình ghép đôi và chứng chỉ của lượt 18444. Bước chạy online cần khôi phục endpoint cũ hoặc chuẩn bị lượt ghép đôi tổng hợp ở endpoint mới. Bộ cài TASK-047 hiện tại phù hợp với dữ liệu ghép đôi cũ.

- **Endpoint thử mới sẵn sàng trên máy chính.** Hồ sơ tổng hợp `vm-acceptance-20261211-173259` tại `https://172.28.32.1:18445`, PID backend `29004`, HTTPS `/health` PASS với CA riêng. EXE mới đã qua xác minh PowerShell 5.1 và được chép vào `OpenGuardKids-LabSetup\vm-acceptance-20261211-173259`, SHA-256 `92E2925720BBD85CBCDB7BAB258DCB1D5718191C264342C9982C6DA6D2A964A7`. Chưa chạy installer hoặc thay đổi ghép đôi trong VM. Truy cập backend từ guest vẫn NOT RUN.

- **Đường IPv4 guest tới backend mới FAIL.** Đã mở HTTPS từ Edge trong VM, nhận `ERR_ADDRESS_UNREACHABLE` cả trước và sau khi cắm lại adapter. Trang Ethernet của `OpenGuardKids-Lab` báo DHCP tự động, mạng không nhận diện và chỉ thấy IPv6 link-local. Hyper-V xác nhận adapter gắn đúng Default Switch, chưa có địa chỉ IP được báo. Đã tạo checkpoint `Before TASK-047 DHCP recovery 2026-12-11` trước khi nối lại adapter VM. Backend từ máy chính vẫn trả HTTPS 200. Bước tiếp theo cần chẩn đoán IPv4/DHCP với quyền quản trị bên trong VM.

- **Đã xác định DHCP Default Switch timeout.** Chủ dự án xác nhận từ PowerShell Administrator trong VM: dịch vụ Dhcp Running, binding IPv4 bật, Windows tự gán `169.254.71.189`, `ipconfig /renew "Ethernet"` không liên lạc được DHCP. Tạo checkpoint `Before TASK-047 isolated lab link 2026-12-11`, tạo switch Internal `OpenGuardKids-Isolated-Lab` và gắn adapter riêng `OpenGuardKids-Backend` MAC `00155D21DC03` vào đúng VM. Adapter Default Switch vẫn nguyên. Cấu hình lại `172.30.80.1/30` chỉ trên interface host của switch lab bị Windows trả Access denied (System Error 5) trong phiên công cụ. Cần Administrator trên host để gán IP; sau đó đặt `172.30.80.2/30` trên adapter riêng trong guest và khôi phục backend 18444 với chứng chỉ/ghép đôi cũ.

- **TASK-048 Done theo phạm vi mô phỏng chủ dự án duyệt ngày 06/12/2026.** Chạy lại verifier ngày 11/12 PASS. Mô phỏng lùi ba giờ, quota không tăng, có bản ghi và mốc bảo vệ giữ sau khi mở lại SQLite. Thay đổi giờ Windows thực tế NOT RUN.

- **TASK-047 In Progress.** Tray thông báo một lần khi bắt đầu ân hạn khả dụng. Agent runtime với SQLite tạm và mẫu hoạt động tổng hợp chuyển trạng thái sau 60,02 giây. Chính sách chặn trò chơi thử và giữ ứng dụng học tập được phép. Các verifier TASK-047/050/051/075 PASS. Đã tạo checkpoint `Before TASK-047 grace notice 2026-12-11` và chép EXE vào `task047-grace-notice` trong thư mục lab của VM. EXE SHA-256 `6663B903368A0423032EAD38134E8F4DDA246AE8D76C55CA7BF8FA7D14C6C113`. Cài/đo thật trong guest BLOCKED sau khi Computer Use báo `native pipe is unavailable`. Khóa toàn phiên vẫn cần phương án bảo toàn đường truy cập NT6.

- **Hồi quy sau thay đổi Tray PASS.** TASK-077 D1 qua runtime mô phỏng đạt 2.999/3.000 giây, kiểm quota, lịch, lưu trạng thái và NT6. TASK-078 loopback đạt INT-01–07, gồm policy 5,08 giây, outbox 10,12 giây và ACK 0,55 giây. Bộ cài mới qua verifier PowerShell 5.1 và giữ ghép đôi khi nâng cấp trong ca kiểm thử. Guest vẫn Running, Computer Use thử lại báo cùng lỗi kết nối và không có PSSession guest đang mở.

- **TASK-045 Done / REAL_LAB_PASS.** Lượt Windows 11 đủ 60 phút, PID `9076`, log `TASK-045-preflight-20261211-090347.log`. Đếm 3.014,3 giây, gồm 0,0 giây với 300 mẫu khóa. Bộ đếm dừng sau ngưỡng idle và tiếp tục khi có thao tác. Chủ dự án đối chiếu bằng đồng hồ điện thoại độc lập và xác nhận sai số ≤30 giây. Biên bản lưu xác nhận thủ công. TASK-077 giữ In Progress cho nghiệm thu D1 còn lại.

- **TASK-045 live-hour hoàn tất lấy mẫu, nghiệm thu FAIL do lịch hoạt động gián đoạn.** PID `15076` chạy đủ 3.600,00 giây, đếm 2.910,4 giây. Pha khóa đủ 300 mẫu và cộng 0,0 giây. Pha idle theo lịch có 241 mẫu vượt ngưỡng. Pha hoạt động cuối có thêm 134 mẫu idle vượt ngưỡng, gồm khoảng gián đoạn điều khiển khi đổi phiên đăng nhập Codex. Preflight vẫn PASS. Bài đo lại cần phiên điều khiển duy trì đủ một giờ và một lần mở khóa VM. Đã thêm hồi quy từ chối idle ngoài lịch.

- **TASK-045 kiểm tra riêng idle lần đầu FAIL.** PID `15868`, không khóa, 349,0 giây được tính trong pha 350 giây và 0 mẫu vượt ngưỡng. Đồng hồ 375,00/375,00 giây. Log gốc chưa ghi tuổi thao tác theo định kỳ nên không xác định được lúc tín hiệu idle đặt lại.

- **TASK-045 preflight đủ bằng chứng qua hai lượt thật.** Lượt idle cách ly PID `2220` PASS. VMConnect thu nhỏ trong pha idle, 50 mẫu liên tiếp vượt ngưỡng, cộng 0,00 giây sau ngưỡng, đếm lại 16,1 giây khi có thao tác. Đồng hồ hệ thống/monotonic 375,00/375,00 giây. Lượt PID `13032` cung cấp đủ 300 mẫu khóa, 0,0 giây ghi nhận và quan sát mở khóa. Bài 60 phút vẫn NOT RUN.

- **Trình ghi mẫu 60 phút và chấm từ mốc máy chính đã qua hồi quy.** Gói `task045-live-collector` đã chép vào VM. Bộ chấm `--host-reference` từ chối khi sai số cộng biên độ bất định quá 30 giây. Chưa chạy 60 phút thực tế.

- **TASK-045 preflight VM FAIL ở tiêu chí thời lượng idle.** PID `13032`. Chủ dự án bắt đầu mở khóa lúc `07:28:08` và mẫu Windows đầu tiên báo mở ở t=329 giây. Đủ 300 mẫu khóa, cộng 0,0 giây trong pha khóa. Bộ đếm đứng ở 346,3 giây khi idle vượt 300 giây, nhưng có thao tác mới sau 4 mẫu idle. Clock 695,00/695,00 giây. Bản preflight sửa chừa thêm 60 giây, kiểm 15 mẫu idle liên tục và lượng thời gian bị tính sau ngưỡng. Hồi quy mô phỏng PASS, đã chép bản mới vào `task045-preflight-gui-v2`. Bản mới trên VM và bài 60 phút vẫn NOT RUN.

- **TASK-045 preflight có checkpoint và hồi quy PASS.** Checkpoint `Before TASK-045 preflight 2026-12-11`. Công cụ thu PID, UTC, chuyển trạng thái và số đo theo pha, kiểm 5 phút khóa và idle quá 300 giây trong 11 phút 35 giây. Hồi quy giả lập tái hiện 296 giây bị tính trong pha khóa và từ chối ca đó. Chỉ bắt đầu bài 60 phút khi preflight thật PASS.

- **Hồi quy song song với preflight PASS.** TASK-045 mô phỏng đạt sai số 1 giây. TASK-077 D1 qua service mô phỏng đạt 2.999/3.000 giây và giữ các ngoại lệ an toàn. TASK-078 loopback trả mã 0 cho INT-01–07. Windows ghi `ConnectionResetError` khi đóng một kết nối của lượt thử, các ca kiểm tra vẫn báo PASS. TASK-079 đạt 16/16.

- **Bộ cài có bản sửa WTS đã build và xác minh.** Gói `dist/vm-acceptance-20261211-002500/d1-session-fix` qua kiểm tra PowerShell 5.1, giữ ghép đôi và rollback mã của bộ cài. EXE SHA-256 `0C3EAB871C5F2F5CC401ACD0DCDEEB35AC828C98E0880D3C58EB6A1844630EBC`. Chưa cài gói này trên guest. Verifier đo riêng đã có trong guest và dùng cùng mã nhận biết khóa.

- **TASK-045 tự tính số tham chiếu.** Verifier nhận năm mốc độc lập và tự trừ thời gian khóa cùng phần idle trên 300 giây. Phép thử tái hiện 296 giây với ba mẫu khóa rồi tín hiệu mở, và được 0 giây khi tín hiệu khóa đúng suốt pha. Tính toán, kiểm tra nhập liệu và mô phỏng PASS. Gói verifier `task045-wts-stopwatch` đã chép vào guest. Chưa đo lại live-hour.

- **TASK-045/077 live-hour FAIL trên VM.** Lượt ngày 11/12/2026 ghi 3.602 giây đồng hồ độc lập, 3.000 giây tham chiếu và 3.302,9 giây từ verifier. Pha khóa 15–20 vẫn được tính 296,0 giây. Đã thêm kiểm tra WTS active/unlocked vào nguồn tín hiệu Windows. Hồi quy mô phỏng và probe 60 giây trong VM PASS. Probe ghi 36 mẫu khóa, giữ nguyên 16,0 giây trong lúc khóa và kết thúc với 22,0 giây sử dụng. Chờ bài đo 60 phút từ verifier `task045-wts-check`.

- **TASK-083/084 đã có hồ sơ nghiệm thu nội bộ.** Báo cáo kỹ thuật ghi kiến trúc đang chạy, vòng đời policy và lệnh, offline, phân loại, quyền riêng tư và bằng chứng theo môi trường. Hướng dẫn bàn giao ghi gói EXE, mã băm, cách cài/chạy/gỡ và nội dung demo. Kiểm tra 22 liên kết cục bộ và SHA-256 gói PASS. Giữ hai task In Progress vì còn bằng chứng Windows và lượt chạy độc lập. Kênh điều khiển guest vẫn báo `native pipe unavailable` khi thử lại.
- **Backend lab khởi động lại PASS.** Cổng 18444 từ chối kết nối khi bắt đầu lượt. Đã chạy lại bằng DPAPI và SQLite của cùng hồ sơ. HTTPS trả 200 cho health, đăng nhập và đăng ký. Đăng nhập bằng tài khoản tổng hợp hiện có và tải dashboard chứa hồ sơ Windows acceptance PASS.

- **TASK-045/077 ngày 11/12/2026.** VM đang chạy. Đã chép verifier `task045-b7101081` vào guest. Hồi quy mô phỏng PASS: verifier kiểm khóa ở phút 15–20, idle khi mở khóa ở phút 20–30, từ chối sai số trên 30 giây. D1 qua Service đạt 2.999/3.000 giây và kiểm tra NT6 PASS ở lớp policy. Lượt 60 phút thật NOT RUN do chưa truy cập được phiên tương tác. Khóa/mở khóa Windows còn mở: cần đường truy cập cổng trường và cứu hộ khi desktop bị khóa. Xem `evidence/TASK-045-real-time-counter-verification.md`.

- **VM Windows 11, backend 18444.** Hyper-V đã có quyền. VM đã cài bản nâng cấp `5afbdb75` và giữ nguyên hồ sơ tổng hợp `vm-acceptance-20261211-002500`. Ghép đôi, heartbeat, WebSocket, cập nhật quota, kết nối lại trong tối đa 25 giây và báo chặn nhầm với ACK 0,41 giây đã có bằng chứng. Cộng 15 phút đã quan sát trên bản tích hợp trước. Xem `evidence/TASK-078-integration-acceptance.md`.
- **TASK-029/078 watchdog.** Sửa mốc dừng Windows Service từ 8 lên 30 giây sau khi mất tín hiệu tray. Policy vẫn ngừng xử lý sau 8 giây và service có 90 giây chờ tray lúc khởi động. Hồi quy IPC và vòng lặp `SvcDoRun` mô phỏng PASS.
- **Đã chuẩn bị cập nhật giữ ghép đôi.** `install_agent.ps1` và `check_prepared_upgrade.py` kiểm tra phiên ghép đôi cùng máy chủ, TLS, khóa policy, SID tài khoản và bộ phụ thuộc trước khi thay mã Agent. Kiểm thử PowerShell 5.1 xác nhận giữ mã cũ và tự khôi phục khi giả lập lỗi thay thư mục. Kiểm thử DPAPI từ chối khi đổi nguồn tin cậy hoặc đang xóa dữ liệu. Đã chép EXE SHA-256 bắt đầu `5AFBDB75` tới `C:\Users\Public\Documents\OpenGuardKids-LabSetup\5afbdb75\`, sau checkpoint `Before watchdog update 2026-12-11`. Bước chạy EXE còn chờ Administrator trong guest, kênh Computer Use vẫn báo native pipe unavailable.
- **VM đã áp dụng bản cập nhật giữ ghép đôi.** Chủ dự án chạy EXE trong PowerShell Administrator và nhận thông báo thành công. Backend 18444 tiếp tục nhận heartbeat HTTP 200, policy v5 và WSS trên cùng một thiết bị còn hoạt động. Chờ đo SCM khi tray thoát để kết thúc INT-07.
- **INT-07 tự dừng trên VM PASS.** Sau khi chủ dự án chọn `Thoát agent` từ biểu tượng tray, `Get-Service OpenGuardKidsLearningService` trả `Stopped`. Heartbeat cuối đã 71 giây tuổi khi đối chiếu. Mốc chính xác 8/30/90 giây đạt trong verifier. Lượt VM xác nhận hành vi tự dừng qua SCM và không ghi thời điểm thoát chính xác.
- **INT-06 hồi quy xóa và phục hồi PASS.** `app/agent_runtime.py` giữ yêu cầu và thử lại ở chu kỳ đồng bộ tiếp theo khi SQLite chưa thể ghi. `scripts/verify_task078_loopback.py` xác nhận hồ sơ thử chờ lúc mất mạng, không ACK khi xóa lỗi, thử lại thành công, khôi phục sau mất phản hồi ACK và restart, không phục hồi event cũ và giữ hồ sơ đối chứng. TASK-071, TASK-072 và toàn ma trận TASK-078 loopback đều PASS. Bộ cài đã kiểm tra và chép vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\93623afd\`. Lượt xóa trên SCM thật vẫn chưa chạy, cần guest có enrollment tổng hợp dành riêng.
- **INT-03 mất ACK và restart PASS qua WSS loopback.** Mất kết nối được giả lập sau khi ghi 15 phút vào SQLite nhưng trước khi gửi ACK cuối. Backend giữ lệnh ở `received`, phát lại khi Agent khởi động và ghi `applied`. Quota chỉ cộng một lần cho lệnh phát lại.
- **TASK-045/D1 đã chuẩn bị bài đo trên VM.** Verifier nhận hai số từ đồng hồ độc lập, kiểm tra đủ thời lượng và quan sát khóa cùng idle khi mở khóa. Mô phỏng và kiểm tra nhập số PASS. Đã chép script vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\task045-5c5867ee\`. Bài 60 phút thật vẫn NOT RUN, cần phiên Windows tương tác để tạo các pha hoạt động, khóa và idle.
- **Heartbeat quota sau restart PASS qua HTTPS loopback.** `app/agent_runtime.py` báo `running` khi tray còn hoạt động và policy đã xác minh còn hiệu lực. Heartbeat lấy thời lượng ngày từ SQLite theo ngày của đồng hồ bảo vệ. Verifier nhận `degraded` khi chưa có cache và xác nhận heartbeat đầu tiên sau restart báo revision và thời lượng đã lưu. TASK-036 và ma trận TASK-078 loopback PASS. Gói đã kiểm và chép vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\1a8bd4e1\`; chưa cài bản này trong guest.
- **NT6/D1 trên bộ đánh giá chính sách PASS.** Khi cùng hết quota và ngoài lịch, cổng trường và miền cứu hộ được miễn chặn ở bộ lọc Agent, miền đối chứng bị chặn, và quy tắc vẫn miễn 111 và cuộc gọi khẩn cấp. Đây là kiểm tra logic, chưa kiểm thử khả năng truy cập các dịch vụ trên Windows thực.
- **Lượt hồi quy tự động sau xác nhận của chủ dự án.** Sáu bộ kiểm đều kết thúc mã 0: Agent/dashboard, TASK-075, TASK-077, TASK-078, TASK-079 và bộ cài. TASK-075 chặn 50/50, không chặn nhầm 20 miền thử, SafeSearch 8/8. TASK-079 đạt 16/16. TASK-078 có log EOF từ WebSocket trong lượt mô phỏng ngắt kết nối và vẫn đạt các ca khôi phục. Hyper-V xác nhận VM Running nối Default Switch, backend 18444 trả HTTPS 200 và một thiết bị còn ghép đôi. Heartbeat gần nhất đã quá chu kỳ 60 giây, phù hợp với lần tự dừng tray đã ghi. Kênh điều khiển cửa sổ VM vẫn không kết nối được. Không có lượt cài hoặc xóa mới trên guest.
- **Kiểm thử tự động bổ sung PASS.** TASK-042, 043, 044, 047, 048, 050, 051 và 068 đều trả mã 0 trên hồ sơ tổng hợp hoặc mô phỏng. VM Running, Hyper-V cmdlet hoạt động, nhưng phiên công cụ hiện tại không có PowerShell Direct mở tới guest và kết nối điều khiển Windows lỗi `native pipe unavailable`. Chưa chạy bài đo D1 thật hoặc các ca tác động Windows trong guest.
- **Hồi quy lượt này PASS.** TASK-077 mô phỏng đạt 2.999/3.000 giây, TASK-078 loopback đạt các ca INT-01…07 và TASK-079 đạt 16/16. Bộ cài mới qua kiểm tra PowerShell 5.1.
- **Còn mở.** INT-06 cần thiết bị và hồ sơ tổng hợp dùng riêng để thử xóa trên VM. TASK-077 cần bài đo hoạt động thật 60 phút cùng các ca khóa Windows và ngoại lệ an toàn. Quyền Hyper-V đã hoạt động cho đọc trạng thái, checkpoint và chép tệp. Kênh điều khiển giao diện VM chưa kết nối được, và quyền Hyper-V không cung cấp phiên chạy lệnh trong guest.

## Các mốc triển khai trên VM

**VM thật, Agent đang hoạt động.** Bản `61b2076a` ghép đôi PASS, Windows Service và tray trao đổi qua IPC dưới tài khoản chuẩn `OpenGuardLab`. Máy chủ nhận heartbeat và quota đã sử dụng. Yêu cầu thêm giờ từ tray được duyệt, WSS ghi ACK `applied` sau 0,17 giây và quota tray tăng 15 phút. Thay đổi quota có hiệu lực trên tray trong tối đa 11,21 giây khi đo trực tiếp. Hồ sơ lab đã được trả về 31 phút sau phép đo.

**TASK-078, báo chặn nhầm FAIL trên backend đang chạy.** Poll policy và thông báo phụ huynh dùng chung giới hạn 30 yêu cầu/phút với thao tác gửi báo cáo. Đã sửa `app/security/rate_limit.py` để hai GET định kỳ dùng hạn mức thông thường, giữ giới hạn đăng nhập và thao tác ghi, bổ sung ca hồi quy trong `scripts/verify_task013_rate_pagination.py`. TASK-013 và TASK-078 loopback PASS. Áp dụng và xác minh lại trên VM BLOCKED vì khóa chạy của backend lab hiện tại không khớp bộ khóa có sẵn cho lần khởi động sau. Giữ tiến trình hiện tại và phiên ghép đôi đang hoạt động. Chi tiết tại `evidence/TASK-078-integration-acceptance.md`.

**TASK-078 tiếp tục ngày 11/12/2026.** Đã tạo lượt riêng `vm-acceptance-20261211-002500` tại cổng 18444, có khóa ứng dụng bảo vệ bằng DPAPI theo tài khoản host và SQLite riêng. Hai tiến trình HTTPS lần lượt khởi động PASS. Thiết bị tổng hợp dùng lại token, tải đúng policy đã ký và gửi báo cáo thành công sau khởi động lại. Verifier HTTPS/IPC mới nạp 32 lượt đọc xác thực trong một cửa sổ, sau đó gửi hai báo cáo, nhận bốn quyết định, ACK và kiểm tra portal sau reload PASS. Bộ cài ZIP/EXE riêng đã build và kiểm tra PowerShell 5.1 PASS. Hyper-V vẫn từ chối `Get-VM` ở phiên có quyền ngoài sandbox, nên chuyển EXE và nghiệm thu báo chặn nhầm trên Windows Service thật vẫn BLOCKED. Phiên guest hiện tại trên cổng 18443 được giữ.

**Hồi quy trước đó PASS:** TASK-077 mô phỏng 2.999/3.000 giây và TASK-079 đạt 16/16. Việc tiếp theo trên guest sạch sau checkpoint là ghép đôi lượt 18444, chạy báo chặn nhầm sau tối thiểu 60 giây và tiếp tục các ca D1/Windows còn thiếu. Xem `LAB_WINDOWS_VM.md` để khởi động lại backend và lấy đúng gói.

Đã kiểm tra lại HTTPS từ host sau khi khởi động lượt riêng. Cổng 18443 và 18444 đều trả HTTP 200 ở `/health`; chưa xác minh kết nối từ guest tới cổng 18444.

**Hyper-V đã có quyền.** Sau khi chủ dự án đăng nhập lại Windows, tiến trình `MTRIS\ngomi` có nhóm Hyper-V Administrators và đọc được đúng VM đang Running. Đã khởi động lại backend DPAPI cổng 18444, xác minh HTTPS 200, tạo checkpoint `Before acceptance 18444 2026-12-11` và chép EXE đã đối chiếu SHA-256 vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\b0ee3f8a\`. Quyền Hyper-V của host đã đủ cho staging. Bước cài còn cần phiên Administrator trong guest để dừng service cũ, giữ kho ProgramData cũ dưới tên riêng và mở EXE nhập mã mới. Chưa đổi enrollment hoặc service bên trong VM.

**Cài trên VM tới bước ghép đôi.** Kho cũ đã được giữ tại `OpenGuardKids-before-18444`. Backend 18444 nhận HTTPS từ VM và trả 422 tại `POST /enroll`. Đối chiếu hash và trạng thái trong SQLite cho thấy mã cục bộ còn hạn và chưa được dùng tại thời điểm kiểm tra. Đã hướng dẫn thử lại riêng lệnh `pair` từ chương trình đã cài. Trong workspace, `app/agent_runtime.py` yêu cầu nhập lại khi dữ liệu rỗng hoặc không đủ 8 ký tự, và in thông báo rõ cho mã hết hạn hoặc đã dùng. Kiểm thử nhập lại, lỗi 410, TASK-032 và bộ cài mới trong `dist/vm-acceptance-20261211-002500/pairing-input-fix` đều PASS. Bộ cài trong VM vẫn là bản trước sửa nguồn này.

**Ghép đôi backend 18444 PASS.** Lệnh `pair` trực tiếp đã in `Device paired`; SQLite xác nhận đúng một thiết bị chưa thu hồi và một mã đã dùng cho hồ sơ tổng hợp Windows acceptance. Chưa có heartbeat. Cần chạy lại tray dưới `OpenGuardLab` vì token IPC mới và khởi động service Manual trước khi kiểm tra sửa lỗi 429 trên VM.

**Agent cổng 18444 đã chạy trên VM.** HTTPS heartbeat PASS, policy đã xác minh version 1 nhận 304 ở lượt đọc tiếp và WebSocket mở. Backend ghi 34 lượt đọc phản hồi HTTP 200 và 10 lượt đọc policy HTTP 304 trong phần log quan sát. Đổi quota tổng hợp 31 lên 32 phút, heartbeat báo revision 2 trong tối đa 27,0 giây với 122 giây sử dụng. Đã đưa quota server về 31 phút. Điều khiển UI từ xa bị mất native pipe, nên đang chờ thao tác gửi báo cáo tổng hợp từ tray.

**INT-05 báo chặn nhầm trên VM PASS.** Chủ dự án gửi `review.example` từ tray sau giai đoạn polling. Backend 18444 trả HTTP 202. Đã duyệt báo cáo thử, Agent ACK HTTP 204 sau 0,41 giây, portal giữ trạng thái sau tải lại và policy giữ revision 3. TASK-078 vẫn In Progress cho các ca Windows còn thiếu.

**INT-04 đã có lượt thử của chủ dự án ngày 10/12.** Lượt đối chiếu trên backend 18444 chỉ kiểm tra khôi phục kết nối và policy. Sau 66 giây ngắt adapter VM lab, đã nối lại Default Switch. Agent tải policy 4 và gửi `known_version=4` trong tối đa 25 giây, đạt tiêu chí 60 giây. Heartbeat xác nhận version 4 sau 61,03 giây theo chu kỳ riêng. Đã phục hồi quota cũ ở policy 5. Ca outbox giữ nguyên bằng chứng của lượt trước.

## Audit ban đầu

- Đã đối chiếu AGENTS, MASTER_PROMPT, đề bài Word, checklist 84 TASK, README, PRIVACY, runbook và hồ sơ quyết định/bằng chứng của các TASK ưu tiên. Windows Service trước phiên này chỉ chạy luồng demo. Runner lab, tray và service có bộ thông tin ghép hoặc cache riêng. Backend và dashboard đã có các luồng dữ liệu thật, TOTP và báo cáo.
- Snapshot làm việc có `.git-paused` tại `f98b1d0`, không có `.git` hoạt động. Hai virtualenv cũ trỏ tới bản Python ngoài sandbox. Verification dùng CPython Windows x64 3.14.5 trong `.venv/ogk-runtime/tools`.
- Theo quyết định ngày 08/12/2026, cổng nghiệm thu bản cá nhân dùng Windows 11 x64. Windows 10 x64 thuộc yêu cầu gốc và còn thiếu bằng chứng.

## Lượt tiếp tục ngày 10/12/2026

- **PASS TASK-077 mô phỏng qua service.** Một giờ cho 2.999/3.000 giây, đúng cảnh báo 10/5/1, quota 180 giây và ân hạn 60 giây, chuyển ô lịch, khôi phục SQLite và chống lùi đồng hồ. Thay đổi quota trong ngày giữ thời gian đã dùng và tiếp tục đếm nếu tăng hạn.
- **PASS TASK-078 loopback.** `scripts/verify_task078_loopback.py` chạy INT-01…07 với HTTPS/WSS và DB tạm, có mất ACK sau khi server commit, bốn quyết định và tải lại portal, xóa lúc offline và watchdog IPC. Các ca lệnh chờ xác minh WSS gửi từng lệnh đến ACK cuối và gửi lại sau reconnect. Lệnh cộng giờ được thử lặp qua ngày mà vẫn chỉ cộng một lần.
- **PASS F2/F3 trong phạm vi lab logic.** Hết ân hạn hoặc ngoài giờ hạn chế ứng dụng trong LabApps đã được phân nhóm trò chơi; ứng dụng học được giữ theo quy tắc phụ huynh. Thời lượng ứng dụng có tiêu điểm sinh event tối thiểu cho báo cáo. DNS từ chối quy tắc chặn kể cả khi trùng hostname SafeSearch, ngoại lệ an toàn vẫn ưu tiên trước.
- **PASS DNS UDP/TCP loopback.** Hai listener dùng cùng policy. TASK-075 xác minh gói UDP bị cắt, truy vấn lại qua TCP, SafeSearch, luật chặn và ngoại lệ. Đã thêm `scripts/lab_dns.ps1` để sao lưu và khôi phục IPv4 trong VM khi dừng/gỡ service. Cú pháp PASS; thao tác DNS thật trong VM NOT RUN.
- **PASS hồi quy 23 verifier**, thêm hai kịch bản TASK-077/D1 và TASK-078/loopback. Chi tiết mới nằm trong hai biên bản nghiệm thu tương ứng.
- **PASS bộ cài cập nhật.** EXE x64 chứa ZIP và script DNS. SHA-256 EXE `8B5087F24289093A5454896D6F68BD46F389FDB4A3371C192D823A9EA8F0D2CE`. SHA-256 ZIP `6C7C106F8FEF8F5E43F772FF099648992DA7A99DF1BE470FCB0CDE0ABDD2D9C4`.
- **VM đang chạy, quản trị dòng lệnh BLOCKED.** Đã mở cửa sổ VMConnect của `OpenGuardKids-Lab`, thấy tray bản demo báo service chưa kết nối. VMConnect nhận thao tác Checkpoint, hiện trạng thái tạo checkpoint rồi trở lại Running. Phiên PowerShell vẫn nhận Access denied từ `Get-VM`. Chưa có kênh chạy lệnh trong guest để cài và nghiệm thu bản hiện tại. Hai TASK ưu tiên giữ In Progress.
- **PowerShell Direct BLOCKED.** Kiểm tra lại dưới tài khoản desktop `MTRIS\ngomi` ngoài sandbox vẫn bị Hyper-V từ chối. `scripts/stage_agent_in_lab.ps1` chuẩn bị đường chép bộ cài qua PowerShell Direct vào đúng VM, nhập credential qua prompt cục bộ và đối chiếu SHA-256 trong guest.
- **Chép tệp vào VM PASS.** Qua Hyper-V Guest Service Interface từ cửa sổ Administrator của chủ dự án, đã chép EXE, ZIP, CA lab và khóa xác minh policy. Đã nhìn thấy đủ bốn tệp trong File Explorer của VM tại `C:\Users\Public\Documents\OpenGuardKids-LabSetup\ab5b7a48`.
- **Kết nối mạng VM → backend lab PASS.** Edge trong VM nhận được chứng chỉ từ `https://172.30.80.1:18443/health` và báo CA lab chưa có trong kho tin của trình duyệt. Host gọi cùng endpoint qua xác minh CA tinh chọn và nhận HTTP 200. DB tổng hợp có phụ huynh, hồ sơ thử và quota ban đầu. Cài EXE trong VM và ghép thiết bị vẫn NOT RUN.
- **Cài bản cũ trong VM FAIL.** Windows PowerShell 5.1 giải mã sai script tiếng Việt UTF-8 thiếu BOM. Đã build lại với BOM cho mọi script đóng gói; trình phân tích Windows PowerShell 5.1.26100.10248 đọc đủ bốn script PASS. Chế độ `-PrepareInstall` chép bản mới và hai tệp xác minh cùng một thư mục; chưa cài lại bản mới trên VM.
- **PASS logic nâng cấp bộ cài lab.** Dịch vụ demo đúng lớp, chạy dưới LocalSystem và đang dừng được cập nhật tại chỗ bằng SCM. Đăng ký cũ được sao lưu trong ProgramData. Ghép đôi thất bại giữ dịch vụ dừng để chạy lại. Kiểm thử giả lập cài mới, cập nhật demo, từ chối service đang chạy/khác lớp và thử lại ghép đôi đều PASS. Cài thật bản mới trong VM NOT RUN.
- **Bản cài cấu hình sẵn đã build.** `dist/OpenGuardKids-Prepared-VM-Setup.exe` chứa cấu hình cho máy khách `OPENGUARDKIDS`, tài khoản chuẩn `OpenGuardLab`, HTTPS lab tại `172.30.80.1:18443`, public CA và khóa xác minh policy. Bản này chỉ yêu cầu mã ghép đôi. SHA-256 `23F6543387BAE2E802AD7EAD9DD265F92D96135A7EF41AF202F3049A8D0DBEE9`. Dùng `scripts/stage_agent_in_lab.ps1 -PreparedVmSetup` từ PowerShell Administrator trên host để chép đúng EXE sang VM.
- **Đã chép bản cấu hình sẵn vào VM** tại `C:\Users\Public\Documents\OpenGuardKids-LabSetup\7d8ec3f7`. Đã điền đường dẫn trong File Explorer; xác nhận tự động bị chặn vì cửa sổ OneDrive hỏi quyền về dữ liệu khuôn mặt xuất hiện cạnh Explorer. Chờ chủ dự án đóng hộp thoại và mở bộ cài.
- **Thử nâng cấp bản `7d8ec3f7`: FAIL tại bước nhận diện đăng ký cũ.** Hộp thoại VM lưu lại thông báo guard. Đã tái hiện cách pywin32 tạo chuỗi lớp dạng đường dẫn khi chạy `python -m`; bản sửa chấp nhận dạng cũ đúng lớp, giữ yêu cầu service đã dừng và chạy dưới LocalSystem, đồng thời chuẩn hóa đăng ký mới. PowerShell 5.1 và kiểm thử giả lập chuỗi pywin32 thật PASS. SHA-256 EXE mới `C300B37DEC418EE0C92B1C1AF80EC825FE34160EA15DF3E7B96D40241F385AF0`. Chưa chuyển bản sửa vào VM.
- **Bản `103858b9` vượt qua bước nhận diện dịch vụ, FAIL tại lệnh kiểm Python.** Windows PowerShell 5.1 làm mất nháy kép trong đối số Python `-c`; VM báo `NameError: P` sau khi import Tkinter thành công. Đã thay kiểm tra bằng `sys.maxsize` và thêm `scripts/verify_prepared_setup.py` chạy câu lệnh thật từ ZIP bằng Windows PowerShell 5.1. PASS kiểm tra đối số, dùng Tk giả lập ở host vì CPython host thiếu Tk. SHA-256 EXE mới `BCBB74B0F3515C4C06E36B6E19535AFC26FA5ED086486D34F4E79133D8D5E2C0`; chưa chép lại bản này vào VM.

## Hạng mục tích hợp từ lượt trước

| Phạm vi | Mã và bằng chứng |
| --- | --- |
| Agent thống nhất | `app/agent_runtime.py`, `windows_service.py`, `local_channel.py`, `tray_agent.py` dùng chung enrollment DPAPI, xác minh TLS/pin và chữ ký policy, heartbeat, WSS, outbox, ticket xóa và watchdog. |
| F1 | Mẫu hoạt động tray nối đến quota/lịch/clock guard của service. Tray hiển thị số giây, cảnh báo và ân hạn. Thực thi khóa/mở khóa phiên Windows còn mở cùng cách bảo toàn ngoại lệ NT6. |
| F2 | DNS UDP/TCP loopback bật theo upstream cấu hình; SafeSearch và ngoại lệ dùng policy hiệu lực. App Controller lab giới hạn SHA-256, thư mục LabApps và tài khoản chuẩn console. Giải thích chặn gửi tới tray. |
| F3, F4, NT1–NT6 | Dashboard hiện lấy quota, phiên bản policy và lần liên lạc gần nhất từ heartbeat theo đúng hồ sơ. Đã nối yêu cầu thêm giờ, báo chặn nhầm, poll và ACK phản hồi qua service. Dữ liệu sử dụng thật cho mọi biểu đồ và toàn bộ giao diện trẻ vẫn cần xác minh. |
| F5 | Pin áp dụng trên kết nối HTTPS/WSS, token lưu DPAPI và IPC giới hạn tài khoản lab. Khởi động SCM dưới LocalSystem, ACL và Tray vẫn cần kiểm thực tế trong VM của bản mới. |
| Gói lab | Các script trong `scripts/` xây ZIP, EXE, cài, gỡ service và khởi động HTTPS. Kết quả build ở `dist/`. |

## Kiểm thử và blocker

| Trạng thái | Kết quả |
| --- | --- |
| PASS | 29 verifier môi trường, IPC, ký policy, heartbeat/WSS, quota, lọc, báo cáo, retention, xóa và TOTP. TASK-079 PASS 16/16. |
| PASS | `scripts/verify_managed_agent.py` kiểm HTTPS/WSS loopback, pin đúng/sai, nguồn hoạt động IPC, quota và DNS theo policy offline, outbox qua mở lại SQLite và dashboard theo đúng phạm vi sở hữu. DPAPI round-trip với token tổng hợp. |
| PASS | Chạy FastAPI HTTPS trên loopback với SQLite tạm. Health, trang đăng nhập và đăng ký HTTP 200. Luồng tích hợp qua server thật nhận mã ghép, từ chối replay 409, ghi heartbeat, tải policy ký và nhận 304, gửi outbox và báo chặn nhầm, xóa local và ACK ticket. |
| PASS | TASK-075 dùng upstream giả trên loopback đạt 50/50 miền chặn, 0/20 chặn nhầm giáo dục và 8/8 CNAME SafeSearch. |
| PASS | Build và xác minh EXE x64 chứa đúng ZIP, kiểm tra cú pháp PowerShell và chuẩn bị thành công service host + DLL trong venv workspace. Dùng kết quả build ở `dist/`. |
| FAIL trước phiên này | Hai bài đo TASK-045 live-hour có sai số 973,1 giây và 1804,1 giây. Bài probe 60 giây từng PASS. |
| BLOCKED (một phần) | Từ 11/12 chiều `Get-VM`, `Checkpoint-VM`, `Copy-VMFile` chạy được. Chạy lệnh trong guest vẫn cần credential PowerShell Direct hoặc Computer Use. |
| NOT RUN | Chạy EXE/cài/gỡ trên VM, SCM/ACL bản mới, kết thúc ứng dụng thử và thông báo, Windows resolver/trình duyệt, đo lại 60 phút, ma trận TASK-078 đầy đủ và Windows 10. |

## Dọn file 13/12/2026

- Chủ dự án đã duyệt. Đã xoá môi trường Python cũ, `__pycache__`, các gói cài cũ trong `dist/` và khoá thử cũ; giảm 109,8 MB. Đường dẫn gói cũ ở các mục trên chỉ còn giá trị lịch sử.
- Giữ trong `dist/`: bộ cài sạch, gói `installer-questions`, `task047-050-lab-apps`. Giữ nguyên `data/`, `.backup/`, `.git-paused`.
- `stage_agent_in_lab.ps1 -PreparedVmSetup` nay tự chọn gói mới nhất trong lượt. Phiếu TASK-084 thêm bước chép và khai báo `game-lab.exe`, `study-lab.exe`.
- Sắp xếp: 5 tài liệu nguồn ở thư mục gốc chuyển vào `tai-lieu-goc/`, đã sửa các chỗ nhắc tới; thêm sơ đồ thư mục trong `README.md` và `scripts/README.md`. Bộ cài đã đóng gói không đổi.
- `verify_task029_watchdog` từng FAIL một lần do làm tròn số thực khi đồng hồ chạy qua mốc 8192 giây; bài kiểm thử nay dùng giây nguyên.
- 31 checkpoint VM (khoảng 182 GB) giữ nguyên, xem lại sau TASK-084.

## Điện thoại và chứng chỉ lab

- `scripts/lab_phone_access.py`: cầu nối tạm từ mạng nhà tới máy chủ lab, tự tắt sau 60 phút. Thử trên loopback PASS (health, trang đăng nhập, tự đóng). Điện thoại thật NOT RUN.
- **Chứng chỉ lượt 18444 hết hạn 00:22 ngày 18/12/2026 (giờ Việt Nam).** Sau đó agent và trình duyệt không còn tin kết nối; TASK-084 cần xong trước hạn hoặc phải gia hạn chứng chỉ và cập nhật agent, phiếu chạy.

## Tiếp tục

Đã xong (12/12/2026): TASK-078, TASK-083 Done; sửa P2 Tray; hồi quy 72 verifier 70 PASS / 2 NOT RUN (031 chỉ VM, 032 thủ công) / 0 FAIL; README/LAB đã đính chính trạng thái cũ.

1. TASK-084 (còn lại duy nhất): một người khác làm theo `evidence/TASK-084-independent-run.md` (phiếu chạy + mẫu biên bản, bộ cài `69F4BEB4…87DC`, backend 18444 đang chạy), điền biên bản; chủ dự án xác nhận bàn giao. Khi có biên bản: đối chiếu, sửa tài liệu theo nhận xét, chuyển Done.
2. Tùy chọn: Windows 10 (TASK-004 theo nguyên văn đề bài). VM đã dọn file thử nghiệm ngày 12/12 (shortcut game-lab/study-lab, `int06-test-state`, `C:\ogk`); Tray và service đã chạy lại sau lần VM tự khởi động lại do Windows Update.
3. Hoãn theo yêu cầu chủ dự án (12/12): build gói agent mới (có "Khoá ngay") và cài vào VM, rồi nghiệm thu khoá/mở khoá thật (game-lab bị đóng, study-lab chạy, Tray báo, khởi động lại vẫn khoá). Trước đó, bấm "Khoá ngay" trên dashboard thật sẽ báo "máy của trẻ không áp dụng được". Lưu ý: gói sạch TASK-084 (`69F4BEB4…`) chưa có tính năng này.
4. Điều khiển VM: xem mục "Điều khiển VM và DNS" trong LAB_WINDOWS_VM.md (gõ từng phím, script qua Copy-VMFile, UAC cần PIN của chủ dự án).
