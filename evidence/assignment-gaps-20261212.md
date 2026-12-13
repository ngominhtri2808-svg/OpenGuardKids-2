# Bổ sung phần còn thiếu so với đề gốc — 12/12/2026

Nguồn đối chiếu: `tai-lieu-goc/MoTa_Doan_QLyViecSuDungPCCuaTre.docx`. Chủ dự án yêu cầu làm hết các mục rồi kiểm thử gộp một lần.

**Trạng thái 12/12/2026, 20:35: đã đóng gói và nâng cấp VM; ca 1–7 PASS, ca 10 PASS ngày 13/12/2026 sau khi sửa, ca 9 đạt một phần, ca 8 NOT RUN.**

| Yêu cầu | Đã làm | File chính |
| --- | --- | --- |
| F2: chặn ứng dụng theo tên và SHA-256 | Xét mọi tiến trình của tài khoản trẻ trong phiên console, không còn giới hạn `LabApps`. Luật có SHA-256 nhận cả file đổi tên; luật không có SHA-256 chỉ nhận theo tên file. Không bao giờ đóng thành phần giao diện Windows hoặc chính agent. | `app/windows_app_controller.py`, `app/application_identity.py`, `app/schemas/applications.py` |
| F3: thời lượng và top ứng dụng | Ghi tên mọi ứng dụng đang có tiêu điểm khi trẻ dùng máy, gồm ứng dụng Store. Không ghi đường dẫn hay tiêu đề cửa sổ. | `app/agent_runtime.py`, `app/windows_activity.py` |
| F2: chính sách mặc định 6–11 tuổi | Hồ sơ trẻ mới có sẵn chính sách ký theo nhóm. Phụ huynh đổi từng nhóm hoặc tắt ở trang Tên miền. Luật riêng của phụ huynh luôn thắng. | `app/category_filter.py`, `app/schemas/category_filter.py`, `catalogs/age_inappropriate_seed_v1.json` |
| NT6: miễn chặn trường học, cứu hộ | Phụ huynh nhập danh sách trên trang Tên miền; hồ sơ mới có sẵn `tongdai111.vn`. Miền con như `www` cũng được miễn. | `templates/parent_domains.html`, `app/dns_filter.py` |
| F3: `quota_warning`, `locked`, `override_granted` | Agent ghi một lần cho mỗi thay đổi; phụ huynh xem ở trang Lần chặn. | `app/agent_runtime.py`, `app/services/usage_reports.py` |
| NÊN CÓ: ngân sách nhóm | Hết ngân sách, trẻ có 60 giây lưu bài rồi ứng dụng của nhóm đó bị đóng. Giờ được cộng thêm cũng nới ngân sách. | `app/application_group_quota.py` |
| F4, NT5: nhật ký và minh bạch | Nhật ký có thêm thưởng giờ và yêu cầu đã trả lời; trẻ thấy mọi loại thay đổi. Tray có nút **Hôm nay em đã dùng gì?** mở báo cáo chỉ đọc. | `app/services/audit_log.py`, `app/routes/child_view.py`, `app/tray_agent.py` |
| F2, NT4: cửa sổ giải thích khi chặn | Cửa sổ luôn nổi trên cùng, ở lại đến khi trẻ bấm **Em đã hiểu**; nêu lý do và người đặt luật. Với trang web có thêm nút **Báo chặn nhầm**, mỗi miền hiện tối đa một lần trong 30 phút. Thông báo góc màn hình vẫn giữ. | `app/tray_agent.py`, `app/block_explanations.py` |
| F5: gỡ thiết bị | Nút **Gỡ máy** trên dashboard thu hồi token ngay, giữ báo cáo cũ, ghi nhật ký cho cả phụ huynh và trẻ. Máy đã gỡ ghép lại được bằng mã mới; luật và bộ đếm cũ trên máy bị xóa khi ghép lại. | `app/routes/parent_policies.py`, `app/agent_runtime.py`, `templates/parent_dashboard_real.html` |
| F4: Khoá ngay với nhiều máy | Máy ghép khi trẻ đang bị khoá cũng nhận lệnh khoá. | `app/services/commands.py`, `app/services/enrollment.py` |
| NT3: duyệt báo chặn nhầm | Bấm **Cho phép trang này** đưa trang vào danh sách luôn cho phép bằng một chính sách ký mới, có nhật ký. Trang mở cả khi hết giờ. Từ chối không đổi luật. | `app/routes/parent_policies.py`, `app/routes/request_responses.py`, `templates/parent_false_block_reports.html` |

