# Quyết định TASK-053 — Chính sách mặc định 6–11 tuổi

- Trạng thái: Chủ dự án đã duyệt mapping và semantics ngày 2026-12-05; verifier PASS cùng ngày. TASK-053 Done theo phạm vi policy/evaluator prototype.
- Người quyết định cuối cùng: Chủ dự án.
- Nguồn mapping: `tai-lieu-goc/OpenGuardKids_DanhMuc_PhanLoai_240.xlsx`, sheet `ChinhSach_6_11`.
- Xác nhận của chủ dự án: `1A, 2A, 3A`.

## Mapping được duyệt

| Nhóm | Hành động mặc định |
| --- | --- |
| EDUCATION | ALLOW |
| ENTERTAINMENT | LIMIT |
| SOCIAL | LIMIT |
| GAMES | LIMIT |
| AGE_INAPPROPRIATE | BLOCK |
| UNCLASSIFIED | REVIEW |

## Semantics được duyệt

- **ALLOW:** category cho phép nội dung; vẫn chịu khóa toàn cục, quota và lịch.
- **LIMIT:** dùng quota/lịch hiện có. Nếu cả hai chưa có cấu hình giới hạn phù hợp thì từ chối truy cập đến khi phụ huynh duyệt. Giới hạn quota cụ thể tiếp tục do policy quota/lịch riêng quy định, không đặt thêm số mới ở TASK-053.
- **BLOCK:** từ chối mục thuộc nhóm; ngoại lệ an toàn TASK-042 được xét trước.
- **REVIEW:** từ chối tạm đến khi phụ huynh duyệt. Phê duyệt phải đến từ luồng phụ huynh xác thực; evaluator chỉ nhận kết quả boolean từ caller.
- Ngoại lệ an toàn được xét trước category, lock và quota; các quyết định thời gian chặn nội dung thường trước action category.

## Đầu ra và giới hạn

`catalogs/classification_policy_6_11_v1.json` là policy đã duyệt, liên kết checksum tới catalog nguồn. `evaluate_category_access()` trả quyết định logic, không tự khóa Windows, đóng tiến trình hoặc thay đổi DNS. Chưa nối evaluator với agent, DNS proxy, policy server hay UI phụ huynh; approval boolean hiện do caller cung cấp. Không tuyên bố các luồng đó đã được triển khai.

Verifier kiểm tra sáu nhóm, quota/lịch, phê duyệt phụ huynh và ưu tiên ngoại lệ an toàn bằng dữ liệu tổng hợp; chủ dự án xác nhận PASS ngày 2026-12-05. TASK-053 hoàn tất theo phạm vi logic prototype. Việc nối evaluator vào agent, DNS proxy, policy server và UI phụ huynh thuộc các công việc tích hợp sau.

