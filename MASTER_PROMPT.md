# OPENGUARD KIDS — CONTINUE EXISTING PROJECT TO FINAL PRODUCT

## 1. Nhiệm vụ chính

Hãy đóng vai Senior Software Engineer, Windows System Engineer, Network Engineer, Full-stack Developer, Security Engineer và QA Engineer.

Bạn đang tiếp tục một dự án OpenGuard Kids đã được phát triển qua TASK-001 đến TASK-082.

Đây KHÔNG phải dự án mới.

Không xây dựng lại từ đầu.

Không thay thế toàn bộ kiến trúc hiện tại.

Nhiệm vụ của bạn là hoàn thiện những phần còn thiếu, tích hợp các module đã có thành sản phẩm thống nhất, kiểm thử thực tế và chuẩn bị bàn giao để tôi trực tiếp sử dụng.

Mục tiêu cuối cùng: tôi có thể khởi chạy server, đăng nhập dashboard, cài Agent trên máy ảo Windows 11, ghép nối thiết bị và kiểm thử toàn bộ chức năng thực tế.

## 2. Đọc và kế thừa toàn bộ công việc hiện tại

Trước khi sửa code, hãy đọc:

- README.md.
- Checklist_OpenGuard_Kids.md.
- tai-lieu-goc/Checklist_OpenGuard_Kids.docx.
- tai-lieu-goc/01_Pham_vi_du_an.md.
- tai-lieu-goc/02_Quy_tac_an_toan_va_thu_nghiem.md.
- LAB_WINDOWS_VM.md.
- PRIVACY.md.
- Toàn bộ thư mục decisions/.
- Toàn bộ thư mục evidence/.
- Toàn bộ source code app/.
- Toàn bộ templates/.
- Toàn bộ static/.
- Toàn bộ scripts/.
- Toàn bộ catalogs/.
- Tài liệu đề bài gốc nếu có trong workspace.

Kiểm tra trạng thái Git hiện tại, bao gồm tình trạng .git-paused nếu tồn tại.

Không tự ý khôi phục, xóa hoặc ghi đè metadata Git.

Không làm mất công việc chưa commit.

Không đọc nội dung secrets hoặc in private key, token, mật khẩu và dữ liệu nhạy cảm ra terminal hay báo cáo.

Bỏ qua virtualenv, cache, dependencies đã cài và các file sinh tự động khi audit source code.

## 3. Đánh giá lại tiến độ thực tế

Checklist hiện tại ghi 84 TASK, trong đó 46 Done, 9 In Progress và 29 Not Started. Tuy nhiên, dữ liệu này có thể đã lỗi thời.

Hãy đối chiếu từng TASK với:

- Source code thực tế.
- Decision tương ứng.
- Evidence tương ứng.
- Script verifier.
- Kết quả kiểm thử gần nhất.
- Khả năng hoạt động end-to-end.

Phân biệt rõ:

- Đã viết code.
- Đã kiểm thử logic.
- Đã kiểm thử bằng fixture.
- Đã kiểm thử tích hợp.
- Đã kiểm thử trên Windows thật hoặc VM.
- Đã thực sự đáp ứng tiêu chí nghiệm thu.

Không đánh dấu Done chỉ vì tồn tại file source code hoặc verifier.

Cập nhật Checklist_OpenGuard_Kids.md theo kết quả xác minh.

Tạo PROGRESS.md và FINAL_ACCEPTANCE.md nếu chưa tồn tại.

Không tạo lại hệ thống quản lý TASK nếu checklist hiện tại đã đáp ứng.

## 4. Giữ nguyên kiến trúc hiện tại

Tiếp tục sử dụng:

- Python.
- FastAPI.
- SQLAlchemy.
- SQLite WAL.
- Uvicorn.
- Jinja2.
- HTML/CSS/JavaScript.
- pywin32.
- psutil.
- WebSocket.
- Các module security hiện tại.
- Các script verifier hiện tại.

