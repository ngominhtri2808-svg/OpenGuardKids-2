# Biên bản xác minh TASK-051 — Bộ lọc tên miền

- Trạng thái: Verifier logic tổng hợp PASS ngày 2026-12-05; kiểm thử DNS/acceptance trên máy lab còn chờ.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell, virtualenv tại `G:\open`.
- Phạm vi: miền gốc/miền con, allow/block, ngoại lệ an toàn, DNS REFUSED packet, cấu hình wildcard và giới hạn bind loopback.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task051_domain_filter.py
```

Chạy PowerShell thường; verifier chỉ dùng miền `.example` tổng hợp, không bind cổng DNS và không gửi truy vấn ra mạng.

## Kết quả mong đợi

- `Synthetic 50-domain block set and 20-domain allow set: PASS`
- `Allowed education roots and subdomains pass without false positives: PASS`
- `Blocked root and child match; lookalike suffix does not: PASS`
- `Approved safety portal is passed before the explicit block rule: PASS`
- `Blocked DNS question receives a REFUSED DNS response: PASS`
- `Wildcard policy rules and malformed DNS packets are rejected: PASS`
- `DNS proxy refuses a non-loopback bind address: PASS`
- `TASK-051 domain-filter verification: PASS`

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05 trong Windows PowerShell tại `G:\open`; toàn bộ kiểm tra tổng hợp PASS:

```text
Synthetic 50-domain block set and 20-domain allow set: PASS
Allowed education roots and subdomains pass without false positives: PASS
Blocked root and child match; lookalike suffix does not: PASS
Approved safety portal is passed before the explicit block rule: PASS
Blocked DNS question receives a REFUSED DNS response: PASS
Wildcard policy rules and malformed DNS packets are rejected: PASS
DNS proxy refuses a non-loopback bind address: PASS
TASK-051 domain-filter verification: PASS (reserved synthetic domains; no DNS traffic sent)
```

## Còn chờ

Checklist yêu cầu DNS proxy lab và acceptance trên danh sách được duyệt (50/60 miền chưa chốt, cùng 20 miền giáo dục). Chưa chạy resolver thực, chưa đổi cấu hình DNS Windows, chưa đo tỷ lệ chặn thật/false positive. Verifier synthetic không thay bằng chứng đó.


## Nghiệm thu resolver Windows trong VM ngày 11/12/2026 — PASS

- Môi trường: VM `OpenGuardKids-Lab`, Windows Service đã ghép đôi lượt 18444, policy ký v8 (`scripts/prepare_task051_dns_policy.py --apply`: chặn `blocked-demo.example`, `games-demo.example`, `example.net`; giữ quota và luật ứng dụng v7). Checkpoint `Before TASK-051-054 DNS proxy 2026-12-11`.
- Default Switch trong VM đã nhận DHCP (`172.25.223.30/20`, DNS `172.25.208.1`, ra Internet được). Enrollment cũ ghép đôi không có `dns_upstream` nên service chưa mở proxy. Đã đặt upstream `172.25.208.1` cho enrollment hiện có và khởi động lại; listener UDP/TCP `127.0.0.1:53` thuộc đúng PID service. Mã nguồn có lệnh quản trị mới `python -m app.windows_service set-dns-upstream IPV4|off`.
- Lỗi tìm thấy và đã sửa trong `app/dns_filter.py`: resolver ICS của Default Switch từ chối TCP, proxy trả SERVFAIL thiếu phần câu hỏi → Windows báo "Bad DNS packet" cho miền được phép qua TCP. Bản sửa: SERVFAIL giữ câu hỏi; TCP upstream không kết nối được thì chuyển sang UDP (nhớ 5 phút; trả lỗi nếu UDP bị cắt cụt). Hồi quy `scripts/verify_task054_dns_answers.py` PASS.
- Gói nâng cấp `dist/vm-acceptance-20261211-002500/task054-dns-answers` (SHA-256 `720EF990…DA18CD`) cài PASS. Truy vấn trực tiếp `127.0.0.1` từ PowerShell trong VM:

| Tên | UDP | TCP |
| --- | --- | --- |
| `blocked-demo.example`, `www.blocked-demo.example` (miền con), `games-demo.example`, `example.net` | REFUSED | REFUSED |
| `www.wikipedia.org` (cho phép) | CNAME + A | CNAME + A (trước bản sửa: Bad DNS packet) |

- Tray hiện thông báo "Website … bị chặn. Lý do: Tên miền này nằm trong danh sách bị chặn. Người đặt luật: Phụ huynh."
- Resolver Windows: `lab_dns.ps1 -Mode Apply` (sao lưu DNS adapter) → `Resolve-DnsName` hệ thống: `example.net` REFUSED, Wikipedia phân giải bình thường. Edge mở `example.net` báo "can't reach this page" và Tray giải thích lý do chặn. Sau thử nghiệm `lab_dns.ps1 -Mode Restore` trả DNS về `172.25.208.1`, xóa tệp sao lưu.
- Kết hợp kết quả TASK-075 (50/50 chặn, 0/20 chặn nhầm; chạy lại PASS sau bản sửa), tiêu chí TASK-051 đạt. Chủ dự án rà soát và xác nhận **Done** ngày 11/12/2026.

> Dọn file 13/12/2026: các gói cài cũ nhắc trong tài liệu này đã xoá khỏi `dist/`. SHA-256 được giữ để đối chiếu.
