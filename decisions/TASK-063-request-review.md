# TASK-063 — Phản hồi yêu cầu

## Quyết định thiết kế

- Quyết định phụ huynh được lưu trong `request_decisions`, tách khỏi event bảy trường và bảng báo cáo gốc. Mỗi row tham chiếu đúng một `unlock_request` event hoặc một `FalseBlockReport`, cùng parent/child/device.
- `approved`/`rejected` là quyết định cuối cho mỗi yêu cầu; unique source foreign keys ngăn xử lý lại hoặc tạo hai quyết định đối nghịch. Ghi quyết định của parent chỉ qua session, CSRF và same-origin, đồng thời xác minh quyền sở hữu hồ sơ.
- Duyệt yêu cầu `extra_time` chỉ chấp nhận event `extra_time` 900 giây và xếp một command rỗng, allow-listed `add_time_15m` cho đúng device, hết hạn sau một giờ. Từ chối không phát lệnh.
- Duyệt false-block có nghĩa phụ huynh đồng ý xem lại. Nó không cập nhật policy/allow-list. Từ chối cũng chỉ đóng yêu cầu.
- Tray hỏi `GET /requests/responses` bằng device bearer, hiển thị thông báo của phụ huynh, rồi ACK `POST /requests/responses/{id}/ack`. API chỉ trả quyết định chưa được thiết bị ACK và xác minh scope theo device.
- Tray đổi access/refresh token xoay vòng qua `POST /device/refresh` sau mỗi 10 phút trong phiên chạy để các phản hồi đến muộn vẫn được nhận; credential chỉ giữ trong bộ nhớ.
- Phản hồi là nội dung cố định do loại yêu cầu và quyết định sinh ra; không nhận text tự do. Miền trong phản hồi false-block vẫn lấy từ ciphertext đã lưu.

## Phạm vi triển khai

- `app/models.py`: bảng `request_decisions`, trạng thái quyết định, source reference và ACK timestamp.
- `app/schemas/request_decisions.py`, `app/routes/request_responses.py`, `app/schemas/device_tokens.py`, `app/routes/device_tokens.py`: schema phản hồi, poll/ACK xác thực bearer thiết bị, và xoay vòng token lab.
- `app/routes/parent_policies.py`: thao tác duyệt/từ chối có session, ownership, CSRF và same-origin; tạo lệnh cộng giờ hoặc cập nhật trạng thái báo cáo.
- `app/tray_agent.py`: poll nền, notification, hiển thị label và ACK sau khi Windows nhận notification.
- `templates/parent_requests.html`, `templates/parent_false_block_reports.html`: nút duyệt/từ chối và trạng thái lưu bền.

## Giới hạn tích hợp

Command `add_time_15m` được xếp vào hàng đợi TASK-038 nhưng tray lab mới trong task này chỉ poll/hiển thị quyết định request; nó chưa nối consumer WebSocket để chứng minh timer/quota Windows tăng thật. Không ghi nhận việc thực thi command là đã nghiệm thu.

## Nghiệm thu

Chờ chủ dự án thử đủ bốn kết quả: duyệt và từ chối cho cả yêu cầu thêm giờ và báo chặn nhầm; trạng thái phải còn sau tải lại portal và tray đang mở nhận notification. Xem `evidence/TASK-063-request-review.md`.

## Thay đổi ngày 12/12/2026

Theo yêu cầu của chủ dự án, duyệt báo chặn nhầm mở luôn trang: trang chuyển sang danh sách cho phép trong một phiên bản chính sách ký mới, có nhật ký. Phần này thay quy định cũ "duyệt không sửa policy". Từ chối vẫn không đổi luật. Kiểm bằng `scripts/verify_parent_followups.py`.