Không chuyển sang React, Next.js, PostgreSQL hoặc công nghệ khác chỉ vì muốn viết lại dự án.

Chỉ refactor khi cần thiết để tích hợp hoặc sửa lỗi.

## 5. Ưu tiên cao nhất: tích hợp Windows Agent thành sản phẩm thật

Kiểm tra các file:

- app/windows_service.py.
- app/policy_lab_agent.py.
- app/tray_agent.py.
- app/local_channel.py.
- app/local_store.py.
- app/heartbeat_client.py.
- app/command_client.py.
- app/policy_sync.py.
- app/offline_policy.py.
- app/event_sync.py.

Hiện tại windows_service.py vẫn có dấu hiệu là service shell dành cho prototype và sử dụng demo policy.

policy_lab_agent.py đã có các luồng ghép nối, tải policy, đồng bộ và nhận lệnh nhưng chưa chứng minh thực thi đầy đủ chính sách trên Windows.

Hãy tích hợp những module hiện tại thành một Agent thống nhất.

Yêu cầu:

- Windows Service chạy nghiệp vụ thực tế trong phạm vi máy lab được phép.
- Tray UI chạy trong phiên người dùng.
- Service và Tray UI sử dụng trạng thái nhất quán.
- Không tạo hai Agent độc lập xử lý cùng một policy hoặc quota.
- Ghép nối thiết bị một lần.
- Lưu trạng thái thiết bị an toàn.
- Tự tải policy sau khi khởi động.
- Heartbeat mỗi 60 giây.
- Đồng bộ policy version.
- Xác minh chữ ký policy.
- Nhận lệnh WebSocket.
- Thực thi lệnh hợp lệ.
- Phản hồi trạng thái thực thi thực tế.
- Tiếp tục hoạt động phù hợp khi mất mạng.
- Đồng bộ lại khi có mạng.
- Hỗ trợ thu hồi thiết bị.
- Hỗ trợ xóa dữ liệu cục bộ.
- Hiển thị trạng thái kết nối thật.

Tận dụng code hiện có trong policy_lab_agent.py thay vì viết lại toàn bộ.

Không sử dụng demo policy trong luồng Agent thực tế.

Không triển khai giám sát ẩn, chống gỡ kiểu mã độc hoặc cơ chế vô hiệu hóa bảo mật Windows.

Chỉ thực thi trên tài khoản lab tiêu chuẩn được chỉ định.

Nếu Tray UI không thể hiển thị, phải dừng hoạt động giám sát và thực thi theo nguyên tắc minh bạch của đề bài.

## 6. Hoàn thiện F1 — Quản lý thời gian thực tế

Kiểm tra và tích hợp:

- app/daily_quota.py.
- app/weekly_schedule.py.
- app/usage_counter.py.
- app/windows_activity.py.
- app/time_warnings.py.
- app/save_grace.py.
- app/clock_guard.py.
- app/application_group_quota.py.

Các module này phải được kết nối vào vòng đời Agent thực tế.

Hoàn thiện:

- Đếm thời gian sử dụng thật.
- Quota ngày thường và cuối tuần.
- Lịch tuần 7 × 48.
- Nhận biết phiên Windows bị khóa.
- Nhận biết idle trên 5 phút.
- Không tính thời gian không sử dụng.
- Hiển thị countdown thật trên Tray UI.
- Cảnh báo 10, 5 và 1 phút.
- Ân hạn 60 giây.
- Khóa phiên sử dụng khi hết thời gian.
- Hiển thị lý do khóa.
- Xin thêm giờ.
- Cộng giờ sau khi phụ huynh phê duyệt.
- Duy trì quota qua restart.
- Chống tăng quota khi chỉnh lùi đồng hồ.
- Đồng bộ quota giữa Service, Tray UI và Dashboard.

