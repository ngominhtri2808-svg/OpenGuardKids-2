# Biên bản TASK-060 — Cấu hình danh sách tên miền

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex (UI/API)
- Người nghiệm thu lab: Chủ dự án
- Trạng thái: Đạt xác minh portal/preview/agent (Done)

## Đầu ra

- Dashboard liên kết trang **Tên miền** theo hồ sơ trẻ.
- Hai danh sách một miền mỗi dòng: block/allow; miền gốc chuẩn hóa, giới hạn/schema dùng `DomainFilterPolicy`.
- Lưu policy mới đã mã hóa/ký, giữ nguyên quota, lịch, app rules và các trường khác.
- Preview policy đã lưu cho hostname, không gửi DNS request. Safety exceptions có trong policy được ưu tiên.
- Agent lab xác minh/cache policy và hiển thị danh sách miền đã đồng bộ.

## Kết quả chủ dự án đã xác nhận

- Lưu danh sách và tải lại vẫn thấy policy version 15: PASS.
- `sub.blocked.example: block (block_rule; luật: blocked.example)`: PASS.
- `sub.allowed.example: allow (allow_rule; luật: allowed.example)`: PASS.
- Agent nhận `applications empty; domains: block=[blocked.example]; allow=[allowed.example]`: PASS.
- Sau khi xóa miền thử, agent nhận `applications empty; domains: block=[]; allow=[]`: PASS.
- `sub.blocked.example: forward (no_matching_rule)`: PASS.
- Không thay DNS adapter, router hoặc Windows resolver trong task này. Preview và agent lab không chặn lưu lượng thật.

## Ghi chú nghiệm thu

Môi trường: Windows PowerShell và portal/agent lab. Người kiểm tra: Chủ dự án. Ngày: 2026-12-05. Policy version 15 được xác nhận trước khi xóa; phiên bản policy sau khi xóa chưa được ghi lại. Verifier tự động không chạy trong lượt này.