Sửa kèm: khi xóa hồ sơ, nhật ký trả lời yêu cầu của trẻ trước đây còn sót lại trên máy chủ; nay được xóa cùng. Lời đồng ý ghép đôi nâng lên `device-pairing-v3` vì agent ghi tên mọi ứng dụng.

## Kiểm thử

- `scripts/verify_assignment_gaps.py`: PASS. Bài này dùng dữ liệu tổng hợp; tiến trình thật duy nhất bị đóng là bản sao `ping.exe` do chính bài thử mở.
- `scripts/verify_parent_followups.py`: PASS (khoá máy ghép sau; duyệt báo chặn nhầm, kể cả khi thiếu khóa ký thì báo cáo vẫn chờ duyệt).
- `scripts/verify_block_window_unpair.py`: PASS (cửa sổ Tk thật, cơ sở dữ liệu tạm, máy chủ ghép đôi giả lập).
- Nút Gỡ máy xem bằng dữ liệu demo ở 1200 px và 375 px: bố cục đúng, có hỏi xác nhận, không lỗi console.
- Hồi quy mã cuối: 80 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`) trong 82 bài.
- Hồi quy lượt trước: 81 bài: lượt gộp có 76 PASS, 3 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`). Ba bài lỗi (`managed_agent`, `task068_child_report`, `task078_loopback`) chạy lại riêng đều PASS sau khi bài thử được cập nhật. Giao diện được sửa song song trong lúc chạy, nên phải chạy lại toàn bộ trước khi đóng gói.
- Hồi quy trước đó: 80 bài: 78 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`). Lượt gộp đầu có hai bài lỗi vì dữ liệu thử cũ chưa tính sự kiện mới (`078_loopback`, `081_managed_reward`); đã sửa hai bài thử đó, chạy lại PASS. Không chạy lại toàn bộ sau khi sửa.
- Trang Tên miền xem bằng dữ liệu demo ở 1200 px và 375 px: bố cục đúng, không lỗi console.

## Giới hạn

- Hết giờ vẫn đóng ứng dụng thay vì khóa cả phiên Windows, theo quyết định đã duyệt ngày 11/12/2026.
- Nhóm **Chưa phân loại**: danh mục 240 mục chỉ chứa tín hiệu trừu tượng, không có miền cụ thể. Trang lạ vẫn mở được và hiện trong báo cáo để phụ huynh quyết định; agent không chặn chờ duyệt như bảng chính sách mô tả.
- Nhóm **Không phù hợp lứa tuổi**: danh mục gốc không có miền cụ thể và đề cấm đính kèm tên miền người lớn, nên chỉ có 10 miền mô phỏng `.example`. Phụ huynh tự nhập trang thật cần chặn.
- Luật theo nhóm nhận ứng dụng theo tên file, nên đổi tên file sẽ lách được.
- Trang đang mở có thể còn dùng được đến khi trình duyệt tra DNS lại. DNS IPv6 và DNS mã hóa chưa được lọc.
- Agent bản cũ không đọc được luật ứng dụng thiếu SHA-256. Phải nâng cấp agent trước khi chạy máy chủ bản mới. VM lab và backend 18444 đã chuyển sang bản mới theo đúng thứ tự này lúc 20:07–20:09.
- Máy đã gỡ áp dụng luật cũ cho đến khi kết nối lại máy chủ, tối đa 7 ngày theo quy tắc ngoại tuyến. Sau đó không còn giới hạn nào.
- Ghép lại máy đã gỡ: dừng service, chạy `python -m app.windows_service pair <origin> <mã ghim>` bằng PowerShell Administrator rồi nhập mã mới. Bộ cài không tự hỏi mã vì thấy máy từng ghép.
- Nếu máy đã ghép lại vào hồ sơ khác, sau này xóa hồ sơ cũ thì dashboard vẫn ghi "đang chờ thiết bị" cho lần ghép cũ. Dữ liệu cũ trên máy đã xóa lúc ghép lại.

## Kết quả trên VM (12/12/2026, 20:07–20:31)

Gói VM `assignment-gaps` `415C1F52BD08D41D456D013509E8D062E49BBF0E79E8E415CBC0B9E400593346`; checkpoint trước nâng cấp: `Before assignment-gaps upgrade 2026-12-12`. Nâng cấp exit 0, giữ ghép đôi, DNS tự bật sau 5 giây. Giờ lấy từ log văn bản trong VM và từ máy chủ. Ca 1–5 và 7 chạy trên bản đóng gói lúc 20:07; bản cuối (cài lúc 20:24) chỉ đổi tiêu đề cửa sổ nhắc giờ, và chạy ca 5, 6, 7 (ứng dụng), 9.

| Ca | Kết quả | Chi tiết |
| --- | --- | --- |
| 1. Chặn ứng dụng ngoài `LabApps` | PASS | Theo tên (`charmap.exe`): đóng sau 1,7 giây. Theo SHA-256, đã đổi tên thành `homework.exe`: 1,9 giây. |
| 2. Báo cáo ứng dụng | PASS | Máy chủ nhận `msedge.exe`, `notepad.exe`, `calculatorapp.exe` (Store) kèm thời lượng. |
| 3. Ngân sách nhóm Trò chơi | PASS | Hết 1 phút thử: nhắc, 60 giây lưu bài, rồi đóng; ứng dụng nhóm Học tập vẫn chạy. |
| 4. Lọc theo nhóm | PASS | Chặn `youtube.com`, `age-blocked-01.example`; mở `wikipedia.org`. Ngoài giờ: chặn `facebook.com`, vẫn mở trang trường học và cứu hộ. Kiểm bằng truy vấn DNS, chưa mở trang bị chặn trong Edge. |
| 5. Nút báo cáo trên Tray | PASS | Hiện thời lượng, top ứng dụng, top trang và các lần chặn. |
| 6. Chuyển khung giờ | PASS | Khung kết thúc 20:30:00, trò chơi đã đóng lúc 20:30:00,8 (ngưỡng 5 giây). |
| 7. Cửa sổ giải thích | PASS | Hiện cho ứng dụng và trang web, nêu lý do và người đặt luật. |
| 8. Gỡ máy rồi ghép lại | NOT RUN | Cắt ghép đôi hiện tại của chủ dự án và cần chủ dự án nhập mã mới. |
| 9. Duyệt báo chặn nhầm | PASS | Trẻ báo `example.net`, duyệt xong trang mở được cả ngoài giờ; Tray báo kết quả. Duyệt bằng route phụ huynh, chưa bấm nút trên trình duyệt. |
| 9. Ghép thêm máy khi đang khoá | NOT RUN | Cần máy thứ hai. Host PASS (`verify_parent_followups.py`). |
| 10. Khởi động lại VM: lọc web và khoá tự trở lại | PASS | 13/12/2026. Windows khởi động 02:09:40; service tự chạy, Tray tự mở 02:10:08, lọc web bật lại 02:10:16; trò chơi vẫn khoá. |
| 10. Trả DNS trước khi đăng nhập, gói `assignment-gaps` | CHƯA ĐẠT, đã sửa | Lúc 02:09:59 chưa đăng nhập, DNS còn `127.0.0.1`; được trả 02:10:09, khoảng 1 giây sau khi VM tự đăng nhập. Service đang chạy trong khoảng này; chưa đo việc phân giải tên miền trong 10 giây đó và chưa thử trường hợp máy dừng lâu ở màn hình đăng nhập. |
| 10. Trả DNS trước khi đăng nhập, gói `dns-shutdown` | PASS | Windows khởi động 02:28:07. Lúc 02:28:24, chưa đăng nhập, DNS đã là địa chỉ gốc và tra tên miền được. VM tự đăng nhập 02:28:33, lọc web bật lại 02:28:45. |

Lỗi tìm thấy khi chạy VM, đã sửa trong gói cuối:

- Tray tự thoát nếu thanh tác vụ Windows bận trong chốc lát. Nay thử lại tối đa 15 giây rồi mới dừng (`scripts/verify_tray_icon_thread.py`).
- Cửa sổ nhắc giờ của nhóm ghi "đã được đóng" trong khi còn thời gian. Nay ghi "sắp hết giờ" (`scripts/verify_block_window_unpair.py`; chưa xem lại trên VM).

Luật thử đã gỡ: chính sách phiên bản 11 trùng nội dung bản gốc, trò chơi được khoá lại như trước khi thử.

## Bổ sung ngày 13/12/2026: trả DNS khi tắt máy, độ trễ khoá, máy chủ tự chạy

- **Trả DNS:** service nhận tín hiệu tắt máy của Windows và trả DNS ngay. Khi trả DNS, service gọi thẳng API Windows và chỉ đảo đúng thay đổi của chính nó (`127.0.0.1`, đúng máy, đúng card trong bản sao lưu); trường hợp khác vẫn do `lab_dns.ps1` xử lý. File: `app/dns_switch.py`, `app/windows_service.py`, `scripts/verify_dns_switch.py`.
- **Khoá ngay (ngưỡng 5 giây): PASS.** Từ lúc gọi route khoá của phụ huynh đến lúc `game-lab.exe` đóng trên VM: 1,0 / 2,0 / 2,1 / 1,8 / 1,1 giây. Riêng lệnh tới máy và được xác nhận: 0,11–0,57 giây qua 8 lượt. So giờ giữa host và VM dựa vào đồng bộ giờ của Hyper-V. Gọi bằng route máy chủ, chưa bấm nút trên trình duyệt. Số 12 giây ở `manual-lock-ui-vm.md` là lượt đo thô trước đó.
- **Máy chủ 18444 tự chạy:** tác vụ `OpenGuard Kids Lab Backend` chạy khi chủ dự án đăng nhập Windows, không cần quyền quản trị. Tắt ngang tiến trình máy chủ: tự chạy lại sau 13 giây. Khởi động lại máy host: NOT RUN. File: `scripts/lab_backend_autostart.ps1`.
- **Gói:** VM `dns-shutdown` `9D707554A4037E48A0E78D1EFC84216D2CE6E7D92B424EFB5B2439BF6A91FF84`, đã cài lúc 02:23, exit 0, giữ ghép đôi. Checkpoint: `Before dns-shutdown upgrade 2026-12-13`. Bộ cài sạch `0DC1354402C30EAA5DE2A2DC4E80E78E6F2F104EB50DDF18D93E277BB306A733`.
- **Hồi quy:** 80 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`). Một phiên khác sửa giao diện phụ huynh trong lúc chạy nên kết quả không bao trùm các sửa đổi giao diện đó.

