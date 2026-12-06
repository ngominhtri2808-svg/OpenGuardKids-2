# TASK-058 — Cấu hình lịch tuần

## Quyết định

- Dùng schema hiện có `weekly_schedule.days`: 7 hàng theo Thứ Hai đến Chủ nhật, mỗi hàng có 48 ô boolean 30 phút.
- Ô `true` nghĩa là cho phép trong khung đó; ô `false` nghĩa là lịch khóa. Mốc thời gian dùng giờ địa phương hiện tại của thiết bị; giao diện chưa hỗ trợ chọn múi giờ.
- Nếu policy chưa có lịch tuần, trang hiển thị mặc định tất cả ô được cho phép để không vô tình khóa thêm thiết bị.
- Khi phụ huynh lưu lịch, server kiểm tra session/CSRF/same-origin/ownership, thay `weekly_schedule`, giữ nguyên các trường khác, rồi tạo snapshot policy mới đã mã hóa và ký.
- Agent lab chỉ xác minh chữ ký và cache policy; không áp lịch để khóa Windows.

## Phạm vi và nghiệm thu

Route GET/PUT và trang Jinja2 đã triển khai. Chủ dự án xác nhận trang hiển thị policy sau tải lại và agent lab nhận version 11 với các khoảng `Mon 00:30-24:00` và `Tue 00:30-24:00`, các ngày còn lại `00:00-24:00`. TASK-058 Done theo tiêu chí đổi ô và nhận đúng lịch trên agent lab. Agent lab chỉ xác minh chữ ký/cache; lịch chưa được nối Windows Service để khóa phiên máy thật.

## Tệp

- `app/schemas/schedule.py`
- `app/schemas/parent_policies.py`
- `app/services/policies.py`
- `app/routes/parent_policies.py`
- `app/policy_lab_agent.py`
- `templates/parent_schedule.html`
- `templates/parent_dashboard_real.html`
- `evidence/TASK-058-weekly-schedule.md`
