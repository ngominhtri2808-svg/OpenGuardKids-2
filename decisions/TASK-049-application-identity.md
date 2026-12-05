# Quyết định TASK-049 — Nhận diện ứng dụng

- Trạng thái: Thiết kế triển khai; chờ chủ dự án xác minh.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F2-01/TASK-049; phụ thuộc TASK-037 và TASK-042.

## Quyết định

- Mỗi rule có `app_id`, basename tiến trình `.exe`, SHA-256 và hành động `allow` hoặc `block`.
- SHA-256 là khóa nhận diện nội dung. Bản sao đổi tên vẫn nhận cùng `app_id` và hành động khi hash không đổi.
- Tên tiến trình là metadata để giải thích/hiển thị. Chỉ trùng tên nhưng hash khác không đủ để nhận diện; kết quả là `unknown`.
- Schema từ chối trường lạ, hash sai định dạng, tên không phải basename `.exe`, `app_id` trùng hoặc hash trùng.
- Bộ nhận diện chỉ đọc và băm tệp do caller chỉ định; không khởi chạy, kết thúc hay tự quét tiến trình/tệp trên máy.

## Đầu ra

`app/schemas/applications.py`, `app/application_identity.py`, và `scripts/verify_task049_application_identity.py`.

## Giới hạn

Verifier dùng bytes tổng hợp trong thư mục tạm để kiểm tra quy tắc đổi tên và hash mismatch; không dùng bản `notepad.exe` hệ thống. Checklist yêu cầu bài lab đổi tên bản sao Notepad thật, cần thực hiện riêng trước khi đánh dấu Done. TASK-050 sẽ xử lý hành động ứng dụng bị chặn; TASK-049 hiện chỉ nhận diện và trả về quyết định từ rule.