Đặc biệt, lệnh add_time_15m không được chỉ cộng vào lab quota cache. Phải tác động đến bộ đếm và chính sách thực tế.

Lệnh mở khóa phải tuân thủ cơ chế xác thực Windows, không tự động bỏ qua màn hình đăng nhập hoặc mật khẩu hệ điều hành.

Không khóa tiến trình hệ thống hoặc làm mất quyền tiếp cận dịch vụ an toàn thiết yếu.

## 7. Hoàn thiện TASK-077

Đọc:

- decisions/TASK-077-time-demo-acceptance.md.
- evidence/TASK-077-time-demo-acceptance.md.
- Các evidence TASK-043 đến TASK-048.

Hiện tại TASK-077 vẫn In Progress.

Hoàn thành các phần còn thiếu:

- Kiểm thử quota 3 phút.
- Kiểm thử khóa phiên Windows.
- Kiểm thử lịch tuần và độ trễ khóa.
- Kiểm thử cảnh báo.
- Kiểm thử ân hạn.
- Kiểm thử thời gian sử dụng thực tế trong 60 phút.
- Đo sai số bằng đồng hồ độc lập.
- Xác minh sai số không vượt quá ±30 giây mỗi giờ.
- Kiểm thử idle và lock state.
- Kiểm tra cơ chế chống chỉnh lùi đồng hồ.

Giữ lại quyết định đã được chủ dự án phê duyệt về phạm vi mô phỏng TASK-048.

Nếu không thể kiểm thử trên Windows trong môi trường hiện tại, chuẩn bị script và hướng dẫn để tôi chạy trên Hyper-V VM.

Không báo PASS khi chưa có bằng chứng.

## 8. Hoàn thiện F2 — App Controller thực tế

Kiểm tra:

- app/application_identity.py.
- app/application_enforcement.py.
- app/block_explanations.py.
- app/classification_policy.py.

Tích hợp với Windows Agent.

Yêu cầu:

- Nhận policy ứng dụng từ server.
- Áp dụng allowlist/blocklist.
- Nhận diện tên tiến trình.
- Nhận diện SHA-256.
- Nhận diện ứng dụng đã đổi tên.
- Thực thi quy tắc trên ứng dụng thử nghiệm an toàn.
- Hiển thị lý do bị chặn.
- Hiển thị người đặt quy tắc.
- Ghi sự kiện blocked_app.
- Đồng bộ sự kiện về server.
- Hiển thị trong báo cáo phụ huynh và trẻ.

Không kết thúc tiến trình hệ thống, ứng dụng bảo mật hoặc ứng dụng ngoài phạm vi tài khoản lab được quản lý.

## 9. Hoàn thiện DNS Proxy thực tế

Kiểm tra:

- app/dns_filter.py.
- app/safe_search.py.
- app/safe_search_dns.py.
- app/safety_exceptions.py.
- app/classification_policy.py.
- catalogs/.

TASK-075 đã có kết quả 50/50 chặn thành công và 0/20 dương tính giả, nhưng chỉ trong môi trường loopback với mock upstream.

Không xem kết quả này là bằng chứng DNS filtering đã hoạt động trên trình duyệt Windows thật.

Hoàn thiện:

- DNS Proxy tại 127.0.0.1:53.
- Tích hợp policy đã ký từ server.
- Áp dụng allowlist/blocklist.
- Chặn tên miền con.
- SafeSearch.
- Danh sách miễn chặn.
- Hiển thị lý do bị chặn.
- Báo cáo chặn nhầm.
- Đồng bộ sự kiện.

Chuẩn bị quy trình cấu hình DNS Windows trên máy ảo được phép, sao lưu cấu hình ban đầu và khôi phục khi dừng hoặc gỡ Agent.

Không tự thay đổi DNS trên máy host của tôi.

Không giả mạo HTTPS, không TLS interception.

Không vô hiệu hóa Windows Defender.

