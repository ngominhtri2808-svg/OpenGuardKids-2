# TASK-034 — Phiên bản chính sách

- Ngày cập nhật: 2026-12-04
- Trạng thái: Hoàn thành việc lưu bản chính sách có phiên bản; từ TASK-035, mỗi bản mới cũng được ký Ed25519 trước khi lưu.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F4-02/trang 7; phụ thuộc quyền sở hữu ở TASK-008 và lược đồ dữ liệu ở TASK-007.

## Thiết kế

- `save_policy_version()` tạo một bản chính sách bất biến mới mỗi khi có thay đổi, tăng `version` riêng cho từng trẻ (bắt đầu từ 1) và giữ lại các phiên bản cũ.
- Trước khi lưu, dịch vụ xác minh trẻ thuộc phụ huynh thực hiện thao tác. Nội dung phải là đối tượng JSON hợp lệ, được chuẩn hóa khóa/mã hóa ký tự rồi mã hóa AES-GCM bằng `DataCipher` với mục đích `policies.payload`.
- Ràng buộc duy nhất `(child_id, version)` trong lược đồ là lớp bảo vệ bổ sung cho việc đánh số. Mỗi thay đổi được lưu thành một hàng mới, không ghi đè hàng cũ.
- Khi TASK-034 hoàn tất, các cột chữ ký còn chứa giá trị đánh dấu vì TASK-035 chưa bắt đầu. TASK-035 đã thay đổi quy tắc này: dịch vụ bắt buộc có khóa riêng để ký mỗi bản mới. Bản ghi lịch sử tạo trước TASK-035 cần được tạo lại hoặc ký lại trước khi phân phối cho agent.
- Chưa có API/bảng điều khiển để ghi chính sách vì chức năng đăng nhập/bảng điều khiển chưa được nối. Phạm vi task này là dịch vụ lưu và đọc bản chính sách có phiên bản.

## Kiểm tra

Ngày 2026-12-04, chủ dự án chạy `scripts/verify_task034_policy_versions.py`; mọi phép kiểm tra đều PASS. Biên bản: `evidence/TASK-034-policy-version-verification.md`. Trình xác minh dùng cơ sở dữ liệu tạm/khóa giả lập để xác nhận hai lần lưu lần lượt tạo phiên bản 1 và 2, nội dung giải mã chính xác, bộ đếm phiên bản riêng theo từng trẻ, từ chối phụ huynh sửa chính sách của trẻ khác và từ chối số JSON không hợp lệ. TASK-034 được đánh dấu hoàn thành. TASK-035 sau đó đã bổ sung việc ký và xác minh tính toàn vẹn cho các phiên bản mới.
