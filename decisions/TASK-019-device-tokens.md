# TASK-019 — Token thiết bị

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-09, trang 7.
- Trạng thái: Vòng đời token thiết bị hoàn thành cho bản lab.

## Quyết định

- Access token có hạn 15 phút; refresh token có hạn 30 ngày (giá trị khởi đầu của bản lab do nguồn không quy định). Refresh token được xoay sau mỗi lần refresh thành công.
- Token ký HMAC-SHA256, mang `device_id`, loại token, thời điểm phát/hết hạn và nonce ngẫu nhiên. Khóa ký phải truyền vào từ cấu hình an toàn; không hardcode trong source. Quản lý secret triển khai sẽ được hoàn thiện cùng các task quản lý khóa.
- Access token chỉ được chấp nhận đúng loại, chữ ký hợp lệ, chưa hết hạn, đúng `expected_device_id` khi caller cung cấp và thiết bị chưa bị thu hồi trong DB (TASK-020).
- DB chỉ lưu SHA-256 của refresh token hiện tại trên bản ghi Device. Refresh sai, hết hạn, replay hoặc gắn thiết bị khác bị từ chối. Thu hồi thiết bị được xử lý thêm ở TASK-020.
- Token helper đã sẵn sàng; endpoint enroll/refresh và middleware route chưa được triển khai ở task này.

## Kiểm chứng

Chạy `python .\scripts\verify_task019_device_tokens.py` trong virtualenv dự án:

```text
Access token issue/device binding: PASS
Wrong-device and 15-minute expiry: PASS
Valid refresh and old-token replay rejection: PASS
Refresh token storage: PASS (hash only, rotated)
Temporary database: removed automatically
TASK-019 device-token verification: PASS
```

Script dùng hai thiết bị và dữ liệu tổng hợp trong SQLite tạm; đồng hồ giả lập kiểm tra hết hạn mà không cần chờ thực tế.

## Bổ sung 15/12/2026: sau khi khôi phục cơ sở dữ liệu

Bản sao lưu chứa hash refresh token cũ hơn token mà máy con đang giữ. `restore` thay hash bằng một dấu hiệu riêng; máy chủ nhận đúng một refresh token còn hạn, có chữ ký hợp lệ của thiết bị đó rồi xoay token như thường. Trong khoảng này, token cũ đã xoay nhưng chưa quá 30 ngày cũng có thể được dùng trước. Chấp nhận rủi ro đó vì nếu không, mọi máy con phải ghép lại sau mỗi lần khôi phục.
