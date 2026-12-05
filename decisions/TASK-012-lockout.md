# TASK-012 — Khóa đăng nhập sau nhiều lần sai

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-02, trang 7.
- Trạng thái: Service lockout và kiểm chứng hoàn thành.

## Hành vi

- Đếm số lần xác thực sai liên tiếp trên tài khoản phụ huynh.
- Sau lần sai thứ 5, lưu `locked_until = now + 15 phút`.
- Khi đang khóa, mật khẩu đúng cũng bị từ chối; không kiểm tra hash để tránh bypass.
- Trước hạn, tài khoản giữ trạng thái khóa. Khi hết hạn, counter tự reset; đăng nhập đúng được chấp nhận.
- Đăng nhập đúng trước khi đạt ngưỡng cũng xóa counter hiện tại.
- Cập nhật lần sai bằng SQL `UPDATE` nguyên tử để tránh mất counter giữa các request đồng thời.
- Tài khoản không tồn tại trả thất bại chung; giới hạn theo IP thuộc TASK-013.

## Code

- `app/models.py`: `failed_login_attempts`, `locked_until`.
- `app/security/login_attempts.py`: trạng thái khóa, ghi lần sai, reset và `authenticate_parent`.
- Route `/auth` sau này phải gọi service này sau khi tra tài khoản; generic error và IP rate limit vẫn cần được áp dụng.

## Kiểm chứng

`scripts/verify_task012_lockout.py` dùng clock giả lập và database tạm:

```text
Failures 1–4: PASS (account remains available)
Failure 5: PASS (account locked for 900 seconds)
Correct password during lock: PASS (still denied)
At 14:59: PASS (still locked)
At 15:00: PASS (correct password accepted; counter reset)
Temporary database: removed automatically
TASK-012 lockout verification: PASS
```

Tài khoản test và mật khẩu đều giả; database bị xóa sau phép thử.
