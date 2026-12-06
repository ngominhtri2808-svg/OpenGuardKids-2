# TASK-072 — Xóa dữ liệu theo yêu cầu

## Phạm vi

Phụ huynh đã xác thực xóa đúng một hồ sơ con. Yêu cầu cần có CSRF, cùng origin, kết nối loopback/HTTPS và xác nhận gõ chính xác `XOA`. Dữ liệu của hồ sơ khác và tài khoản phụ huynh được giữ nguyên.

Xóa dữ liệu server theo thứ tự quan hệ: quyết định yêu cầu, event, báo cáo chặn nhầm, idempotency batch, command, heartbeat, audit theo child/device, policy, child-view session, pairing consent/code. Thu hồi thiết bị, xóa refresh hash và làm rỗng fingerprint/tên hồ sơ trong lúc đợi thiết bị offline. Khi thiết bị cuối cùng ACK, xóa hẳn device và child. Parent account/session không bị xóa.

## Thiết bị offline

Không thể xóa ổ đĩa từ xa khi agent mất mạng. Sau xác nhận, server lập tức xóa dữ liệu nghiệp vụ và thu hồi credential. Chỉ giữ tombstone tối thiểu gồm parent ID, child ID tạm thời, thời gian yêu cầu và SHA-256 của từng device ID để nhận diện các thiết bị cần xóa. Token access cũ chỉ được dùng ở hai route chuyên biệt để đọc trạng thái wipe và ACK; không thể đọc policy, upload event, refresh token hoặc gọi API thiết bị thông thường.

Agent đang chạy lab kiểm tra ticket trước mỗi lần đồng bộ policy. Khi reconnect, nó xóa pending events của child, cache policy từ server, quota tổng và quota nhóm ứng dụng tương ứng trong transaction cục bộ, giữ clock high-water mark, rồi gửi ACK. Sau ACK cuối server xóa các row nhận dạng child/device. Nếu agent không bao giờ reconnect hoặc mất token đang giữ trong bộ nhớ, tombstone vẫn chờ; cần xóa cache trên thiết bị thủ công. UI hiển thị số thiết bị chờ, không tuyên bố hoàn tất sớm.

Tombstone đang chờ không bị xóa theo tuổi 90 ngày. Sau khi hoàn tất, tombstone/receipt chứa hash được dọn sau 90 ngày theo TASK-071. Việc xóa SQLite là xóa logic, không bảo đảm forensic secure erase trên WAL/filesystem.

## Kiểm chứng

- Synthetic verifier: `scripts/verify_task072_child_data_deletion.py`, chỉ database tạm; chờ chủ dự án chạy.
- Lab: xác nhận xóa một hồ sơ thử với agent đang chạy, quan sát agent báo xóa cache và ACK; hồ sơ khác vẫn còn. Nếu kiểm tra offline, quan sát số thiết bị chờ rồi kết nối lại agent.
- Không chạy thao tác xóa lên hồ sơ lab hiện có trong lúc phát triển.