Giữ phạm vi TASK-076 đã thống nhất về DoH; ghi rõ giới hạn thực tế, không tuyên bố đã chặn được DoH nếu chưa chứng minh.

Tận dụng bộ phân loại 240 mục hiện có, không tạo lại dữ liệu phân loại không cần thiết.

## 10. Hoàn thiện TASK-078 — Integration Acceptance

Đây là TASK cần ưu tiên đặc biệt.

Đọc kỹ:

- decisions/TASK-078-integration-acceptance.md.
- evidence/TASK-078-integration-acceptance.md.
- scripts/verify_local_agent_integration.py.
- Các script liên quan TASK-078.

Theo evidence ngày 10/12/2026, đã có một số kết quả:

- Enrollment qua HTTPS.
- Replay mã ghép bị từ chối HTTP 409.
- Policy cache tồn tại sau khi dừng lab agent.
- Policy version 25 cập nhật lên 26 trong 15,26 giây sau reconnect.
- Lệnh cộng 15 phút được nhận dưới 1 giây.
- Outbox drain sau reconnect.
- Tray nhận phản hồi của phụ huynh cho yêu cầu thêm giờ và báo cáo chặn nhầm.

Tuy nhiên, còn thiếu các bằng chứng tích hợp quan trọng.

Hãy hoàn thành:

### INT-01

- Đối chiếu thiết bị sau ghép nối giữa Tray UI, Agent và Dashboard.
- Kiểm tra trạng thái online/offline.
- Kiểm tra mã ghép hết hạn và dùng lại.

### INT-02

- Khởi động lại Agent.
- Khởi động lại VM nếu được phép.
- Xác minh policy cache được Service chính thức nạp và thực thi.
- Không chỉ kiểm tra file cache tồn tại.

### INT-03

- Kiểm thử lệnh cộng giờ, khóa và mở khóa.
- Đo thời gian thực thi.
- Lưu ACK applied.
- Kiểm tra trạng thái lệnh trên server.
- Kiểm tra chống thực thi lặp sau restart.
- Xác minh cộng giờ tác động vào countdown thật.

### INT-04

- Ngắt kết nối mạng trên VM được phép.
- Kiểm tra policy vẫn được thực thi offline.
- Ghi sự kiện vào outbox.
- Kết nối lại.
- Kiểm tra ACK accepted/duplicates.
- Đối chiếu độc lập event_batch_keys và usage_events.
- Xác minh sự kiện chỉ được ghi đúng một lần.

Không chỉnh sửa device_id của sự kiện thật để làm cho kiểm thử thành công. Dùng enrollment và dữ liệu kiểm thử nhất quán.

### INT-05

- Xin thêm giờ.
- Duyệt yêu cầu.
- Từ chối yêu cầu.
- Báo cáo chặn nhầm.
- Đồng ý xem lại.
- Từ chối báo cáo.
- Kiểm tra phản hồi trên Tray UI.
- Kiểm tra trạng thái còn tồn tại sau khi tải lại portal.
- Đo độ trễ thực tế.
- Kiểm tra báo cáo sử dụng thật.

### INT-06

- Tạo child test dùng một lần.
- Tạo dữ liệu kiểm thử.
- Yêu cầu xóa toàn bộ dữ liệu.
- Xác minh server đã xóa.
- Xác minh local cache đã xóa.
- Kiểm tra khi Agent offline.
- Ngăn dữ liệu đã xóa được đồng bộ trở lại.

### INT-07

- Kiểm thử watchdog minh bạch tích hợp.
- Kiểm tra Service và Tray UI.
- Xác minh hành vi khi Tray UI không còn hiển thị.
- Không cho phép Agent tiếp tục giám sát ẩn.

Cập nhật evidence/TASK-078-integration-acceptance.md bằng kết quả thực tế.

Không đánh dấu TASK-078 Done nếu vẫn còn tiêu chí bắt buộc chưa đạt.

