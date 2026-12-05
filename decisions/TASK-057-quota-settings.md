# TASK-057 — Cấu hình hạn mức

## Quyết định

Tiếp tục dùng Jinja2 trong portal phụ huynh. Trang hạn mức nhận hai giá trị số nguyên phút/ngày: ngày thường và cuối tuần, mỗi giá trị từ 0 đến 1440. Nút lưu gọi route PUT được bảo vệ bằng session, CSRF, same-origin và ownership; server giữ phần policy khác, mã hóa/ký payload và tăng version.

## Kết quả và giới hạn

Checklist đòi hỏi lưu chính sách và agent nhận bản mới trong 60 giây. Dự án có schema hạn mức (`DailyQuotaPolicy`), service tạo policy phiên bản mã hóa/ký, API GET `/policy` cho agent, client sync xác minh chữ ký, portal phụ huynh và runner agent lab.

Chủ dự án xác nhận lưu trả HTTP 200, tải lại trang vẫn giữ giá trị và version mới. Trên Windows lab, agent đã nhận version 1 (`100/200`), sau đó nhận version 2 (`123/323`) trong dưới 1 giây theo stopwatch; API trả HTTP 200 cho GET `/policy`. TASK-057 Done theo tiêu chí kiểm tra policy được lưu và agent nhận version mới trong 60 giây. Runner chỉ xác minh và cache policy; nó chưa nối tray/Windows Service, không thực thi khóa hoặc hạn mức trên máy.

## Tệp

- `app/dashboard_demo.py`
- `app/routes/parent_policies.py`
- `app/services/policies.py`
- `app/parent_account_admin.py`
- `app/policy_lab_agent.py`
- `templates/parent_dashboard_real.html`
- `templates/parent_quota.html`
- `scripts/initialize_policy_signing_key.ps1`
- `scripts/export_policy_trust.py`
- `templates/quota_settings.html`
- `templates/parent_dashboard.html`
- `evidence/TASK-057-quota-settings.md`
