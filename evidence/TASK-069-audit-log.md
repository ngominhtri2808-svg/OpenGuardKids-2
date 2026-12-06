# Biên bản TASK-069 — Nhật ký thay đổi

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex
- Trạng thái: Done theo tiêu chí phần mềm; verifier tổng hợp PASS ngày 2026-12-05.

## Đã triển khai

- Ghi audit cùng transaction khi lưu quota, lịch tuần, luật ứng dụng, luật tên miền, và khi phụ huynh quyết định yêu cầu thêm giờ/báo chặn nhầm.
- Ghi actor type/ID, action, object type/ID, parent scope, UTC timestamp, IP cùng before/after snapshot.
- Mã hóa IP và snapshot trước/sau bằng AES-GCM với AAD riêng; chỉ lưu các trường policy hợp lệ/quyết định, không lưu credential.
- Trang `/parent/children/{child_id}/audit` liệt kê 100 mục gần nhất, giải mã khi render, chỉ dành cho parent sở hữu child và không cache.
- Enrollment audit hiển thị fingerprint tối thiểu làm giá trị mới; credential không được đưa vào snapshot.

## Kết quả xác minh

Chạy `scripts/verify_task069_audit_log.py`:

- Quota, schedule, application, domain, and both request decisions save successfully: PASS
- Every successful change has actor, time, encrypted IP, and encrypted before/after values: PASS
- Before/after snapshots match all four policy types and both request decisions: PASS
- Owner's audit page shows decrypted IP and values, without credentials: PASS
- Parent cannot view another family's audit history: PASS
- TASK-069 audit-log verification: PASS (temporary database removed; synthetic data only)

Verifier dùng database SQLite tạm và dữ liệu giả lập; đã xóa sau khi chạy. Handler và trang audit được gọi trực tiếp vì FastAPI TestClient trong môi trường này cần package `httpx2` chưa có. Chưa kiểm tra qua trình duyệt hoặc dữ liệu agent trên lab.
