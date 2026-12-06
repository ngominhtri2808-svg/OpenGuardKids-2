# Biên bản TASK-075 — Nghiệm thu bộ lọc

- Trạng thái: Done — verifier PASS.
- Môi trường: Windows 11 build 26300; Windows PowerShell tại `G:\open`; Python 3.14.10 trong `.venv`; mock DNS upstream và proxy chỉ bind loopback.
- Người kiểm tra: Chủ dự án.
- Ngày/giờ: 2026-12-06 12:47:08 (+07:00), theo báo cáo verifier.
- Phạm vi: 50 BLOCK, 20 EDUCATION/ALLOW; DNS proxy loopback cùng mock upstream loopback.

## Tiêu chí

- Block rate ít nhất 95% (48/50 trở lên).
- Education false positives: 0/20.
- Kiểm tra hostname con, ranh giới suffix, ngoại lệ school portal, và 8 rewrite CNAME SafeSearch.
- Không gửi truy vấn ra Internet, không đổi DNS Windows, không kích hoạt policy trong portal/agent.

## Cách chạy

Trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task075_filter_acceptance.py
```

Verifier tạo bảng kết quả chi tiết ở `evidence/TASK-075-domain-results.json`.

## Kết quả thực tế

```text
Block success rate: 50/50 (100.0%); minimum 48/50: PASS
Education false positives: 0/20; maximum 0: PASS
Education cases forwarded: 20/20: PASS
Education/block subdomains and suffix lookalike boundary: PASS
Configured safety exception precedes explicit block: PASS
SafeSearch CNAME rewrites: 8/8: PASS
Per-domain report written: G:\open\evidence\TASK-075-domain-results.json
TASK-075 filter acceptance: PASS (loopback-only mock upstream; no Windows DNS change)
```

Kết quả theo từng miền và thông tin môi trường được lưu trong `TASK-075-domain-results.json`. Kết quả đo xác nhận xử lý DNS proxy với luật tường minh trên fixture tổng hợp; không phải phép đo độ chính xác phân loại trên website thật, cũng không xác nhận DNS adapter/trình duyệt Windows.
