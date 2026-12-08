# Biên bản TASK-078 — Nghiệm thu luồng tích hợp

- Trạng thái: In Progress — runbook đã lập; chưa hoàn tất lượt tích hợp Windows 11.
- Người lập ma trận: Codex.
- Người kiểm tra lab: Chờ chủ dự án.
- Môi trường: VM Windows 11 đã được chủ dự án tạo và chạy Python 3.14.10/kiểm tra môi trường PASS trong lượt lab trước; chủ dự án xác nhận ngày 08/12/2026 chưa có VM Windows 10.
- Quyết định mới của chủ dự án ngày 08/12/2026: bản cá nhân nghiệm thu trên Windows 11 x64; loại Windows 10 khỏi cổng Done hiện tại. Đây là điều chỉnh phạm vi so với tài liệu nguồn, không phải bằng chứng tương thích Windows 10.
- Mạng Hyper-V Default Switch ngày 08/12/2026: IPv4 máy chính `172.24.80.1`; IPv4 VM Windows 11 `172.24.94.104`, subnet mask `255.255.240.0`, gateway `172.24.80.1`. Đây là IP riêng của lab và có thể thay đổi khi Hyper-V tạo lại mạng.

## Ma trận trạng thái hiện tại

| Ca | Trạng thái hồ sơ hiện tại | Còn cần cho TASK-078 |
| --- | --- | --- |
| INT-01 Ghép đôi/enrollment | VM Windows 11 đã nhận code từ portal, enroll qua HTTPS và nhận policy đúng child; TASK-032/033 logic PASS | Kiểm replay code và tray/status scope trên Windows 11 |
| INT-02 Policy | VM Windows 11 đã tải version 23, áp dụng version 24 (100/300) và version 25 (cuối tuần 301); bộ đo riêng thấy version 25 sau 23,17 giây tính từ trước lúc bấm Lưu, PASS mốc 60 giây; cache SQLite đọc đúng version 24 trước đó | Kiểm cache sau restart trên Windows 11 |
| INT-03 Lệnh | TASK-038 verifier logic PASS; VM Windows 11 đã chạy luồng HTTPS request → parent approve → WebSocket `add_time_15m` → final ACK `applied`; agent báo grant ghi một lần trong cache lab | Chưa đo ngưỡng dưới 5 giây bằng đồng hồ độc lập; chưa chứng minh tray timer cộng giờ; `lock`/`unlock` chưa thực thi |
| INT-04 Offline/recovery | VM Windows 11 ngắt mạng riêng: agent báo không kết nối, cache vẫn là version 25 (100/301); máy chủ lưu version 26 (cuối tuần 302); sau nối mạng, cache nhận version 26 trong 15,26 giây từ lúc bắt đầu theo dõi, PASS mốc 60 giây cho lần này | Chưa chứng minh hiệu lực thực tế của luật khi offline và outbox không trùng |
| INT-05 Yêu cầu | TASK-063 lab đã xác nhận 4 trạng thái, tray và portal reload; biên bản hiện Done | Ghi lại/tái lập request/decision/ACK trong lượt tích hợp Windows 11 |
| INT-06 Xóa dữ liệu | TASK-072 verifier và một lượt lab đã PASS | Chạy/ghi ca tổng hợp Windows 11 bằng child/device dùng một lần; đối chứng child khác |
| INT-07 Watchdog | TASK-029 Done; logic/watchdog và SCM đã có bằng chứng Windows | Ghi OS/build cụ thể trong đợt tích hợp Windows 11; chỉ dùng lại bằng chứng nếu cùng phạm vi |

## Giới hạn và bảo vệ dữ liệu thử

Không chạy thao tác xóa trên child hiện có của gia đình. Tạo hồ sơ dùng một lần cho INT-06. Không đưa bearer token, pairing code, cookie, khóa dữ liệu hoặc mật khẩu vào log/ảnh. Chỉ dùng thời gian đo bằng đồng hồ độc lập cho các ngưỡng; không lấy timestamp log của server làm thay thế cho đồng hồ client khi kiểm tra 60 giây/5 giây.

## Kết quả thực tế

Chưa chạy toàn bộ bài tích hợp TASK-078. Ngày 08/12/2026 đã tạo chứng chỉ HTTPS cho `172.24.80.1`, xác minh bằng OpenSSL `-verify_ip` PASS, khởi chạy API HTTPS trên giao diện Hyper-V port 8443 và chạy `scripts/verify_task078_https_link.py` trên máy chính: TLSv1.3, certificate/hostname PASS, `/health` HTTP 200 PASS. Sau khi bật Guest Service Interface và chép certificate công khai, chủ dự án chạy cùng verifier **trong VM Windows 11**: TLSv1.3 certificate/hostname PASS, `/health` HTTP 200 PASS, Windows 11 build 26300, Python 3.14.10. Máy chính vẫn trả `/health` HTTP 200 trên loopback port 8000; public policy trust file được xuất lại và trùng hash với file đã có. Chưa có kết quả INT-01…07 đầy đủ trên Windows 11. Runbook và tiêu chí chi tiết tại `decisions/TASK-078-integration-acceptance.md`. Ghi ngày, Windows build/Python, từng kết quả, độ trễ đo, lỗi và lần kiểm tra lại sau khi chủ dự án chạy lab.

Sau đó chủ dự án chép public policy trust file vào VM, đặt HTTPS API URL, CA file và trust file, rồi chạy `app.policy_lab_agent --enroll` trong VM. Agent báo `Device enrolled`, polling mỗi 5 giây, `Applied policy version 23` với hạn mức 90/200 phút và `Policy version 23 is current; signature verified.` Không lưu mã ghép đôi hoặc credential. Đây là bằng chứng INT-01 ghép qua mạng và INT-02 tải policy ban đầu trên Windows 11; chưa kiểm replay code, cache sau restart, tray liên kết hoặc các ca INT-03…07.

