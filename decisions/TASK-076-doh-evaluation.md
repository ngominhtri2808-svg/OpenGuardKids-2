# Quyết định TASK-076 — Đánh giá DNS over HTTPS (DoH)

- Trạng thái: Done — chủ dự án chọn phạm vi A ngày 2026-12-06.
- Mức trong checklist nguồn: Đề xuất/phụ lục gợi ý, không phải yêu cầu bắt buộc ngoài nguồn.
- Chủ dự án là người quyết định phạm vi cho dự án cá nhân.

## Bằng chứng hiện có

TASK-074 cung cấp năm nhãn mô phỏng `doh-endpoint-01.example` đến `doh-endpoint-05.example`; chúng không phải hostname nhà cung cấp DoH thật. Trong kết quả TASK-075, cả năm hostname nhận hành động `block`, RCODE DNS `REFUSED`, và không được chuyển tới mock upstream.

Đây chỉ chứng minh luật hostname chặn khi truy vấn đi qua DNS proxy UDP của ứng dụng. Proxy hiện không quan sát nội dung DoH mã hóa trong HTTPS/QUIC, không phát hiện ứng dụng đang dùng DoH và không có firewall/browser enforcement để ngăn kết nối DoH độc lập. Không có endpoint thật hoặc tiêu chí xử lý do giảng viên cung cấp trong workspace.

## Phạm vi đề xuất để chốt

**Khuyến nghị: đánh giá an toàn chỉ bằng fixture tổng hợp và ghi rõ giới hạn.** Dùng lại năm `.example` cùng kết quả TASK-075; không gửi HTTPS/QUIC ra ngoài, không dùng endpoint nhà cung cấp, không đổi DNS Windows, firewall hoặc cài đặt trình duyệt. Kết luận sẽ là “hostname mô phỏng bị chặn qua DNS proxy; hành vi DoH thật chưa được kiểm thử”.

Nếu cần kiểm tra endpoint thật hoặc hành vi client, chủ dự án cần cung cấp năm hostname cụ thể từ phụ lục và tiêu chí được giảng viên/nhóm chấp thuận trước khi xây bài lab riêng. Không tự suy ra endpoint thật từ năm placeholder.

## Quyết định của chủ dự án

- Đã chọn A: chỉ nghiệm thu fixture tổng hợp; ghi rõ DoH thật chưa được thử.
- Endpoint thật và tiêu chí của giảng viên/nhóm không được tự suy ra và nằm ngoài phạm vi TASK-076 đã duyệt.

Không thay đổi cấu hình runtime. Chủ dự án chấp thuận phạm vi này ngày 2026-12-06 trong hội thoại.
