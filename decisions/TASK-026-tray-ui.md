# TASK-026 — Giao diện khay

- Ngày cập nhật: 03/12/2026
- Trạng thái: Done; giao diện và toàn bộ thao tác khay đã xác minh dưới MTRIS\OpenGuardLab, tài khoản không thuộc Administrators.
- Căn cứ: Checklist_OpenGuard_Kids.md, A06, trang 3–4.

## Thiết kế

- TASK-026 chạy độc lập trước TASK-027/030/031: nếu chưa có IPC token hoặc service chưa phản hồi, UI vẫn hiện timer demo cục bộ 3.600 giây. Khi service được cấu hình và trả policy, UI dùng thời gian còn lại từ status channel localhost.
- Timer chỉ là minh họa, không đo hoạt động máy và không áp hạn chế.
- `app/tray_agent.py` chạy trong phiên người dùng, tạo biểu tượng notification area bằng pywin32 và cửa sổ trạng thái bằng Tkinter.
- UI gọi status channel localhost để hiển thị thời gian còn lại. Kho trống khởi tạo 3.600 giây demo; con số giảm từ lúc policy local được ghi, không đo hoạt động máy và không áp hạn chế.
- Đóng cửa sổ chỉ thu nhỏ vào khay; menu có lựa chọn mở lại hoặc thoát agent.
- UI chạy bằng tài khoản chuẩn, không cần quyền quản trị; token IPC chỉ được đọc.

## Kết quả xác minh

Ngày 2026-12-03, chủ dự án chạy lại tray dưới `MTRIS\OpenGuardLab`, tài khoản không thuộc Administrators, và xác nhận cửa sổ/timer hiện; đóng cửa sổ giữ icon; mở lại từ menu; chọn Thoát xóa icon và kết thúc tiến trình. Biên bản: `evidence/TASK-026-tray-ui-verification.md`. TASK-026 Done.
