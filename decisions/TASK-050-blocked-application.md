# Quyết định TASK-050 — Xử lý ứng dụng bị chặn

- Trạng thái: Đã triển khai luồng prototype; chờ xác minh.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F2-02/TASK-050; phụ thuộc TASK-049 và TASK-028.

## Luồng xử lý

1. Chỉ xử lý khi TASK-049 nhận diện được hash và rule có hành động `block`.
2. Gọi callback kết thúc tiến trình do caller cung cấp; module không tự tìm hoặc tự chọn PID.
3. Khi callback thành công, đưa thông báo tiếng Việt giải thích ứng dụng bị chặn theo policy và xếp một sự kiện `blocked_app` theo schema bảy trường TASK-009.
4. Nếu callback thất bại, thông báo rõ ứng dụng có thể vẫn đang chạy và không ghi nhận là chặn thành công.
5. Rule `allow` và ứng dụng `unknown` không bị tác động. Không mở rộng block ngầm tới ứng dụng không nhận diện.

## Giới hạn

Verifier dùng callback giả; không kết thúc tiến trình Windows thật. Tray có chế độ demo thông báo nhưng không can thiệp tiến trình. Chưa có detector liên tục nối policy tới tiến trình đang chạy; tích hợp này và bài lab với ứng dụng thử còn chờ. TASK-050 chưa Done cho đến khi các tiêu chí lab trong checklist có bằng chứng.

## Đầu ra

`app/application_enforcement.py`, `_show_blocked_application_notice()` và `--demo-blocked-app` trong `app/tray_agent.py`, cùng `scripts/verify_task050_blocked_application.py`.