## Cài sạch trên VM, 13/12/2026 (người phát triển chạy thử, không thay cho TASK-084)

Checkpoint: `Before TASK-084 clean install 2026-12-13`. Bộ cài `0DC13544…A733`. Chủ dự án nhập PIN và mã ghép đôi. Log trong VM: `C:\Users\Public\Documents\TASK-084\clean.log`.

| Bước | Kết quả | Ghi nhận |
| --- | --- | --- |
| Gỡ bản cũ bằng `uninstall_agent.ps1` | PASS | Service và tác vụ Tray không còn, DNS từ `127.0.0.1` về địa chỉ gốc, tra tên miền được. Mã và dữ liệu cũ đổi tên thành `OpenGuardKids-before-TASK-084`. |
| Chạy EXE cài sạch và ghép đôi | PASS | Exit 0, không để lại thư mục tạm. Service LocalSystem, tự khởi động; Tray quyền thường. Chủ dự án đã gỡ máy cũ trên dashboard rồi ghép lại vào cùng hồ sơ trẻ. |
| Chạy lần đầu | PASS | Lọc web bật sau 5 giây, Tray hiện thời gian còn lại, policy v11 đồng bộ. |
| Khoá ngay | PASS | Trò chơi đóng sau 2,2 giây; mở khoá dùng lại được. Gọi qua route máy chủ. |
| Khởi động lại VM | PASS | Windows 02:45:42, service 02:45:51, Tray 02:45:58, lọc web bật, kết nối lại máy chủ. |
| Chặn web trên bản cài sạch | NOT RUN | Chỉ xác nhận tên miền được phép vẫn trả lời. |

