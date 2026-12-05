# TASK-042 — Ngoại lệ an toàn

- Yêu cầu: NT6; căn cứ `Checklist_OpenGuard_Kids.md`, trang 2.
- Trạng thái: Đã triển khai prototype; chờ chủ dự án chạy verifier logic.
- Người quyết định cuối cùng: Chủ dự án.

## Danh sách ngoại lệ

- **Cổng trường học:** policy liệt kê domain chính xác trong `school_portal_domains`. Không hỗ trợ wildcard hoặc subdomain ngoài domain được liệt kê; không tự suy đoán domain của trường.
- **Tổng đài bảo vệ trẻ em:** số `111` được cố định trong registry và không thể tắt bằng policy.
- **Cứu hộ khẩn cấp:** domain và số cụ thể được cấu hình chính xác trong `rescue_service_domains` / `rescue_service_numbers`; không áp dụng wildcard.
- **Cuộc gọi khẩn cấp của hệ điều hành:** luôn được evaluator cho qua độc lập với policy, lock hay trạng thái ngoại tuyến.

Schema `SafetyExceptionPolicy` từ chối trường ngoài hợp đồng, domain sai/không chính xác, wildcard, số cứu hộ sai định dạng, hoặc cấu hình cố gỡ hotline 111. Server từ chối ký policy sai schema; agent cũng xác thực registry sau khi kiểm tra chữ ký. `should_block_access()` đánh giá ngoại lệ trước global lock/danh sách chặn; mục tiêu thường và ngoại lệ chưa đăng ký vẫn chịu quy tắc khóa/chặn.

TASK-041 giữ cấu hình ngoại lệ này trong `effective_policy` sau khi policy hết hạn; quota, lịch và block rules cũ không được đưa theo.

## Giới hạn

Verifier chỉ mô phỏng chính sách lock/block; không gọi số thật, không mở website thật và không có Windows enforcement engine trong bản học. Domain cụ thể của trường và dịch vụ cứu hộ cần được người quản trị cấu hình bằng domain/số chính xác. OS emergency calls được biểu diễn như điều kiện không chặn ở policy evaluator; chưa kiểm thử tích hợp với hệ điều hành.

Sau khi chủ dự án chạy verifier, ghi biên bản tại `evidence/TASK-042-safety-exceptions-verification.md` rồi cập nhật trạng thái.
