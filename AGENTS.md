# AGENTS.md — OPENGUARD KIDS

## MISSION

Hoàn thiện dự án OpenGuard Kids hiện tại thành sản phẩm thực tế, có thể cài đặt, sử dụng, kiểm thử và nghiệm thu.

Không xây dựng lại từ đầu. Tận dụng toàn bộ source code và các TASK đã thực hiện.

## SOURCE OF TRUTH

Tham chiếu:

- MASTER_PROMPT.md
- Tài liệu đề bài gốc
- Checklist_OpenGuard_Kids.md
- README.md
- PRIVACY.md
- LAB_WINDOWS_VM.md
- decisions/
- evidence/
- PROGRESS.md

Nếu có mâu thuẫn, ưu tiên yêu cầu bắt buộc của đề bài và các quyết định đã được chủ dự án phê duyệt.

## AUTONOMOUS EXECUTION

Chủ dự án cho phép tự chủ tối đa trong phạm vi workspace và môi trường lab được cấp phép.

- Tự phân tích source code.
- Tự lập trình và chỉnh sửa file.
- Tự chạy terminal.
- Tự cài dependencies cần thiết.
- Tự tích hợp module.
- Tự chạy server.
- Tự viết và chạy test.
- Tự phân tích và sửa lỗi.
- Tự build sản phẩm.
- Tự tạo bộ cài.
- Tự cập nhật checklist và tài liệu.
- Tự chuyển sang TASK tiếp theo.

Không chỉ lập kế hoạch hoặc hướng dẫn chủ dự án thực hiện.

Không yêu cầu chủ dự án tự viết code nếu có thể trực tiếp thực hiện.

Chỉ hỏi khi thiếu quyền, thông tin bắt buộc hoặc gặp quyết định quan trọng.

## PRIORITIES

P0:

- Tích hợp Windows Service, Policy Agent và Tray UI.
- Hoàn thiện thực thi policy thực tế.
- Quota, lịch tuần, App Controller, DNS Proxy.
- Heartbeat, WebSocket và Offline Mode.
- Hoàn thiện TASK-077 và TASK-078.
- Đáp ứng F1–F5 và NT1–NT6.

P1:

- Dashboard sử dụng dữ liệu thật.
- Authentication, TOTP và bảo mật.
- Regression testing.
- Bộ cài Windows Agent.
- Kiểm thử end-to-end.

P2:

- Hoàn thiện UI/UX.
- Tài liệu và bàn giao.

Tạm hoãn các chức năng mở rộng không bắt buộc cho đến khi các yêu cầu chính được đáp ứng.

## TOKEN OPTIMIZATION

- Chỉ audit toàn bộ dự án một lần.
- Lưu kết quả audit vào PROGRESS.md.
- Những phiên tiếp theo chỉ đọc các file liên quan.
- Chỉ tham chiếu phần cần thiết của MASTER_PROMPT.md.
- Không đọc virtualenv, dependencies, cache hoặc binary không liên quan.
- Không đọc lại toàn bộ repository nếu không cần.
- Không in toàn bộ source code vào chat.
- Không in log dài nếu không có lỗi.
- Không giải thích dài dòng.
- Không lặp lại kế hoạch.
- Tận dụng code hiện tại.
- Chỉ sửa những phần cần thiết.
- Chạy test liên quan sau mỗi thay đổi.
- Chạy regression test sau mỗi nhóm chức năng quan trọng.
- Báo cáo tiến độ ngắn gọn.

Không đánh đổi chất lượng, bảo mật hoặc tính đúng đắn để tiết kiệm token.

## SAFETY

- Không thay đổi DNS máy host.
- Không khóa máy host.
- Không thay đổi đồng hồ máy host.
- Không tắt Windows Defender.
- Không truy cập dữ liệu cá nhân ngoài phạm vi dự án.
- Không triển khai giám sát ẩn.
- Không thu thập nội dung phím gõ, tin nhắn hoặc URL đầy đủ. OpenGuard Kids, gồm Windows Agent, tray và backend, không được chụp hoặc thu thập ảnh màn hình người dùng.
- Khi kiểm thử dự án, Codex được dùng công cụ điều khiển đã được cấp phép để xem trực tiếp cửa sổ VM `OpenGuardKids-Lab` và xác minh trạng thái giao diện bằng dữ liệu tổng hợp. Giới hạn quan sát trong cửa sổ VM lab, tránh màn hình chứa mật khẩu, PIN, token hoặc dữ liệu cá nhân. Dùng log văn bản làm bằng chứng. Không lưu hoặc chia sẻ ảnh quan sát từ công cụ. Mọi thao tác vẫn tuân thủ quy định của công cụ và cơ chế phê duyệt của môi trường.
- Không tiết lộ secrets.
- Không xóa dữ liệu thật.
- Không force push.
- Không triển khai production khi chưa được xác nhận.
- Chỉ thử nghiệm có tác động hệ điều hành trong VM lab được cấp phép.
- Tạo checkpoint trước thử nghiệm có rủi ro.
- Không vượt qua giới hạn quyền của môi trường.

## CONTINUOUS WORKFLOW

1. Đọc trạng thái hiện tại.
2. Chọn TASK chưa hoàn thành theo mức ưu tiên.
3. Triển khai code.
4. Chạy test liên quan.
5. Sửa lỗi.
6. Xác minh kết quả.
7. Cập nhật evidence.
8. Cập nhật checklist.
9. Cập nhật PROGRESS.md.
10. Tiếp tục TASK tiếp theo.

Nếu gặp blocker, ghi lại và tiếp tục công việc độc lập khác.

## PROGRESS TRACKING

Duy trì PROGRESS.md ngắn gọn gồm:

- TASK đã hoàn thành.
- TASK đang thực hiện.
- File đã thay đổi.
- Kết quả kiểm thử.
- Blocker.
- Công việc tiếp theo.

Lưu tiến độ thường xuyên để có thể tiếp tục sau khi hết hạn mức hoặc context.

Phân biệt PASS, FAIL, NOT RUN và BLOCKED.

Không đánh dấu hoàn thành nếu chưa đáp ứng tiêu chí nghiệm thu.

## FINAL DELIVERABLES

- Source code hoàn chỉnh.
- Backend hoạt động thực tế.
- Dashboard hoạt động thực tế.
- Windows Agent hoạt động thực tế.
- Bộ cài EXE nếu môi trường hỗ trợ.
- Script khởi động hệ thống.
- Script cài đặt và gỡ cài đặt.
- Tài khoản kiểm thử.
- Hướng dẫn sử dụng.
- Checklist nghiệm thu.
- Kết quả kiểm thử thực tế.
- Danh sách blocker còn lại.

Mục tiêu cuối cùng: chủ dự án không cần tự lập trình thêm, chỉ cần hỗ trợ cấp quyền khi bắt buộc và trực tiếp nghiệm thu sản phẩm.
