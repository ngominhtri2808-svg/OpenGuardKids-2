# Biên bản TASK-063 — Phản hồi yêu cầu

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex (API/portal/tray lab)
- Người nghiệm thu lab: Chủ dự án
- Trạng thái: Done — chủ dự án đã xác nhận đủ bốn kết quả trên portal/tray ngày 2026-12-05.

## Đầu ra

- Parent có thể duyệt/từ chối yêu cầu xin thêm 15 phút và báo chặn nhầm.
- Mỗi yêu cầu chỉ có một quyết định; trang portal hiển thị trạng thái đã lưu sau khi tải lại.
- Duyệt xin giờ xếp lệnh `add_time_15m` trong một giờ cho thiết bị gốc. Không nói lệnh đã được thực thi nếu chưa có ACK của consumer.
- Duyệt false-block gửi phản hồi “đồng ý xem lại”; không thay đổi policy/allow-list.
- Device poll phản hồi bằng bearer token, hiển thị notification/label và gửi ACK. Response chỉ chứa thông tin thiết yếu và thông báo cố định.
- Tray lab xoay access/refresh token mỗi 10 phút qua `POST /device/refresh` để phiên mở lâu hơn 15 phút vẫn có thể nhận phản hồi. Credential chỉ giữ trong bộ nhớ.

## Xác minh thủ công cần làm

Sau khi khởi động lại API và mở tray lab theo phần TASK-063 trong README:

| Loại yêu cầu | Quyết định | Portal sau tải lại | Tray phản hồi |
| --- | --- | --- | --- |
| Xin thêm giờ | Duyệt | PASS — chủ dự án xác nhận trạng thái duyệt còn sau khi tải lại portal (2026-12-05) | PASS — tray hiện “Phụ huynh đã duyệt thêm 15 phút. Lệnh cộng giờ đã được xếp hàng cho thiết bị.” (ảnh chủ dự án gửi, 2026-12-05) |
| Xin thêm giờ | Từ chối | PASS — chủ dự án xác nhận trạng thái từ chối còn sau khi tải lại portal (2026-12-05) | PASS — tray hiện “Phụ huynh chưa duyệt thêm 15 phút.” (ảnh chủ dự án gửi, 2026-12-05) |
| Báo chặn nhầm | Đồng ý xem lại | PASS — chủ dự án xác nhận trạng thái duyệt còn sau khi tải lại portal (2026-12-05); báo cáo `3dcf359c-7534-40be-83af-4bfcef0c33f1`, device `92354715-a7f0-4f28-85c6-04d1ba23fe67` | PASS — tray hiện “Phụ huynh đồng ý xem lại miền blocked-demo.example. Chính sách chưa thay đổi.” (ảnh chủ dự án gửi, 2026-12-05) |
| Báo chặn nhầm | Từ chối | PASS — chủ dự án xác nhận trạng thái từ chối còn sau khi tải lại portal (2026-12-05) | PASS — phản hồi đã hiện trên tray theo xác nhận của chủ dự án (2026-12-05) |

Không bật DNS thật hoặc kiểm tra khóa Windows trong task này. Verifier tự động chưa được thêm/chạy. Chủ dự án xác nhận trạng thái duyệt/từ chối vẫn còn sau khi tải lại portal; tray đã hiện đủ bốn phản hồi. TASK-063 nghiệm thu Done theo phạm vi quyết định, lưu trạng thái và gửi phản hồi. Duyệt xin giờ chỉ xác nhận lệnh đã xếp hàng, không chứng minh bộ đếm/quota đã tăng; áp dụng lệnh vào timer cần phần tích hợp riêng.
