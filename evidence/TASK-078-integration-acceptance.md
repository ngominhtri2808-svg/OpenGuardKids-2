# Biên bản nghiệm thu TASK-078 — Lượt tích hợp Windows 11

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

- Quyết định/runbook: `decisions/TASK-078-integration-acceptance.md`
- Checklist: `Checklist_OpenGuard_Kids.md`
- Event probe tổng hợp: `2d6bb71c-1305-4cd5-83f2-ca352cec2eef`
- Bằng chứng sửa probe: bản sao lưu cục bộ trong `%LOCALAPPDATA%\OpenGuardKids\backups`; không đưa nội dung payload hoặc bí mật vào biên bản này.
