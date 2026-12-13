# Quyết định TASK-052 — Bảng phân loại

- Trạng thái: TASK-052 Done theo verifier; catalog vẫn là dữ liệu tham khảo, chưa duyệt thành policy.
- Người quyết định cuối cùng: Chủ dự án.
- Nguồn: `tai-lieu-goc/OpenGuardKids_DanhMuc_PhanLoai_240.xlsx`, do chủ dự án cung cấp.

## Cách giữ dữ liệu

- Giữ nguyên 240 `id` ổn định và các trường nội dung của workbook; không sửa file nguồn.
- Nhập sáu category cùng mô tả/ghi chú riêng từ sheet `ChinhSach_6_11`.
- Gắn `identifier_kind` để phân biệt hostname, process name, game title và các `category:`/`pattern:`/`source:`/`state:`/`rating:` trừu tượng.
- Domain/hostname trùng vẫn được giữ thành nhiều item nếu khác ID/category; không gộp mất ngữ cảnh phân loại.
- Đặt toàn bộ catalog ở trạng thái `reference_only`; từng mục `unreviewed`. `suggested_action` chỉ là giá trị nguồn tham khảo, chưa kích hoạt rule cho agent.
- Không biến tên ứng dụng/game thành rule TASK-049 vì workbook chưa có SHA-256.
- Các bản ghi nhóm không phù hợp lứa tuổi trong seed chỉ dùng category/pattern/app/game identifier; không đưa hostname người lớn thật vào bộ dữ liệu này.

## Nội dung nguồn đã nhập

- 240 mục, 6 nhóm, mỗi nhóm 40.
- 130 Website, 71 Application, 39 Game.
- 83 hostname cụ thể; 80 rule/category/reference dạng trừu tượng trên toàn danh mục.
- Hành động gợi ý nguồn: 40 ALLOW, 120 LIMIT, 40 BLOCK, 40 REVIEW.
- Có hai hostname được lặp giữa các mục/category; lưu riêng theo ID.

Các con số kiểm tra checksum nguồn và chi tiết xác minh nằm trong `evidence/TASK-052-catalog-verification.md`. Cần duyệt policy riêng ở TASK-053 và xử lý các hostname con trước khi chuyển domain list sang TASK-051.