Ghi nhận khi thử:

- Bộ cài hỏi 5 mục đầu bằng tên tham số tiếng Anh (`ChildAccount`, `ServerOrigin`, `CertificatePin`, `PolicyTrustFile`, `PythonExecutable`) và cần mã ghim 64 ký tự; nhập sai là phải chạy lại. Đã sửa, xem mục dưới.
- Gỡ máy cuối cùng của trẻ thì lệnh khoá trước đó hết hiệu lực, máy ghép sau đó ở trạng thái mở. Đúng thiết kế và có trong `verify_parent_followups.py`.
- Ghép lại sau khi cài sạch thì thời gian dùng trong ngày tính lại từ đầu trên máy đó. Cài và gỡ cần quyền quản trị.
- Mở `https://172.30.80.1:18444/` trả 404. Đã sửa trong `app/main.py`: chuyển tới trang phụ huynh. Mười bài kiểm thử liên quan PASS; chưa chạy lại toàn bộ hồi quy.

## Bộ cài sạch hỏi bằng tiếng Việt, 13/12/2026

- Tự tìm Python trong Program Files và hai file công khai đặt cạnh bộ cài. Tính mã chứng chỉ từ file, hiện theo nhóm 8 ký tự để người cài đối chiếu, rồi so với chứng chỉ máy chủ đưa ra; khác nhau thì không nhận.
- Kiểm tra từng câu trả lời và hỏi lại khi sai. Có bước xem lại trước khi cài. Mã ghép sai, đã dùng hoặc hết hạn được nhập lại ngay, không phải cài lại.
- Máy đã ghép đôi thì bộ cài sạch dừng ngay từ đầu. Thông báo cuối hướng dẫn khởi động lại máy.
- File: `scripts/setup_questions.ps1` (mới), `scripts/install_agent.ps1`, `scripts/AgentSetup.cs`, `scripts/build_agent_package.py`, `app/agent_runtime.py`, `scripts/verify_setup_questions.py` (mới).
- Gói: cài sạch `25ED1481E3F3CD45A1BEBFBDE63CC57E054AEB44CAA88D32B2159498D94022BD`; cập nhật VM `installer-questions` `674D145B5428B36463B19FBE2366392E5A69AC758691A62FC0C15C7C5FE9EE5F`.
- Hồi quy mã cuối: 81 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`).

Kết quả cài trên VM (checkpoint `Before installer-questions 2026-12-13`, log `questions.log`):

| Bước | Kết quả | Ghi nhận |
| --- | --- | --- |
| Gỡ bản cũ | PASS | Service, tác vụ Tray và hai thư mục không còn; DNS về địa chỉ gốc. |
| Câu hỏi cài đặt | PASS | Tự nhận `OpenGuardLab`, Python và hai file; mã chứng chỉ khớp. Tên tài khoản sai và địa chỉ thiếu cổng đều được báo và hỏi lại. |
| Dừng giữa chừng rồi chạy lại | PASS | Lần đầu dừng ở bước ghép do Ctrl+C (exit 1), lộ hai lỗi hiển thị đã sửa. Chạy lại bản sửa trên bản cài dở: cài tiếp được. Thông báo dừng mới chưa xem lại trên VM. |
| Ghép đôi | PASS | Mã giả và mã thiếu ký tự được hỏi lại; chủ dự án nhập mã đúng, exit 0 lúc 03:20:53. |
| Chạy lần đầu | PASS | Service chạy, Tray hiện, lọc web bật sau 5 giây. |
| Khoá ngay từ trình duyệt | PASS | Chủ dự án bấm trên dashboard trước khi agent khởi động; agent nhận lệnh khi kết nối, trò chơi bị đóng trong khoảng 2 giây ở mỗi lần mở, có cửa sổ giải thích. |
| Ghép máy khi đang khoá | NOT RUN | Máy cũ đã được gỡ và trò chơi đang mở lúc ghép. |
| Chặn một trang web cụ thể | NOT RUN | `age-blocked-01.example` không có địa chỉ trả về, nhưng miền này vốn không tồn tại nên chưa chứng minh được. |
| Khởi động lại VM | PASS | Service chạy từ 03:25:24, trước khi đăng nhập. Chủ dự án đăng nhập 03:38:45; Tray tự mở ngay sau đó, DNS trỏ về lọc web, khoá còn hiệu lực và trò chơi bị đóng. |
