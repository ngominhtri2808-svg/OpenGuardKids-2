# Biên bản TASK-058 — Cấu hình lịch tuần

- Ngày triển khai: 2026-12-05
- Người thực hiện: Codex (UI/API); Chủ dự án (lab)
- Trạng thái: Đạt theo xác minh portal và agent lab.

## Phạm vi đã triển khai

- Trang `/parent/children/{child_id}/schedule` hiển thị ma trận 7×48, tuần từ Thứ Hai đến Chủ nhật, mỗi ô 30 phút.
- Ô được chọn là cho phép; ô bỏ chọn là khóa theo lịch. Khi chưa có lịch, mặc định cho phép toàn bộ ô.
- PUT cùng đường dẫn được bảo vệ bằng session, CSRF, same-origin và quyền sở hữu hồ sơ; lịch được mã hóa/ký trong policy version mới và các trường policy khác được giữ nguyên.
- Agent lab in các khoảng giờ từ policy đã xác minh để hỗ trợ đối chiếu một ô sau đồng bộ.

## Kết quả xác minh

Chủ dự án xác nhận trang portal đã đọc lại policy sau tải trang. Agent lab báo:

```text
Applied policy version 11; weekday=100 min, weekend=200 min; Mon 00:30-24:00 | Tue 00:30-24:00 | Wed 00:00-24:00 | Thu 00:00-24:00 | Fri 00:00-24:00 | Sat 00:00-24:00 | Sun 00:00-24:00
```

Kết quả xác nhận ô 00:00–00:30 bị khóa vào Thứ Hai và Thứ Ba, các ô còn lại được phép. Agent chỉ cache policy đã xác minh; không thực thi khóa Windows. TASK-058 Done theo kiểm tra thay đổi lịch và nhận đúng lịch trên agent lab.
