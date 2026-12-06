# TASK-070 — Minh bạch hai chiều

## Quyết định thiết kế

- Trẻ nhận một phiên xem chỉ đọc khi phụ huynh bấm **Chuyển giao cho trẻ** trong hồ sơ cụ thể. Server lưu hash token, parent scope, child scope, thời điểm tạo/hết hạn và thu hồi; thời hạn 30 phút. Child-view URL không chứa ID hồ sơ, tránh đổi path để thử hồ sơ khác.
- Khi chuyển giao, trình duyệt xóa cookie parent và nhận cookie child-view HttpOnly/SameSite=Strict, Path giới hạn `/child-view`. Phụ huynh đăng nhập lại sau khi trẻ thoát/hết phiên.
- Trang báo cáo dùng cùng hàm tổng hợp và context với TASK-068 để số liệu cùng hồ sơ và cùng khoảng thời gian.
- Nhật ký trẻ là projection chỉ gồm các action đổi quota/lịch/app/domain của chính hồ sơ; hiển thị thời gian và before/after theo cách dễ hiểu, không hiển thị IP/actor ID/full audit hay SHA-256. Parent tiếp tục dùng audit đầy đủ ở TASK-069.
- Child-view không được sửa policy, xem hồ sơ khác, quyết định yêu cầu hoặc gọi route parent. Session được kiểm tra ownership từ DB ở mỗi request; hết hạn/thu hồi sẽ quay về đăng nhập.
- Dự án chưa có tài khoản/PIN định danh riêng cho trẻ. Chế độ này là bàn giao có giám sát và gắn với một hồ sơ, không chứng minh danh tính của người đang cầm trình duyệt.

## Phạm vi triển khai

- `app/models.py`, `app/security/child_view_sessions.py`: session child-view ngắn hạn, lưu token hash.
- `app/routes/child_view.py`: parent handoff, report, child-safe policy log, exit/revoke.
- `app/routes/parent_usage_reports.py`: helper report context dùng chung với trang phụ huynh.
- `templates/parent_dashboard_real.html`: nút chuyển giao có CSRF.
- `templates/child_friendly_report.html`, `templates/child_policy_history.html`: điều hướng, báo cáo và nhật ký trẻ.

## Nghiệm thu

Chủ dự án xác nhận các bước đối chiếu trình duyệt đạt ngày 2026-12-05; biên bản tại `evidence/TASK-070-child-view.md`. Không chạy kiểm thử tự động mới trong lượt triển khai. TASK-070 được đánh dấu Done.
