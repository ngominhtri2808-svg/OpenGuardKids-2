# TASK-039 — Chạy ngoại tuyến

- Yêu cầu: E06; căn cứ `Checklist_OpenGuard_Kids.md`, trang 4.
- Trạng thái: Verifier logic PASS ngày 2026-12-05; hoàn thành theo phạm vi prototype.
- Quyết định ngoại tuyến: TASK-003, chính sách đã xác minh gần nhất tiếp tục dùng tối đa 7 × 24 giờ.

## Hành vi triển khai

- `LocalStateStore` giữ policy server mới nhất và thời điểm xác minh thành công gần nhất trong kho SQLite cục bộ. Database cũ được nâng cấp bằng cách dùng `updated_at` hiện có làm thời điểm xác minh ban đầu.
- `synchronize_policy_once()` ghi trạng thái kết nối máy chủ vào kho cục bộ. Lỗi transport giữ nguyên cache và để status/tray báo mất kết nối; khi callback thành công, status chuyển online. Policy mới chỉ thay cache sau kiểm tra chữ ký, device/child, version và thời hạn ở TASK-037.
- Khi server trả 304, version/payload và timer không đổi; chỉ thời điểm xác minh server được làm mới.
- `offline_policy_status()` tính tuổi xác minh. Trước 7 ngày, cache tiếp tục hiệu lực. Tại đúng 7 ngày, chuyển `limited_fail_open`: tắt cưỡng chế cứng, vẫn giữ policy để hiển thị và giữ ngoại lệ an toàn.
- Timer còn lại tiếp tục giảm dựa trên thời gian policy được lưu; status loopback trả trạng thái policy/tuổi cache/thời gian còn lại, tray hiển thị thông báo tương ứng.
- Policy demo không được coi là chính sách thực và không bật enforcement.

## Giới hạn

Ngày 2026-12-05, chủ dự án chạy `scripts/verify_task039_offline_policy.py`; migration cache, giữ policy/timer khi lỗi mạng, boundary 7 ngày, 304 và policy mới hợp lệ sau phục hồi đều PASS. Biên bản ở `evidence/TASK-039-offline-policy-verification.md`.

Verifier kiểm tra logic bằng thời gian giả lập và callback fetch, không rút cáp mạng, không gọi Internet và không cài service. Client tải policy qua mạng chưa được nối vào tray/Windows Service; hiện tại caller phải gọi hàm đồng bộ khi có transport. Chống chỉnh lùi đồng hồ thuộc TASK-048. Không có bộ thực thi kiểm soát thiết bị trong bản học hiện tại; trạng thái enforcement chỉ mô tả posture, không khóa thiết bị thật.

