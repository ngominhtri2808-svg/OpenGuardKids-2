# TASK-059 — Cấu hình danh sách ứng dụng

## Quyết định

- Lưu luật ứng dụng trong trường policy `application_policy.rules`; mỗi rule có `app_id`, `process_name`, SHA-256 của executable và hành động `allow` hoặc `block`.
- SHA-256 là định danh chính theo TASK-049. Trình duyệt có thể tính SHA-256 từ file `.exe` được chọn tại máy; nội dung file không được tải lên server. Người dùng cũng có thể nhập hash trực tiếp.
- Giới hạn và tính duy nhất do `ApplicationPolicy` hiện có kiểm tra: tối đa 500 rule, `app_id` và hash không trùng; schema từ chối trường lạ và chuẩn hóa tên/hash.
- Route GET/PUT nằm trong portal phụ huynh thật. PUT yêu cầu session, CSRF, same-origin và ownership; tạo policy snapshot mới đã mã hóa/ký, giữ nguyên quota/lịch và các trường khác.
- Agent lab xác minh chữ ký và schema, cache policy, rồi in tên/hành động ứng dụng để đối chiếu. Đây chưa phải detector hay enforcement Windows; xóa rule khiến định danh đó không còn khớp rule và không đồng nghĩa với thực thi cho phép.
- Rule `allow` là ngoại lệ rõ ràng cho đúng hash đã cấu hình. Không có luật theo tên đơn thuần và không nhận đường dẫn file như định danh.

## Phạm vi nghiệm thu

Chủ dự án xác nhận ngày 2026-12-05: lưu/tải lại policy version 12; agent nhận `new text document.exe=block` và `deskin_setup_v3.3.5.3_x64.exe=allow`; sau khi xóa luật, agent báo `applications empty`. TASK-059 Done theo phạm vi cấu hình/đồng bộ. Chưa nối detector/terminator Windows nên không có chặn tiến trình thật.

## Tệp

- `app/schemas/applications.py`
- `app/schemas/parent_policies.py`
- `app/services/policies.py`
- `app/routes/parent_policies.py`
- `app/policy_sync.py`
- `app/policy_lab_agent.py`
- `templates/parent_applications.html`
- `templates/parent_dashboard_real.html`
- `evidence/TASK-059-application-list.md`
