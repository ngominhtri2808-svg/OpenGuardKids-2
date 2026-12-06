# Biên bản TASK-074 — Bộ miền kiểm thử an toàn

- Trạng thái: Done — verifier PASS.
- Môi trường kiểm tra: Windows PowerShell, Python trong `.venv`, thư mục `G:\open`.
- Người kiểm tra: Chủ dự án.
- Ngày: 2026-12-06.

## Đầu ra

Manifest: `catalogs/task074_safe_domain_corpus.json`.

Phương án đếm được ghi tại `decisions/TASK-074-safe-domain-corpus.md`: 50 ca BLOCK và 20 ca EDUCATION/ALLOW (70 hostname riêng biệt); 60 mục theo số lượng phụ lục được giữ đầy đủ, thêm 10 ca BLOCK_CONTROL để tách rõ mẫu số 50 cần chặn.

Mọi hostname là fixture `.example` dành cho tài liệu/kiểm thử. Bộ dữ liệu không phải policy chạy thật và không gửi DNS traffic.

## Xác minh

Chạy trong PowerShell thường tại `G:\open`:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task074_safe_domains.py
```

Kết quả chủ dự án gửi:

```text
70 reserved synthetic hostnames, unique labels, and source provenance: PASS
Appendix category counts and separate 50 BLOCK / 20 education ALLOW denominators: PASS
Every labeled hostname matches its expected policy decision: PASS
Education and block subdomain behavior matches the labeled roots: PASS
TASK-074 corpus verification: PASS (reserved names only; no DNS traffic or runtime policy change)
```
