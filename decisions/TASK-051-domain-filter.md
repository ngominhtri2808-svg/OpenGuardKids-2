# Quyết định TASK-051 — Bộ lọc tên miền

- Trạng thái: Thiết kế prototype đã triển khai; chờ chủ dự án xác minh.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F2-03/TASK-051; phụ thuộc TASK-037 và TASK-042.

## Quy tắc

- `DomainFilterPolicy` nhận danh sách miền gốc allow/block chuẩn hóa dạng lowercase, không wildcard, mỗi danh sách không trùng và không vượt giới hạn schema.
- Rule miền khớp miền gốc và hostname con theo ranh giới dấu chấm; `bad.example` không khớp `notbad.example`.
- Ngoại lệ an toàn chính xác đã cấu hình được xét trước block. Rule không khớp được chuyển tiếp tới upstream resolver.
- `LocalDnsFilteringProxy` chỉ bind địa chỉ loopback; mặc định `127.0.0.1:53`. Resolver upstream IPv4 phải được cấu hình tường minh. Bản prototype hiện hỗ trợ UDP DNS và trả `REFUSED` cho truy vấn bị chặn.
- Policy tải về được validate trước khi cache; sai schema bị từ chối.
- Mâu thuẫn allow/block cho cùng một miền bị từ chối; chưa có ngoại lệ allow sâu hơn lồng trong miền block.

## Phạm vi chưa chốt

Checklist còn điểm cần chủ dự án chốt về bộ 50 hay 60 miền và danh sách educational 20 miền. Không tự tạo danh sách miền thật hoặc tuyên bố đạt ngưỡng 95% trên bộ dữ liệu đã duyệt. Verifier chỉ dùng miền `.example` tổng hợp; chưa bind cổng 53, đổi DNS Windows, gửi truy vấn tới upstream, kiểm tra TCP/DoH hoặc chạy bộ acceptance trên máy lab.

## Đầu ra

`app/schemas/domains.py`, `app/dns_filter.py`, validation policy tại `app/policy_sync.py` và `app/services/policies.py`, cùng `scripts/verify_task051_domain_filter.py`.

