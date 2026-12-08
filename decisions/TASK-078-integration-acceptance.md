# Quyết định TASK-078 — Nghiệm thu luồng tích hợp

- Trạng thái: Ma trận nghiệm thu và runbook đã lập; lượt Windows 11 đang thực hiện. Chủ dự án loại Windows 10 khỏi phạm vi hoàn thành bản cá nhân ngày 08/12/2026.
- Phạm vi nguồn: ghép đôi, thay policy, lệnh/ACK, ngoại tuyến và khôi phục mạng, yêu cầu phụ huynh, xóa dữ liệu; tài liệu gốc yêu cầu Windows 10 và Windows 11. Phạm vi nghiệm thu bản cá nhân hiện tại: Windows 11 x64.
- Người quyết định cuối cùng: Chủ dự án.

## Quy tắc nghiệm thu

Verifier database tạm/ASGI trong cùng tiến trình là bằng chứng logic thành phần; không thay bằng chứng HTTP/WSS qua socket, ứng dụng Windows thật, chuyển mạng hoặc ACK từ agent. Chạy chỉ trên hồ sơ/trẻ/thiết bị thử. Luồng xóa phải dùng một hồ sơ dùng một lần, không dùng hồ sơ gia đình thật. Không chuyển resolver, khóa Windows, xóa dữ liệu thật hoặc thay đổi mạng của máy làm việc để “giả lập” tích hợp.

## Ma trận luồng

| Ca | Thao tác tích hợp | Kết quả cần quan sát | Ngưỡng/kiểm soát | Bằng chứng hiện có và phần còn thiếu |
| --- | --- | --- | --- | --- |
| INT-01 Ghép đôi | Parent consent + CSRF tạo code, agent nhập code và enroll qua HTTPS | Một device đúng child; code dùng một lần; tray/status nhận diện device | Code 8 ký tự, hạn 10 phút; replay bị từ chối | TASK-032 Done: portal/API/agent cùng máy qua HTTP loopback và session/CSRF PASS; VM Windows 11 đã ghép qua HTTPS, còn replay và tray/status |
| INT-02 Thay policy | Lưu policy ở portal, agent poll/tải và kiểm tra version/signature | Agent nhận đúng version mới, cache được giữ sau restart | Trong tối đa 60 giây; chữ ký/scope hợp lệ | VM Windows 11 đã nhận policy đúng trong 23,17 giây; còn kiểm cache sau restart |
| INT-03 Lệnh | Gửi yêu cầu thêm giờ từ agent, phụ huynh duyệt, agent nhận lệnh và ACK | Đúng thiết bị nhận; `add_time_15m` ghi grant đúng một lần vào cache lab; không báo đã cộng vào tray timer | Dưới 5 giây từ duyệt tới nhận; ACK cuối là `applied`; lệnh không trùng | TASK-038 ASGI logic PASS. Đã thêm WebSocket consumer vào lab agent; cần chạy qua HTTPS VM và ghi đồng hồ/ACK thực tế. Grant cache chưa nối với tray timer hoặc Windows enforcement |
| INT-04 Mất mạng/khôi phục | Ngắt kết nối lab client, đổi policy trên server, xếp một sự kiện thử trong outbox, nối lại client | Cache cũ tiếp tục có hiệu lực theo hạn; policy mới tải sau khi mạng về; sự kiện chờ được nhận đúng một lần | Tính liên tục khi offline; version cập nhật ≤60 giây sau kết nối; exact retry idempotent | VM Windows 11 đã giữ cache version 25 khi offline và nhận version 26 sau 15,26 giây. Uploader idempotent hiện đã nối vào vòng lặp lab agent; còn chạy lại trên VM để chứng minh event giữ khi offline, được ACK rồi drain khi online và không nhân đôi |
| INT-05 Yêu cầu trẻ | Gửi xin thêm giờ và báo chặn nhầm, parent duyệt/từ chối | Tray hiện đúng 4 kết quả; quyết định portal còn sau reload | Không ảnh hưởng child khác; không sửa allow-list khi duyệt false-block | TASK-063 lab đã PASS đủ bốn trạng thái và biên bản đã đồng bộ; cần xác nhận/tái lập trong lượt tích hợp Windows 11 |
| INT-06 Xóa dữ liệu | Dùng child/device thử riêng; xóa khi agent offline rồi nối lại để wipe/ACK | Hồ sơ mục tiêu bị xóa/thu hồi; cache cũ không phục hồi; child khác còn nguyên | Không gửi event cũ sau ACK; chỉ đúng child bị tác động | TASK-072 synthetic và lab PASS trên môi trường đã ghi; cần ca tổng hợp Windows 11 với child thử riêng, không lặp xóa trên hồ sơ cũ |
| INT-07 Watchdog | Tray mất heartbeat/mất biểu tượng trong lab | Service dừng fail-visible, không chạy ẩn | Grace 90 giây lúc khởi động, 30 giây khi heartbeat mất | TASK-029 logic và ghi chú SCM đã PASS; xác nhận trên từng OS trong lần tổng hợp nếu yêu cầu |

