# Quyết định TASK-075 — Nghiệm thu bộ lọc

- Trạng thái: Done — chủ dự án chạy verifier PASS ngày 2026-12-06.
- Người quyết định cuối cùng: Chủ dự án.
- Phụ thuộc: TASK-074, TASK-051, TASK-053, TASK-054, TASK-042.

## Cách đo

- Dùng đúng corpus TASK-074: 50 ca BLOCK và 20 ca EDUCATION/ALLOW; ngưỡng chặn tối thiểu là 48/50 (95%) và education false positive tối đa 0/20.
- Đưa từng truy vấn UDP vào `LocalDnsFilteringProxy` đang bind cổng loopback ngẫu nhiên. Upstream là UDP mock cũng bind loopback, không truy vấn Internet.
- Ca BLOCK đạt nếu proxy trả `REFUSED` và không chuyển tiếp lên mock upstream. Ca EDUCATION đạt nếu không bị chặn, được chuyển tiếp tới mock và nhận `NOERROR`.
- Kiểm tra thêm hostname con, suffix lookalike, ngoại lệ school portal chạy trước luật block, và toàn bộ 8 rewrite CNAME trong `catalogs/safe_search_policy_strict.json`.
- Mỗi miền được ghi thành hàng kết quả; verifier sinh `evidence/TASK-075-domain-results.json` cùng ngày giờ/môi trường khi chạy.

## Giới hạn diễn giải

`category` trong fixture là nhóm lấy mẫu; expected action là luật miền rõ ràng của bài nghiệm thu. Các miền trong `ENTERTAINMENT`, `SOCIAL`, `GAMES` bị đặt làm ca BLOCK tường minh cho bài lọc này, không thay đổi mapping `LIMIT` đã duyệt ở TASK-053. Kết quả không đo độ chính xác phân loại trên website thật, không chứng minh trình duyệt Windows đang dùng proxy, không thử DoH protocol và không đổi DNS adapter. Cấu hình SafeSearch chỉ được kiểm tra CNAME qua DNS packet với mock; đây không phải xác minh nội dung trang.

## Đầu ra

- Verifier loopback: `scripts/verify_task075_filter_acceptance.py`.
- Bảng kết quả theo từng case: `evidence/TASK-075-domain-results.json` (được tạo khi chạy verifier).
- Biên bản: `evidence/TASK-075-filter-acceptance.md`.

Chủ dự án đã chạy verifier ngày 2026-12-06: 50/50 BLOCK, 0/20 education false positive, subdomain/suffix boundary, safety exception và 8/8 SafeSearch CNAME đều PASS. Bảng theo từng miền ở `evidence/TASK-075-domain-results.json`; biên bản ở `evidence/TASK-075-filter-acceptance.md`. TASK-075 Done theo acceptance fixture loopback.
