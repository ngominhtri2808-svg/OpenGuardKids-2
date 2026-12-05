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

