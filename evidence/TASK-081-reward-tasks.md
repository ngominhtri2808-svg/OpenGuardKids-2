# Biên bản xác minh TASK-081 — Nhiệm vụ và thưởng giờ

- Ngày: 2026-12-06 (Asia/Saigon).
- Môi trường: Windows, Python 3.14 trong virtualenv `G:\open\.venv`; SQLite tạm.
- Người triển khai/kiểm tra tự động: Codex.
- Trạng thái: In Progress — logic và API/UI lab có trong dự án; còn chờ kiểm tra đầu cuối bằng tài khoản phụ huynh và agent thật.

## Kết quả tự động

`scripts/verify_task081_reward_tasks.py` chạy PASS:

```text
Parent creates a scoped, encrypted task with a fixed 15-minute reward: PASS
Unsubmitted task and foreign parent approval are rejected: PASS
Child submission, one parent approval, and idempotent retries: PASS
Local credit adds exactly 900 seconds; reload, child and day isolation: PASS
Conflicting replay rejected and child deletion removes local reward: PASS
Server child deletion removes reward task: PASS
TASK-081 reward-task verification: PASS (temporary databases removed; no real child data)
```

TASK-071, TASK-072 và TASK-043 chạy lại PASS sau thay đổi. Ca TASK-081 cũng đặt quota logic vào trạng thái khóa trước khi duyệt, sau đó xác nhận grant 15 phút mở lại quota logic mà không ghi hai lần. FastAPI OpenAPI có bốn đường dẫn `reward-tasks`; template phụ huynh nạp được. Các phép này dùng dữ liệu giả trong database tạm, không chứng minh đã cộng giờ trên Windows thật.

## Bài lab còn chờ

1. Phụ huynh vào `/parent/dashboard` → **Nhiệm vụ và thưởng giờ**, tạo nhiệm vụ thử 15 phút, ghi mã nhiệm vụ trong trang.
2. Trên agent lab đã ghép đôi đúng hồ sơ, chạy `python -m app.policy_lab_agent --enroll --submit-task TASK_ID` với mã ghép đôi mới nhập vào prompt ẩn; hoặc dùng credential lab đã cấp qua biến môi trường, không đưa token vào chat. Xác nhận nhiệm vụ chuyển sang chờ duyệt.
3. Phụ huynh duyệt một lần. Agent in `Applied one-time task reward: 15 minutes (lab quota cache only).`; lần polling kế tiếp không in lại dòng này. Tải lại portal vẫn thấy `Đã duyệt`.
4. Dùng nhiệm vụ thử thứ hai và chọn từ chối; xác nhận không có grant. Nếu agent không hoạt động hoặc token hết hạn, ghi lỗi cụ thể và kiểm tra lại.

Giới hạn: bộ đếm thưởng cục bộ chưa được nối với Windows usage sampler; kết quả tự động hiện chỉ bảo đảm mức quota logic tăng 900 giây đúng một lần.
