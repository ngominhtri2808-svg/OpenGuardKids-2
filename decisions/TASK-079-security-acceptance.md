# Quyết định TASK-079 — Nghiệm thu bảo mật

- Trạng thái: Done — 16/16 verifier PASS ngày 2026-12-06.
- Phạm vi nguồn: T06 — xác thực, session, mã hóa, thu hồi, quyền sở hữu, quyền cục bộ, minh bạch agent và tối thiểu dữ liệu.
- Người quyết định cuối cùng: Chủ dự án.

## Cách nghiệm thu

Chạy `scripts/verify_task079_security_acceptance.py`. Script tuần tự gọi verifier hiện có cho TASK-010–024 (các ca bảo mật liên quan) và TASK-029. Các ca dùng dữ liệu tổng hợp, database tạm và TLS loopback; không gửi request ra Internet, không thao tác Windows Service/ACL và không dùng dữ liệu gia đình thật. Kết quả mã thoát từng verifier được ghi vào `evidence/TASK-079-security-verification.json`; nội dung stdout đầy đủ chỉ in trong terminal.

Lần chạy đầu ngày 2026-12-06 có 15/16 PASS vì verifier TASK-023 chưa tính quyền parent `PAIRING_CODE_CREATE`. Đã cập nhật ma trận kỳ vọng. Lần chạy lại đạt **16/16 PASS, 0 FAIL**; chi tiết từng verifier nằm trong `evidence/TASK-079-security-verification.json`.

TASK-030 được đối chiếu bằng biên bản ACL đã có `evidence/TASK-030-acl-verification.md` ngày 2026-12-03: tài khoản chuẩn đọc được IPC token mà nội dung không bị in, nhưng không ghi được vào kho ProgramData; quản trị viên tạo/xóa được probe. Không chạy lại bước cấp ACL trong nghiệm thu để tránh thay đổi quyền máy.

TASK-073 được đối chiếu bằng `evidence/TASK-073-privacy.md` và `PRIVACY.md`. Phép kiểm tra schema ngày 2026-12-05 chỉ đọc tên bảng/cột, không đọc bản ghi. Không có thay đổi schema/privacy được ghi nhận sau lần kiểm kê.

## Điều kiện Done

- Mọi verifier trong bộ tổng hợp thoát mã 0.
- Bằng chứng ACL và kiểm kê quyền riêng tư có trong hồ sơ TASK-030/TASK-073.
- Không còn lỗi truy cập trái quyền hoặc trường dữ liệu bị cấm; ghi rõ môi trường và giới hạn.

## Kết quả và giới hạn

- Môi trường chạy tổng hợp: Windows 11 build 26300, Python 3.14.10, virtualenv dự án; kết quả tạo lúc 2026-12-06 13:18 Asia/Saigon.
- Tất cả 16 verifier trả mã 0. Dữ liệu giả/database tạm được dùng và tự dọn; TLS test chỉ kết nối loopback.
- Python phát cảnh báo deprecation khi tạo cấu hình TLS 1.1 trong ca kiểm tra từ chối; handshake TLS 1.1 bị từ chối như mong đợi, cảnh báo không làm ca thất bại.
- ACL được kiểm thử thủ công gần nhất ngày 2026-12-03; schema/privacy được kiểm tra ngày 2026-12-05. Kết quả TASK-079 dựa trên các biên bản đó, không phải kiểm tra ACL/schema lại trong lượt 2026-12-06.
- TASK-029 xác nhận logic watchdog/grace và fail-visible ở mức verifier; không xác nhận hành vi SCM tích hợp trên hệ điều hành khác.

Không được coi lỗi khởi chạy Python do quyền tài khoản/đường dẫn là lỗi của verifier. Chạy lại từ PowerShell của tài khoản phát triển `ngomi`, không chạy dưới tài khoản chuẩn `OpenGuardLab` nếu tài khoản đó bị Windows chặn đọc Python cài theo user.