## 11. Hoàn thiện Dashboard thành giao diện sản phẩm thật

Kiểm tra:

- app/dashboard_demo.py.
- app/routes/auth.py.
- app/routes/parent_policies.py.
- app/routes/parent_usage_reports.py.
- app/routes/parent_audit.py.
- app/routes/request_responses.py.
- app/routes/false_block_reports.py.
- app/routes/reward_tasks.py.
- templates/.
- static/css/app.css.

Hiện tại dự án có nhiều giao diện demo và giao diện kết nối dữ liệu thật.

Hãy rà soát toàn bộ và thống nhất thành một Dashboard chính thức.

Giữ thiết kế hiện tại của OpenGuard Kids nếu đã phù hợp.

Tham chiếu website https://mmt-ogk.vercel.app/login nếu cần và có quyền truy cập.

Không xây dựng lại toàn bộ giao diện từ đầu.

Hoàn thiện:

- Login.
- Register.
- Logout.
- Hiện/ẩn mật khẩu.
- Form validation.
- Dashboard tổng quan.
- Hồ sơ trẻ.
- Quản lý thiết bị.
- Ghép nối Agent.
- Quota.
- Lịch tuần.
- Quản lý ứng dụng.
- Quản lý website.
- Báo cáo sử dụng.
- Top 10 ứng dụng.
- Top 10 tên miền.
- Yêu cầu thêm giờ.
- Báo cáo chặn nhầm.
- Audit log.
- Nhiệm vụ thưởng giờ.
- TOTP.
- Quyền riêng tư.
- Hướng dẫn cài Agent.

Tất cả trang chính thức phải sử dụng database và API thật.

Không lấy demo-child, demo-device, demo-only-token hoặc số liệu mẫu làm dữ liệu thật.

Giữ dashboard_demo.py riêng nếu vẫn cần preview giao diện, nhưng không sử dụng nó làm entrypoint sản phẩm chính thức.

Hiển thị empty state khi chưa có dữ liệu.

Không báo thiết bị online hoặc lệnh đã thực thi nếu chưa có dữ liệu xác nhận.

Đảm bảo responsive trên điện thoại và máy tính.

Kiểm tra mọi nút bấm, form và liên kết.

## 12. Hoàn thiện xác thực hiện tại

Dự án đã có:

- Argon2id.
- Account lockout.
- Session.
- CSRF.
- Rate limiting.
- Parent registration.
- Parent login.
- TOTP.

Không viết lại hệ thống xác thực nếu không cần thiết.

Kiểm tra lại toàn bộ luồng và sửa lỗi.

Hoàn thiện giao diện TOTP, QR thiết lập và hướng dẫn sử dụng ứng dụng xác thực nếu chưa đầy đủ.

Kiểm thử:

- Bật TOTP.
- Đăng nhập có TOTP.
- Nhập sai mã.
- Mã hết hạn.
- Replay.
- Tắt TOTP.
- Thu hồi phiên.

Hiện tại email chưa được xác minh và khôi phục mật khẩu đang dùng công cụ quản trị lab.

Giữ cơ chế khôi phục hiện tại nếu phù hợp phạm vi đồ án.

Nếu bổ sung quên mật khẩu, phải có cơ chế khôi phục an toàn thực tế, không tạo nút hoặc thông báo gửi email giả.

Không tự tích hợp SMS OTP hoặc dịch vụ bên thứ ba trái với quy định quyền riêng tư.

## 13. Hoàn thiện báo cáo và dữ liệu thật

Kiểm tra:

- app/services/usage_reports.py.
- app/services/event_ingestion.py.
- app/services/event_batches.py.
- app/services/retention.py.
- app/services/child_data_deletion.py.
- app/services/audit_log.py.

Kết nối dữ liệu phát sinh từ Agent thật với báo cáo.

Kiểm tra:

