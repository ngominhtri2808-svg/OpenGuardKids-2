# Biên bản xác minh TASK-037 — Tải policy mới

- Ngày: 2026-12-04
- Người kiểm tra: Chủ dự án
- Cách chạy: Windows PowerShell; database tổng hợp trong thư mục tạm, token và khóa tổng hợp trong bộ nhớ.
- Trạng thái: Logic tải, xác minh chữ ký và áp dụng policy PASS; HTTP/TLS qua mạng thật còn chờ tích hợp.

## Kết quả

Chủ dự án chạy `scripts/verify_task037_policy_download.py`; verifier báo:

- `Authenticated GET /policy returns the newest signed policy for its device: PASS`
- `Agent verifies signature and applies policy over the demo cache: PASS`
- `Known current version returns HTTP 304: PASS`
- `Changed server policy is verified and cached within 60 seconds: PASS`
- `Client version ahead of server is rejected (HTTP 409): PASS`
- `Agent rejects modified policy content without replacing its cache: PASS`
- `Agent rejects a policy scoped to another device: PASS`
- `Agent rejects an expired policy: PASS`
- `Server refuses to deliver a policy with a corrupt stored signature: PASS`
- `Missing bearer token rejected (HTTP 401): PASS`
- Kết thúc `TASK-037 policy-download verification: PASS`; database tạm đã được xóa, không in bí mật.

## Còn chờ

Verifier gọi route trực tiếp trong cùng tiến trình và mô phỏng đổi policy; chưa kiểm tra HTTP socket/TLS hoặc mạng thật. Việc nối fetch và chu kỳ polling vào tray/Windows Service vẫn thuộc bước tích hợp agent.
