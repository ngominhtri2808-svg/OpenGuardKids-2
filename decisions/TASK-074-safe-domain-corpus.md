# Quyết định TASK-074 — Bộ miền kiểm thử an toàn

- Trạng thái: Done — chủ dự án chạy verifier PASS ngày 2026-12-06.
- Người quyết định cuối cùng: Chủ dự án.
- Phụ thuộc: TASK-002, TASK-052; dùng logic khớp miền đã có ở TASK-051.
- Nguồn danh mục tham khảo: `catalogs/classification_catalog_seed_240.json` (SHA-256 được ghim trong manifest).

## Chốt cách đếm

Checklist có hai cách đếm: TASK-074 yêu cầu 50 miền và 20 miền giáo dục; các nhóm phụ lục cộng thành 60 (20 giáo dục, 10 giải trí, 8 xã hội, 7 trò chơi, 5 mô phỏng endpoint DoH, 10 mô phỏng). TASK-075 hỏi tỷ lệ trên mẫu số được duyệt, và ghi chú rủi ro nêu rõ phương án 50 miền cần chặn thì ngưỡng 95% là 48/50.

Để giữ cả hai mục tiêu, corpus có 70 ca riêng biệt: 50 BLOCK và 20 ALLOW giáo dục. Giữ đủ sáu số lượng phụ lục (20 + 10 + 8 + 7 + 5 + 10 = 60); 40 mục ngoài giáo dục nằm trong 50 BLOCK, thêm 10 ca `BLOCK_CONTROL` tổng hợp để đủ mẫu số chặn. TASK-075 dùng 50 BLOCK làm mẫu số tỷ lệ chặn và 20 EDUCATION/ALLOW làm mẫu số chặn nhầm. Đây là cách đếm cho bộ acceptance, không biến số gợi ý của workbook thành policy.

## An toàn và giới hạn

- Tất cả hostname kết thúc bằng miền dành riêng `.example`; không thể trỏ đến dịch vụ công khai thật.
- Nhãn mô tả loại ca kiểm thử, không khẳng định hostname tương ứng một dịch vụ thật. Nhóm `DOH_ENDPOINT_SIMULATION` chỉ mô phỏng nhãn endpoint để thử quyết định policy; không kiểm thử nhận diện hay chặn giao thức DoH (nhiệm vụ riêng TASK-076).
- `approval_status` là `test_only`. Verifier dựng policy trong bộ nhớ để so khớp kết quả; manifest không được nạp vào server, agent, DNS Windows hoặc policy phụ huynh.
- Không dùng list 240 mục làm corpus chạy thật; các mục nguồn vẫn `reference_only`/`unreviewed`.

## Đầu ra

- Manifest có label, category và expected action: `catalogs/task074_safe_domain_corpus.json`.
- Kiểm tra đếm, nguồn, nhãn và hành vi chính sách không gửi mạng: `scripts/verify_task074_safe_domains.py`.

## Nghiệm thu

Chủ dự án chạy `scripts/verify_task074_safe_domains.py` trong Windows PowerShell ngày 2026-12-06; số lượng, phân nhóm, expected action và hành vi subdomain đều PASS. Biên bản: `evidence/TASK-074-safe-domain-corpus.md`. TASK-074 không yêu cầu chạy DNS proxy, đổi resolver hoặc bật policy thật.