- Báo cáo ngày.
- Báo cáo tuần.
- Top ứng dụng.
- Top tên miền.
- Số lần bị chặn.
- Yêu cầu của trẻ.
- Báo cáo dành cho trẻ.
- Audit log.
- Xóa dữ liệu sau 90 ngày.
- Xóa toàn bộ dữ liệu theo yêu cầu.

Không suy diễn thời lượng duyệt web chỉ từ số lượt DNS query.

Không thu thập URL đầy đủ, tiêu đề cửa sổ, nội dung phím gõ, ảnh chụp màn hình, tin nhắn hoặc tài liệu.

Đảm bảo PRIVACY.md phản ánh đúng dữ liệu được thu thập.

## 14. Kiểm tra lại bảo mật

Tận dụng các module security hiện tại.

TASK-079 đã ghi nhận 16/16 verifier PASS. Hãy chạy lại sau khi tích hợp Agent và Dashboard.

Kiểm tra đặc biệt:

- Authentication.
- Authorization.
- Ownership query.
- IDOR.
- CSRF.
- TLS.
- Certificate pinning.
- Token expiration.
- Refresh token rotation.
- Device revocation.
- AES-GCM.
- Policy signature.
- Policy replay.
- ACL.
- Local IPC authentication.
- Tray visibility watchdog.

Không làm yếu cơ chế bảo mật để test dễ PASS.

Không hardcode secrets.

Không lưu token, mật khẩu hoặc private key vào source code.

Kiểm tra .gitignore để loại trừ:

- Virtualenv.
- .local-certs/.
- Private key.
- Database thật.
- Token.
- .env.
- Log nhạy cảm.
- File cache.
- File backup chứa dữ liệu cá nhân.

Nếu phát hiện khóa bí mật đã được chia sẻ hoặc commit, ghi rõ cần thu hồi/thay thế và yêu cầu tôi xác nhận trước khi thực hiện thao tác có thể làm mất khả năng truy cập dữ liệu cũ.

## 15. Hoàn thiện bộ cài Agent

Hiện tại tôi muốn có sản phẩm dễ cài đặt để trực tiếp test, thay vì phải chạy nhiều lệnh thủ công.

Tạo hoặc hoàn thiện:

- Script cài Agent.
- Script khởi động Agent.
- Script dừng Agent.
- Script gỡ Agent.
- Script khôi phục DNS.
- Script kiểm tra trạng thái.
- Script khởi động server.

Nếu khả thi, đóng gói Windows Agent thành EXE bằng PyInstaller và bộ cài bằng Inno Setup hoặc công cụ phù hợp.

Bộ cài cần:

- Hiển thị rõ phạm vi hoạt động.
- Nhập địa chỉ server.
- Nhập mã ghép nối.
- Kiểm tra kết nối HTTPS.
- Hiển thị lỗi cụ thể.
- Cài Service và Tray UI.
- Có chức năng gỡ cài đặt.
- Khôi phục cấu hình mạng ban đầu.

Không tự động cài Service hoặc thay đổi DNS trên máy host khi chưa được tôi cho phép.

Chỉ thực hiện thử nghiệm có tác động hệ thống trong VM Windows được cấp phép.

Nếu chưa thể build EXE, bàn giao script cài đặt hoàn chỉnh và ghi rõ blocker.

## 16. Hoàn thiện môi trường chạy

Tôi đang sử dụng môi trường Windows và Hyper-V VM.

Giữ cấu hình phù hợp với môi trường hiện tại.

Loại bỏ sự phụ thuộc không cần thiết vào đường dẫn tuyệt đối như G:\open trong script chạy sản phẩm.

Sử dụng đường dẫn tương đối hoặc cấu hình linh hoạt.

Chuẩn bị:

- Cấu hình môi trường mẫu.
- Hướng dẫn tạo virtualenv.
- Khởi tạo database.
- Khởi tạo secrets an toàn.
- Cấu hình HTTPS.
- Cấu hình địa chỉ server.
- Cấu hình certificate trust.
- Health check.
- Kiểm tra kết nối giữa host và VM.
- Backup và restore.
- Hướng dẫn xử lý lỗi.