Chủ dự án tiếp tục thay policy trên portal; agent VM báo `Applied policy version 24; weekday=100 min, weekend=300 min`, sau đó `Policy version 24 is current; signature verified.` Chủ dự án ước lượng thời gian khoảng 1 giây. Ảnh xác nhận version/nội dung/chữ ký, nhưng chưa có số đo từ đồng hồ độc lập; không dùng ước lượng này để chốt ngưỡng 60 giây của INT-02. Giá trị thực tế 100/300 khác ví dụ 91 phút được đề xuất trong hướng dẫn.

Sau khi khởi động lại host và VM ngày 08/12/2026, địa chỉ Hyper-V đổi thành host `172.26.176.1` và VM `172.26.180.206`. Tạo chứng chỉ lab mới dành cho host IP, mở firewall chỉ từ IP VM, rồi xác minh trong VM: TLSv1.3 certificate/hostname PASS, HTTPS `/health` HTTP 200 PASS, Windows 11 build 26300, Python 3.14.10. Chủ dự án ghép agent mới và duyệt yêu cầu thêm 15 phút; xác nhận output `Command add_time_15m received and applied`. Đây là bằng chứng WebSocket nhận lệnh, cache grant lab và final ACK `applied`. Chưa có phép đo đồng hồ độc lập cho mốc 5 giây, chưa xác nhận tray countdown được cộng (chức năng này chưa nối), và chưa kiểm tra chống tạo lệnh trùng qua thao tác lặp.

Đã bổ sung client WebSocket trong `app/command_client.py` và các cờ `--commands`/`--request-extra-time` cho lab agent. Client ACK `received`, sau đó `applied` cho `add_time_15m` khi grant idempotent đã được ghi vào quota cache lab; `lock`/`unlock`, payload lạ và lệnh không hỗ trợ được ACK `failed`. Không có thao tác Windows lock/unlock và grant chưa nối với tray countdown. Chưa chạy lượt HTTPS VM cho phần này; chưa ghi bằng chứng thời gian nhận dưới 5 giây hoặc ACK server thực tế.

Trong VM, chủ dự án chạy `scripts/inspect_task078_policy_cache.py --expect-version 24` qua một tiến trình riêng trong lúc agent vẫn chạy. Kết quả: `Cached policy version: 24`, `Weekday minutes: 100; weekend minutes: 300`, `TASK-078 local policy cache read: PASS (read-only)`. Đây là bằng chứng cache SQLite đang bền và đọc đồng thời được; chưa kiểm khởi động lại agent với cùng credential.

Chủ dự án chạy `scripts/wait_task078_policy_version.py --after-version 24 --expect-weekend 301` trong VM, rồi đổi policy trên portal máy chính. Bộ đo dùng `time.monotonic()` trong tiến trình riêng, bắt đầu trước thao tác Lưu và báo `New cached policy version: 25; weekend minutes: 301`, `Elapsed from monitor start: 23.17 seconds (includes time before Save)`, `TASK-078 policy update within 60 seconds: PASS`. Vì đồng hồ bắt đầu trước khi bấm Lưu, 23,17 giây là cận trên của độ trễ lần này. Chưa kiểm khởi động lại agent.

Ngày 08/12/2026, chủ dự án ngắt card mạng **chỉ của VM Windows 11** trong khi agent tiếp tục chạy. Agent hiện `Server unreachable; keeping the last verified policy`. Tiến trình kiểm tra độc lập trong VM chạy `scripts/inspect_task078_policy_cache.py --expect-version 25` và báo `Cached policy version: 25`, `Weekday minutes: 100; weekend minutes: 301`, `TASK-078 local policy cache read: PASS (read-only)`. Trong lúc VM vẫn offline, portal trên máy chính lưu policy version 26 với hạn mức cuối tuần 302 phút; VM vẫn đọc version 25/301. Sau khi chạy `scripts/wait_task078_policy_version.py --after-version 25 --expect-weekend 302` và nối lại card mạng VM, bộ đo báo `New cached policy version: 26; weekend minutes: 302`, `Elapsed from monitor start: 15.26 seconds`, `TASK-078 policy update within 60 seconds: PASS`. Mốc đo bắt đầu trước thao tác nối mạng, nên 15,26 giây là cận trên cho lượt khôi phục này. Kết quả chứng minh cache cũ tồn tại khi mất mạng và policy mới được tải sau khi mạng về; chưa chứng minh luật thực thi khi offline hoặc đồng bộ outbox/chống trùng.

Đã nối uploader SQLite outbox vào vòng lặp `app.policy_lab_agent`: event được gửi theo lô tối đa 100, khóa idempotency ổn định theo đúng event ID, và chỉ bị xóa cục bộ sau ACK đủ toàn bộ lô, không có event bị từ chối. Lỗi mạng/HTTP/ACK thiếu giữ event để retry. `scripts/queue_task078_outbox_probe.py` có thể xếp một `app_start` tổng hợp 0 giây vào store đã xác minh; `scripts/inspect_task078_outbox.py` đọc số hàng chờ. Chạy probe khi VM offline và agent lab vẫn hoạt động, xác nhận count=1, sau đó kết nối VM lại và xác nhận agent ACK/drain, count=0. Đây mới là thay đổi mã; chưa chạy phép nghiệm thu VM cho event outbox và chưa có bằng chứng không nhân đôi. Không ghi kết quả PASS trước khi chạy thật.
