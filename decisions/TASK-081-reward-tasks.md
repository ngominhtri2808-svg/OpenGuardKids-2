# Quyết định TASK-081 — Nhiệm vụ và thưởng giờ

- Trạng thái: Done — nghiệm thu trên VM Windows 11 ngày 11/12/2026, chủ dự án xác nhận. Xem `evidence/TASK-081-reward-tasks.md`.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-08; phụ thuộc TASK-063 và TASK-043.
- Người quyết định cuối: Chủ dự án.

## Quy tắc triển khai

- Phụ huynh tạo nhiệm vụ cho một hồ sơ trẻ, nhập tiêu đề 1–120 ký tự và thưởng 1–120 phút. Tiêu đề được mã hóa trong SQLite server; không thu thập ảnh, bài làm hoặc nội dung phím gõ.
- Thiết bị đã ghép đôi báo hoàn thành nhiệm vụ của chính trẻ đó. Trạng thái đi từ `assigned` sang `submitted`. Việc báo hoàn thành chưa cộng giờ.
- Chỉ phụ huynh sở hữu hồ sơ mới duyệt hoặc từ chối. Quyết định chỉ có thể ghi khi nhiệm vụ `submitted`; một nhiệm vụ được duyệt tối đa một lần. Gửi lại cùng quyết định trả trạng thái cũ, đổi quyết định bị từ chối.
- Agent lab đọc nhiệm vụ đã duyệt bằng bearer token và ghi grant theo `task_id` vào SQLite local. Grant của một nhiệm vụ chỉ áp dụng một lần, vào ngày local khi agent nhận; retry không cộng thêm. Giới hạn quota tổng tăng đúng số giây được thưởng. Không thưởng cho nhiệm vụ bị từ chối.
- Thưởng là logic/bộ đếm lab, chưa nối bộ đo thời gian thực hoặc khóa Windows. Trang phụ huynh hiển thị nhiệm vụ và quyết định; báo hoàn thành qua `app.policy_lab_agent --submit-task TASK_ID`.
- Grant local xóa khi nhận ticket xóa child; các grant quá 90 ngày được dọn. Nhiệm vụ đã quyết định trên server dọn sau 90 ngày; nhiệm vụ đang giao/chờ duyệt giữ đến khi giải quyết hoặc xóa hồ sơ.

## Nghiệm thu còn lại

Chạy luồng qua browser và agent lab trên tài khoản/thiết bị thử: phụ huynh giao, agent báo hoàn thành, phụ huynh duyệt, agent báo áp dụng một lần, quota tăng đúng số phút qua reopen. Cần kiểm chứng thiết bị khác và quyết định từ chối. Không dùng hồ sơ trẻ thật để thử.