Không tạo lại khóa mã hóa mỗi lần khởi động.

Không xóa hoặc ghi đè database hiện tại.

Tách dữ liệu test và dữ liệu thật.

Nếu cần deploy Dashboard lên Vercel, kiểm tra kiến trúc thực tế trước. Không chuyển SQLite hoặc WebSocket server dài hạn sang môi trường không phù hợp.

Ưu tiên hệ thống LAN/VM hoạt động ổn định trước khi triển khai Internet.

## 17. Phạm vi Windows 10 và Windows 11

README hiện tại ghi rằng chủ dự án đã chọn Windows 11 x64 làm phạm vi hoàn thành bản hiện tại ngày 08/12/2026.

Hãy giữ quyết định này cho bản hiện tại.

Tuy nhiên, đề bài gốc yêu cầu Windows 10/11.

Vì vậy:

- Ưu tiên hoàn thành Windows 11 trước.
- Không tuyên bố tương thích Windows 10 nếu chưa kiểm thử.
- Ghi rõ Windows 10 là phạm vi nghiệm thu còn thiếu so với đề bài gốc.
- Chuẩn bị hướng dẫn kiểm thử Windows 10 sau nếu cần.

## 18. Chạy kiểm thử toàn bộ

Tận dụng các verifier hiện có trong scripts/.

Không viết lại toàn bộ bộ kiểm thử nếu không cần.

Tạo một test runner tổng hợp để chạy các verifier an toàn theo nhóm.

Phân loại:

- Unit/logic.
- API.
- Database.
- Security.
- Network.
- Windows integration.
- UI.
- End-to-end.
- Manual acceptance.

Không chạy tự động các test có khả năng khóa máy, thay đổi DNS, thay đổi đồng hồ hoặc tác động Windows Service trên host khi chưa được cấp phép.

Đối với test cần VM, tạo runbook riêng.

Sau mỗi lần sửa lỗi:

- Chạy test liên quan.
- Chạy regression test.
- Ghi nhận kết quả.
- Cập nhật evidence.
- Cập nhật checklist.

Phân biệt PASS, FAIL, NOT RUN và BLOCKED.

Không sử dụng kết quả cũ làm kết quả kiểm thử mới.

## 19. Thứ tự triển khai bắt buộc

PHASE 1: Audit repository và cập nhật tiến độ 84 TASK.

PHASE 2: Tích hợp policy_lab_agent.py với Windows Service và Tray UI.

PHASE 3: Tích hợp Screen-time Counter, quota, lịch tuần và enforcement.

PHASE 4: Tích hợp App Controller và DNS Proxy.

PHASE 5: Hoàn thiện TASK-077 và TASK-078.

PHASE 6: Hoàn thiện Dashboard chính thức và dữ liệu thật.

PHASE 7: Kiểm tra lại authentication, TOTP và bảo mật.

PHASE 8: Hoàn thiện bộ cài và script chạy sản phẩm.

PHASE 9: Kiểm thử end-to-end và sửa lỗi.

PHASE 10: Cập nhật tài liệu, checklist và bàn giao.

Có thể thay đổi thứ tự nếu phát hiện phụ thuộc kỹ thuật, nhưng phải ghi rõ lý do.

Ưu tiên tích hợp các chức năng đã có trước khi bổ sung tính năng mới.

Không dành quá nhiều thời gian chỉnh giao diện trong khi Agent chưa thực thi được policy.

## 20. Chế độ làm việc tự chủ

Hãy trực tiếp:

- Đọc code.
- Chỉnh sửa code.
- Tạo file cần thiết.
- Chạy terminal.
- Chạy verifier.
- Phân tích lỗi.
- Sửa lỗi.
- Kiểm thử lại.
- Cập nhật tài liệu.

