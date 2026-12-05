# Biên bản TASK-057 — Màn hình hạn mức

- Ngày triển khai UI: 2026-12-05
- Người thực hiện: Codex
- Trạng thái: Đạt các tiêu chí TASK-057; portal save/reload và agent lab sync đều được chủ dự án xác minh.

## Prototype

Portal phụ huynh `/parent/dashboard` liệt kê hồ sơ trẻ thuộc tài khoản đã đăng nhập. Trang `/parent/children/{child_id}/quota` cho nhập hạn mức ngày thường/cuối tuần, số nguyên 0–1440 phút/ngày. PUT được bảo vệ bằng session, CSRF, same-origin và ownership. Backend cập nhật `daily_quota`, giữ phần policy khác, mã hóa payload, ký Ed25519 và tạo version mới. Sau reload, trang đọc lại policy server.

Đường `/quota` trong `app.dashboard_demo` vẫn là demo localStorage; không dùng nó để nghiệm thu TASK-057.

Dashboard lab có nút tạo pairing code dựa trên route consent/version hiện hữu. Consent statement được hiển thị trước xác nhận; code chỉ được tạo khi người dùng xác nhận, dùng một lần và hết hạn sau 10 phút. `app.policy_lab_agent --enroll` nhận code bằng prompt ẩn, không in hoặc lưu credential, rồi polling `/policy` mỗi 5 giây và chỉ cache policy sau khi kiểm chữ ký, child/device scope và version. Khóa công khai xác minh được xuất riêng bằng `scripts/export_policy_trust.py`; runner không cần private signing key. Đây là runner lab, chưa nối tray/Windows Service và không thực thi hạn mức trên Windows.

Phép thử agent chạy trên Windows bằng API loopback `127.0.0.1:8000`, portal phụ huynh và agent lab trong PowerShell thường. Agent nhận version 1 (`weekday=100`, `weekend=200`), sau đó chủ dự án lưu hạn mức mới trên portal.

## Kết quả theo tiêu chí checklist

- Chủ dự án xác nhận thao tác lưu hạn mức trả HTTP 200.
- Chủ dự án tải lại trang hạn mức, xác nhận các giá trị vẫn giữ nguyên và trang hiển thị version policy mới: PASS (2026-12-05).
- Chủ dự án xác nhận agent áp dụng version 2 (`weekday=123`, `weekend=323`) trong dưới 1 giây sau khi lưu; stopwatch được dùng để đo: PASS (2026-12-05).
- API log ghi `GET /policy` trả HTTP 200; agent hiển thị đúng version và hai giá trị mới.
- Kết luận: TASK-057 Done theo tiêu chí lưu/đọc lại và agent nhận policy mới trong 60 giây. Phạm vi nghiệm thu không bao gồm thực thi khóa hoặc áp hạn mức vào Windows Service.
