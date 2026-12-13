# Biên bản xác minh TASK-052 — Bảng phân loại

- Trạng thái: Verifier PASS ngày 2026-12-05; TASK-052 Done theo các tiêu chí danh mục. Policy chạy thật chưa được duyệt.
- Người kiểm tra: Chủ dự án.
- Nguồn: `tai-lieu-goc/OpenGuardKids_DanhMuc_PhanLoai_240.xlsx`, sheet `DanhMuc_240` và `ChinhSach_6_11`.
- Mục tiêu: tối thiểu 200 mục, đủ sáu nhóm, không đưa hostname người lớn thật vào seed kiểm thử.

## Import dữ liệu

Importer dùng Python standard library để đọc XLSX theo kiểu giá trị, giữ nguyên file nguồn và ghi SHA-256 nguồn vào catalog. Chạy trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\import_task052_catalog.py
```

Đầu ra được tạo tại `catalogs/classification_catalog_seed_240.json`. Catalog được đánh dấu `reference_only`; mọi mục là `unreviewed`. Importer không cập nhật chính sách server, agent hay DNS.

## Verifier

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task052_catalog.py
```

Kết quả mong đợi:

- `Source provenance and reference-only/unreviewed status: PASS`
- `240 items, six required categories, 40 items per category, and unique IDs: PASS`
- `All source fields are populated and suggested-action counts are preserved: PASS`
- `Domains, app/game identifiers, and abstract category/pattern rules are distinct: PASS`
- `No real age-inappropriate domain is included in the seed catalog: PASS`
- `Repeated domain entries remain separate catalog records across categories: PASS`
- `TASK-052 catalog verification: PASS (reference data only; no runtime policy activated)`

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05 trong Windows PowerShell tại `G:\open`; toàn bộ kết quả:

```text
Source provenance and reference-only/unreviewed status: PASS
240 items, six required categories, 40 items per category, and unique IDs: PASS
All source fields are populated and suggested-action counts are preserved: PASS
Domains, app/game identifiers, and abstract category/pattern rules are distinct: PASS
No real age-inappropriate domain is included in the seed catalog: PASS
Repeated domain entries remain separate catalog records across categories: PASS
TASK-052 catalog verification: PASS (reference data only; no runtime policy activated)
```

## Ghi chú chuyển task

Workbook có 130 Website, 71 Application và 39 Game. Có 83 hostname cụ thể; phần còn lại gồm rule/category, process name, game title hoặc pattern tổng quát. Mười hostname cụ thể là subdomain, chưa nhận trực tiếp bởi validator root-domain TASK-051. Hai hostname được dùng ở hai mục/category khác nhau. Chưa tạo dataset acceptance 50/60 domain cho TASK-051; danh mục seed không thay thế danh sách test đã duyệt.

