# TASK-060 — Cấu hình danh sách tên miền

## Quyết định

- Dùng `DomainFilterPolicy` hiện có: `blocked_domains` và `allowed_domains`, lưu trong policy payload dưới `domain_filter_policy`.
- Chỉ nhận miền gốc canonical lowercase, không wildcard/URL/path. DNS subdomains được match bởi engine hiện có. Allow/block chính xác xung đột bị từ chối; miền cụ thể hơn thắng và allow thắng khi cùng mức cụ thể.
- PUT của portal phụ huynh bảo vệ bằng session, CSRF, same-origin và quyền sở hữu hồ sơ; service tạo policy version mã hóa/ký mới, giữ nguyên mọi trường khác.
- Thêm xem trước có xác thực trên policy đã lưu: gọi evaluator `decide_domain`, không gửi DNS request và không thay đổi policy. Safety exceptions có trong policy được xét trước luật danh sách.
- Agent lab xác minh chữ ký/schema, cache policy và in danh sách miền đã nhận. Chưa nối remote policy vào DNS proxy hoặc Windows resolver; không tuyên bố đã chặn mạng thật.

## Phạm vi nghiệm thu

Chủ dự án xác nhận ngày 2026-12-05: policy version 15 giữ nguyên sau tải lại; `sub.blocked.example` bị block theo `blocked.example`; `sub.allowed.example` được allow theo `allowed.example`; agent nhận hai luật. Sau khi xóa miền thử, agent báo `applications empty; domains: block=[]; allow=[]`, và `sub.blocked.example` được preview là `forward (no_matching_rule)`. TASK-060 Done theo phạm vi cấu hình/preview/đồng bộ. DNS proxy/Windows chưa nối vào policy từ xa.

## Tệp

- `app/schemas/domains.py`
- `app/schemas/parent_policies.py`
- `app/services/policies.py`
- `app/routes/parent_policies.py`
- `app/dns_filter.py`
- `app/policy_sync.py`
- `app/policy_lab_agent.py`
- `templates/parent_domains.html`
- `templates/parent_dashboard_real.html`
- `evidence/TASK-060-domain-list.md`
