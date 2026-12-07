# Quyết định TASK-078 — Nghiệm thu luồng tích hợp

- Trạng thái: Ma trận nghiệm thu và runbook đã lập; chưa chạy bài tích hợp tổng hợp.
- Phạm vi nguồn: ghép đôi, thay policy, lệnh/ACK, ngoại tuyến và khôi phục mạng, yêu cầu phụ huynh, xóa dữ liệu; nghiệm thu trên Windows 10 và Windows 11.
- Người quyết định cuối cùng: Chủ dự án.

## Quy tắc nghiệm thu

Verifier database tạm/ASGI trong cùng tiến trình là bằng chứng logic thành phần; không thay bằng chứng HTTP/WSS qua socket, ứng dụng Windows thật, chuyển mạng hoặc ACK từ agent. Chạy chỉ trên hồ sơ/trẻ/thiết bị thử. Luồng xóa phải dùng một hồ sơ dùng một lần, không dùng hồ sơ gia đình thật. Không chuyển resolver, khóa Windows, xóa dữ liệu thật hoặc thay đổi mạng của máy làm việc để “giả lập” tích hợp.

## Ma trận luồng

| Ca | Thao tác tích hợp | Kết quả cần quan sát | Ngưỡng/kiểm soát | Bằng chứng hiện có và phần còn thiếu |
| --- | --- | --- | --- | --- |
| INT-01 Ghép đôi | Parent consent + CSRF tạo code, agent nhập code và enroll qua HTTP | Một device đúng child; code dùng một lần; tray/status nhận diện device | Code 8 ký tự, hạn 10 phút; replay bị từ chối | TASK-032 Done: portal/API/agent cùng máy qua HTTP loopback và session/CSRF PASS; còn ghép VM qua mạng và bài tích hợp Win10/Win11 |
| INT-02 Thay policy | Lưu policy ở portal, agent poll/tải và kiểm tra version/signature | Agent nhận đúng version mới, cache được giữ sau restart | Trong tối đa 60 giây; chữ ký/scope hợp lệ | TASK-057 lab đã thấy policy version tăng; cần gắn kết quả này vào ca Windows 10/11 và kiểm tra cache/restart |
| INT-03 Lệnh | Gửi một lệnh thử không phá hủy; theo dõi nhận/applied/failed và ACK | Đúng thiết bị nhận, parent/tray hiển thị trạng thái minh bạch | Dưới 5 giây; lệnh không trùng | TASK-038 ASGI logic PASS; WebSocket qua socket và hành động trên client Windows chưa có bằng chứng đầy đủ. `add_time_15m` hiện là command xếp hàng, chưa chứng minh timer được cộng |
| INT-04 Mất mạng/khôi phục | Ngắt kết nối lab client, đổi policy trên server, nối lại client | Cache cũ tiếp tục có hiệu lực theo hạn; policy mới tải sau khi mạng về; outbox không nhân đôi | Tính liên tục khi offline; version cập nhật ≤60 giây sau kết nối; exact retry idempotent | TASK-039/040/041 mô phỏng PASS; mất mạng vật lý và recovery qua client/service còn thiếu |
| INT-05 Yêu cầu trẻ | Gửi xin thêm giờ và báo chặn nhầm, parent duyệt/từ chối | Tray hiện đúng 4 kết quả; quyết định portal còn sau reload | Không ảnh hưởng child khác; không sửa allow-list khi duyệt false-block | TASK-063 lab đã PASS đủ bốn trạng thái và biên bản đã đồng bộ; cần xác nhận/tái lập trên Windows 10/11 trong lượt tổng hợp |
| INT-06 Xóa dữ liệu | Dùng child/device thử riêng; xóa khi agent offline rồi nối lại để wipe/ACK | Hồ sơ mục tiêu bị xóa/thu hồi; cache cũ không phục hồi; child khác còn nguyên | Không gửi event cũ sau ACK; chỉ đúng child bị tác động | TASK-072 synthetic và lab PASS trên môi trường đã ghi; cần ghi OS/lab cho từng lượt TASK-078, không lặp xóa trên hồ sơ cũ |
| INT-07 Watchdog | Tray mất heartbeat/mất biểu tượng trong lab | Service dừng fail-visible, không chạy ẩn | Grace 90 giây lúc khởi động, 30 giây khi heartbeat mất | TASK-029 logic và ghi chú SCM đã PASS; xác nhận trên từng OS trong lần tổng hợp nếu yêu cầu |

## Kế hoạch chạy

Chạy toàn bộ các ca trên một môi trường Windows 11 và một Windows 10 riêng; dùng parent/child/device thử. Lưu OS build, Python, phiên bản code, thời gian bắt đầu/kết thúc, policy version, mã tương quan, HTTP/WebSocket status, ACK, hàng outbox trước/sau, và xác nhận child đối chứng còn nguyên. Không lưu token/code/mật khẩu vào ảnh hoặc biên bản.

Thứ tự khuyến nghị: INT-01 → INT-02 → INT-03 → INT-04 → INT-05 → INT-06 → INT-07. INT-06 chạy cuối vì xóa child thử. INT-04 dùng mất mạng client/lab có thể hoàn nguyên; không tắt Internet của máy làm việc chính nếu nó đang phục vụ việc khác.

## Điều kiện Done

- Có kết quả từng ca trên Windows 10 và Windows 11; điều kiện mốc 60 giây/5 giây, idempotency, minh bạch và cách ly child đều được ghi rõ đạt/không đạt.
- Không có lỗi chưa xử lý; lỗi nào phát hiện phải có kết quả sửa và chạy lại.
- Lưu biên bản/video demo đã được chấp thuận, không lộ bí mật hoặc dữ liệu gia đình thật.
- Nếu thiếu Windows 10, ghi rõ phạm vi một OS và giữ TASK-078 In Progress.