## Kế hoạch chạy

Chạy toàn bộ các ca trên VM Windows 11 x64; dùng parent/child/device thử. Windows 10 không nằm trong cổng Done của bản cá nhân theo quyết định mới; nếu cần chứng minh tương thích với nguyên văn yêu cầu nguồn thì lập lượt Windows 10 riêng. Lưu OS build, Python, phiên bản code, thời gian bắt đầu/kết thúc, policy version, mã tương quan, HTTP/WebSocket status, ACK, hàng outbox trước/sau, và xác nhận child đối chứng còn nguyên. Không lưu token/code/mật khẩu vào ảnh hoặc biên bản.

### Chuẩn bị kết nối VM Windows 11 (08/12/2026)

Máy chính giữ API/database/khóa ký; VM chạy client. VM phải dùng HTTPS với chứng chỉ có SAN là IP máy chính trên mạng Hyper-V. Không dùng `http://<IP>` và không tắt kiểm tra chứng chỉ. `scripts/create_task078_lab_certificate.py` tạo cặp PEM 7 ngày trong `.local-certs/task078`; chỉ chép `server-cert.pem` sang VM, giữ `server-key.pem` ở máy chính. `app.policy_lab_agent` nhận `OPENGUARD_LAB_AGENT_CA_FILE` và vẫn xác minh hostname/IP cùng chuỗi tin cậy. `scripts/verify_task078_https_link.py` xác minh TLS, chứng chỉ, hostname và `/health` trước khi tạo mã ghép đôi.

1. Trên máy chính, xác định IP `vEthernet (Default Switch)` bằng `Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'vEthernet (Default Switch)'`. Trong VM, chạy `ipconfig` để lấy IPv4 của VM. Ghi cả hai IP vào biên bản, không dùng IP Wi-Fi nếu VM dùng Default Switch.
2. Trên máy chính, dừng API loopback cũ, nạp **chính các khóa lab cũ** rồi tạo certificate bằng `python scripts/create_task078_lab_certificate.py --host-ip <HOST_VM_SWITCH_IP>`. Chạy `python scripts/run_https.py --cert .local-certs/task078/server-cert.pem --key .local-certs/task078/server-key.pem --host <HOST_VM_SWITCH_IP> --port 8443`. Không tạo lại khóa dữ liệu hoặc khóa ký policy.
3. Chỉ mở Windows Firewall TCP 8443 cho IP của VM thử. Chép **certificate công khai** và policy public trust file sang VM; không chép private key, SQLite server hoặc token. Có thể dùng Hyper-V Guest Service Interface/`Copy-VMFile` hoặc chia sẻ file được kiểm soát.
4. Trong VM, cập nhật mã từ GitHub và chạy `python scripts/verify_task078_https_link.py --api-url https://<HOST_VM_SWITCH_IP>:8443 --cert <PATH_TO_SERVER_CERT_PEM>`. Phải có hai dòng PASS trước khi thử enrollment. Đặt `OPENGUARD_LAB_AGENT_API_URL` đúng HTTPS URL và `OPENGUARD_LAB_AGENT_CA_FILE` đúng certificate đã chép. Policy trust file là khóa Ed25519 công khai riêng, đặt bằng `OPENGUARD_LAB_AGENT_TRUST_FILE` nếu không dùng đường dẫn mặc định.
5. Trên máy chính, mở portal qua HTTP loopback `127.0.0.1:8000` hoặc HTTPS cùng API và tạo code cho hồ sơ lab. Trong VM, chạy `python -m app.policy_lab_agent --enroll`; nhập mã ẩn. Ghi device/child scope và policy version mà không ghi code/token. Sau đó mới chạy từng ca INT-02…07, dùng đồng hồ độc lập cho mốc thời gian. Ca xóa INT-06 phải dùng hồ sơ lab riêng chỉ tạo để xóa.

