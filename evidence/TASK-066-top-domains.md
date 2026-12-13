# Biên bản TASK-066 — Xếp hạng tên miền

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex
- Trạng thái: Done — verifier với miền tổng hợp an toàn PASS.

## Đã triển khai

- Thêm báo cáo top 10 miền theo số event `domain_query` trong tám tuần gần nhất.
- Gộp miền không phân biệt hoa/thường; sắp lượt giảm dần, tie-break theo tên miền.
- Chỉ dữ liệu đúng hồ sơ trẻ được tổng hợp; subject được giải mã khi render, response không cache.
- `blocked_domain` và event ngoài khoảng không được cộng vào ranking; không có dữ liệu thì báo trạng thái rỗng.

## Xác minh

Chủ dự án chạy `scripts/verify_task066_top_domains.py` ngày 2026-12-05:

- Thirteen safe domains rank by known query counts; exact top ten: PASS
- Repeated query events aggregate and alphabetical tie-break is deterministic: PASS
- Blocked events, out-of-window events, and another child's queries are excluded: PASS
- No-event profile returns an explicit empty ranking: PASS
- TASK-066 top-domains verification: PASS (temporary database removed; reserved synthetic domains only)

Verifier dùng database tạm và miền dành riêng `.example`; dữ liệu tạm được xóa sau chạy. TASK-066 Done theo tiêu chí ranking. Agent lab chưa gửi telemetry domain đầy đủ nên portal có thể vẫn hiển thị trạng thái rỗng.

## Bổ sung 12/12/2026 — dữ liệu từ Windows Agent

Môi trường: VM `OpenGuardKids-Lab`, gói `domain-visits` SHA-256 `1409A216EF45E92627268827C297846DDA3CCAD5B9528969567E1A080DB28163`, backend 18444, thiết bị `e36d3f38`. Checkpoint `Before domain-visits upgrade 2026-12-12`.

- PASS — `scripts/verify_domain_visits.py`; hồi quy toàn bộ 76 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`).
- PASS — nâng cấp trong VM: exit 0, giữ ghép đôi, service và Tray `Running`.
- PASS — DNS adapter đặt `127.0.0.1` bằng `lab_dns.ps1 -Mode Apply`; mở `vi.wikipedia.org` và `example.com` bằng Edge của tài khoản trẻ. Hàm báo cáo trên dữ liệu máy chủ trả `wikipedia.org`, `wikimedia.org`, `example.com`, mỗi miền 1 lượt.
- Quan sát: cùng lúc có `bing.com`, `msn.com`, `microsoft.com`, `digicert.com`. Không phân biệt được miền trẻ mở với kết nối nền của Edge/Windows.
- PASS — trang lịch sử của trẻ dựng từ dữ liệu máy chủ có đủ các lần khoá/mở khoá.
- NOT RUN — xem hai trang này bằng Chrome đang đăng nhập; kiểm nội dung bằng `scripts/lab_parent_ui.py domains` và hàm dựng trang.
- Giới hạn của gói `domain-visits` (bản `dns-auto` sau đó đã tự bật DNS, xem [PROGRESS](../PROGRESS.md)): bộ cài không tự đổi DNS của Windows. Chưa chạy `lab_dns.ps1 -Mode Apply` thì trình duyệt không đi qua bộ lọc và báo cáo không có dữ liệu. Service dừng có kiểm soát sẽ trả DNS cũ.
