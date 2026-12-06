# TASK-069 — Nhật ký thay đổi

## Quyết định thiết kế

- Ghi vào `audit_records` trong cùng giao dịch DB với thay đổi để audit không thể tách rời policy/quyết định đã commit.
- Phạm vi thay đổi hiện có của portal: hạn mức, lịch tuần, luật ứng dụng, luật tên miền và quyết định của phụ huynh cho yêu cầu thêm giờ/báo chặn nhầm. Enrollment tiếp tục được ghi; fingerprint tối thiểu là snapshot sau khi ghép, không ghi secret.
- Mỗi bản ghi chứa actor type/ID, action, loại và ID đối tượng, parent scope, thời điểm UTC, IP và before/after. IP, before/after mã hóa AES-GCM theo AAD riêng. Snapshot chỉ gồm các trường đã xác thực của thay đổi, không chứa password, bearer token, credential hoặc khóa ký.
- Thêm trang `/parent/children/{child_id}/audit`; chỉ session parent sở hữu child được xem, giới hạn 100 mục gần nhất, giải mã chỉ khi render và đặt `Cache-Control: no-store`.
- Hiển thị giờ Việt Nam UTC+7. Trạng thái audit chỉ chứng minh máy chủ đã ghi quyết định/cấu hình; không chứng minh agent đã nhận hoặc enforcement đã chạy.

## Phạm vi triển khai

- `app/services/audit_log.py`: snapshot policy, mã hóa IP/giá trị và ghi bản ghi trong transaction.
- `app/routes/parent_policies.py`: audit bốn loại policy cùng quyết định yêu cầu.
- `app/routes/parent_audit.py` và `templates/parent_audit.html`: route/trang nhật ký có ownership scope.
- `app/services/enrollment.py`: audit giá trị fingerprint tối thiểu sau khi ghép thiết bị.
- `templates/parent_dashboard_real.html`: liên kết từ hồ sơ trẻ.

## Nghiệm thu

Verifier tự động `scripts/verify_task069_audit_log.py` PASS ngày 2026-12-05 trên database tạm: bốn loại policy, hai quyết định, actor/time/IP, before/after mã hóa, nội dung trang và quyền xem chéo gia đình. TASK-069 Done theo tiêu chí phần mềm. Handler được gọi trực tiếp vì thiếu `httpx2` cho FastAPI TestClient; thao tác trình duyệt/lab chưa được kiểm tra.