Sau khi agent VM nhận policy ban đầu, `scripts/inspect_task078_policy_cache.py --expect-version <N>` đọc cache chỉ đọc trong một tiến trình riêng. Để đo INT-02, chạy `scripts/wait_task078_policy_version.py --after-version <N> --expect-weekend <GIÁ_TRỊ_MỚI>` trong VM ngay trước khi bấm Lưu trên portal. Bộ đo dùng `time.monotonic()`, bắt đầu **trước** thao tác Lưu, nên số giây in ra là cận trên của độ trễ đồng bộ; dưới 60 giây là đạt mốc. Nếu người thao tác chờ quá lâu trước khi bấm Lưu, chạy lại với một thay đổi policy mới và ghi rõ lần thử.

Lab agent tải/kiểm chữ ký/cache policy, xử lý tombstone xóa, nhận lệnh WebSocket và tải hàng đợi sự kiện. `--request-extra-time` xếp một sự kiện xin 15 phút vào SQLite trước; vòng lặp gửi tối đa 100 sự kiện tới `POST /events`, dùng khóa idempotency xác định từ đúng tập event ID, và chỉ xóa chúng sau ACK đầy đủ (`accepted + duplicates`, không bị từ chối). Lỗi mạng/HTTP/ACK không đủ để xóa hàng chờ. `scripts/queue_task078_outbox_probe.py` thêm một sự kiện app_start tổng hợp, 0 giây, để nghiệm thu drain khi khôi phục; `scripts/inspect_task078_outbox.py` đọc số hàng chờ mà không sửa database. Chỉ dùng child/device lab. `--commands` nhận lệnh và ACK `received` rồi `applied`/`failed`. `add_time_15m` chỉ ghi grant idempotent vào cache lab; tray countdown chưa đọc grant này và `lock`/`unlock` không thực thi khóa Windows. Uploader mới nối trong lab agent, chưa nối Windows Service/tray chính thức. Chưa có kết quả VM chứng minh drain/idempotency qua ngắt mạng; vì vậy INT-03 chỉ nghiệm thu transport/ACK, không tuyên bố timer đã tăng, luật đã thực thi, hay toàn TASK-078 PASS.

### Tích hợp lệnh lab trên Windows 11

Đã thêm `websockets>=16,<18` vào dependency và tùy chọn `--commands`/`--request-extra-time` cho `app.policy_lab_agent`. Chạy trong VM sau khi cập nhật code và cài dependency: `python -m pip install -r requirements.txt`. Dùng agent ghép đôi thử riêng và chạy `python -m app.policy_lab_agent --enroll --commands --request-extra-time`; agent giữ credential trong RAM, gửi yêu cầu 15 phút và chờ quyết định. Trên portal duyệt yêu cầu; quan sát dòng WebSocket `Command add_time_15m received and applied`. Dùng đồng hồ độc lập từ lúc bấm duyệt đến lúc dòng nhận lệnh xuất hiện, và ghi kết quả ACK. Lệnh chỉ cập nhật quota cache lab, không thay tray timer. Nếu muốn chỉ chạy consumer với thiết bị đã có credential trong RAM của cùng tiến trình, giữ nguyên tiến trình đó; agent hiện không ghi credential xuống đĩa.

Lượt Windows 11 đã kiểm thực tế ngắt riêng card mạng VM, giữ cache version 25 khi máy chủ lên version 26, rồi tải version 26 trong 15,26 giây sau khi bắt đầu theo dõi trước lúc nối mạng. Đây là phần policy của INT-04; còn phải xác minh thực thi luật offline và chạy outbox mới nối.

Thứ tự khuyến nghị: INT-01 → INT-02 → INT-03 → INT-04 → INT-05 → INT-06 → INT-07. INT-06 chạy cuối vì xóa child thử. INT-04 dùng mất mạng client/lab có thể hoàn nguyên; không tắt Internet của máy làm việc chính nếu nó đang phục vụ việc khác.

## Điều kiện Done

- Có kết quả từng ca trên Windows 11 x64; điều kiện mốc 60 giây/5 giây, idempotency, minh bạch và cách ly child đều được ghi rõ đạt/không đạt.
- Không có lỗi chưa xử lý; lỗi nào phát hiện phải có kết quả sửa và chạy lại.
- Lưu biên bản/video demo đã được chấp thuận, không lộ bí mật hoặc dữ liệu gia đình thật.
- Không ghi nhận tương thích Windows 10 khi chưa có bằng chứng riêng; điều này không chặn Done của bản cá nhân Windows 11.