Không chỉ đưa ra kế hoạch.

Không dừng lại sau audit.

Không yêu cầu tôi thực hiện thủ công các thao tác an toàn mà bạn có thể tự thực hiện.

Chỉ hỏi tôi khi cần:

- Quyền truy cập.
- Secrets.
- Thông tin VM.
- Quyết định thay đổi phạm vi.
- Thao tác có nguy cơ ảnh hưởng hệ thống thật.

Nếu gặp blocker, ghi lại và tiếp tục các công việc độc lập còn lại.

Nếu phiên làm việc sắp kết thúc, cập nhật PROGRESS.md để phiên tiếp theo tiếp tục chính xác từ vị trí đang làm.

## 21. Definition of Done

Sản phẩm chỉ được xem là hoàn thành bản hiện tại khi:

- Dashboard sử dụng dữ liệu thật.
- Backend hoạt động ổn định.
- Windows Agent thực thi policy thật trên VM được phép.
- Quota và lịch tuần hoạt động.
- App Controller hoạt động.
- DNS Proxy hoạt động.
- Tray UI hiển thị trạng thái thật.
- WebSocket nhận và thực thi lệnh.
- Offline enforcement hoạt động.
- Đồng bộ không trùng sự kiện.
- Yêu cầu của trẻ được phản hồi.
- Báo cáo sử dụng thật.
- Xóa dữ liệu hoạt động.
- Bảo mật và minh bạch được duy trì.
- Có quy trình cài đặt và gỡ cài đặt.
- Có hướng dẫn kiểm thử.
- Không còn lỗi chặn nghiệm thu trong phạm vi đã thống nhất.

Các tiêu chí chưa được kiểm thử phải được ghi rõ, không được đánh dấu hoàn thành giả.

## 22. Bàn giao sản phẩm cho tôi

Sau khi hoàn thành, cung cấp:

1. Tỷ lệ hoàn thành thực tế của 84 TASK.
2. Tỷ lệ yêu cầu bắt buộc đã triển khai.
3. Tỷ lệ yêu cầu bắt buộc đã kiểm thử thành công.
4. Danh sách chức năng đã hoàn thiện.
5. Danh sách file đã chỉnh sửa.
6. Kết quả test.
7. Kết quả TASK-077.
8. Kết quả TASK-078.
9. Kết quả TASK-079 sau regression.
10. Các lỗi còn tồn tại.
11. Các blocker.
12. Hướng dẫn khởi động server.
13. Địa chỉ Dashboard.
14. Hướng dẫn tạo tài khoản test.
15. Hướng dẫn cài Agent.
16. Đường dẫn bộ cài EXE nếu đã build thành công.
17. Hướng dẫn ghép nối.
18. Hướng dẫn kiểm thử trên Hyper-V VM.
19. Hướng dẫn gỡ Agent và khôi phục DNS.
20. Checklist nghiệm thu cuối cùng.

Tôi muốn trực tiếp kiểm thử sản phẩm sau khi bạn hoàn thành, không muốn tiếp tục phải tự viết các chức năng còn thiếu.

## 23. START IMPLEMENTATION NOW

Bắt đầu ngay bằng việc audit source code hiện tại và đối chiếu toàn bộ checklist.

Sau đó trực tiếp triển khai PHASE 1 đến PHASE 10.

Không tạo lại dự án.

Không làm mất những gì đã hoàn thành.

Không dừng ở prototype.

Không dừng ở giao diện demo.

Không đánh dấu PASS nếu chưa kiểm thử.

Tập trung biến các module riêng lẻ hiện tại thành một sản phẩm OpenGuard Kids thống nhất, thực tế, an toàn, minh bạch và có thể nghiệm thu.

Hãy tiếp tục thực hiện cho đến khi hoàn thành tối đa phạm vi khả thi trong môi trường hiện tại.