# TASK-003 — Quyết định hết hạn chính sách ngoại tuyến

- Ngày quyết định: 02/12/2026
- Người quyết định: Người dùng/chủ dự án.
- Trạng thái: Đã chốt; mô phỏng quyết định đạt. Việc hiện thực và kiểm thử trên agent thuộc TASK-039/TASK-041.
- Căn cứ: Checklist_OpenGuard_Kids.md, P03, trang 4.

## Quyết định

1. Khi mất kết nối, tiếp tục áp dụng chính sách hợp lệ gần nhất đã lưu cục bộ.
2. Thời hạn tối đa là 7 × 24 giờ kể từ lần cuối chính sách được xác minh thành công.
3. Khi kết nối trở lại trước hoặc tại ngưỡng hết hạn, agent xác thực máy chủ/chính sách, tải phiên bản mới nếu có, kiểm tra tính toàn vẹn rồi mới áp dụng. Nếu không có phiên bản mới, tiếp tục chính sách còn hiệu lực.
4. Khi thời gian ngoại tuyến đạt 7 × 24 giờ mà vẫn chưa thể xác minh máy chủ, chuyển fail-open có giới hạn: ngừng khóa cứng do quota/lịch và ngừng cưỡng chế chặn ứng dụng/miền. Hiển thị rõ trạng thái ngoại tuyến; tiếp tục ghi nhận tối thiểu và xếp hàng cục bộ để gửi khi mạng về.
5. Ngoại lệ an toàn đã duyệt luôn được giữ, kể cả khi chính sách hết hạn. Không làm gián đoạn chức năng/cuộc gọi khẩn cấp của hệ điều hành.
6. Không dùng lỗi mạng giả để che việc chính sách hết hạn; UI phải giải thích trạng thái cho trẻ.

## Lý do và đánh đổi

Giữ chính sách cũ trong thời gian ngắn giúp thiết bị tiếp tục hoạt động có quy tắc khi sự cố mạng tạm thời. Mốc 7 ngày tạo giới hạn cho việc dùng một chính sách không thể xác minh. Fail-open sau mốc giảm nguy cơ khóa trẻ vô thời hạn nhưng đồng nghĩa phụ huynh không thể dựa vào việc cưỡng chế quota/lịch/lọc cho tới khi thiết bị xác minh lại chính sách. Trạng thái mất mạng phải được thông báo rõ.

## Mô phỏng quyết định

| Kịch bản | Thời gian/kết nối | Kết quả theo quyết định | Kết quả rà soát |
| --- | --- | --- | --- |
| A | Ngoại tuyến 6 ngày 23 giờ | Dùng chính sách đã lưu; quota/lịch/lọc tiếp tục áp dụng; ngoại lệ an toàn còn hiệu lực | Đạt |
| B | Ngoại tuyến đúng 7 ngày, chưa xác minh được máy chủ | Chuyển fail-open có giới hạn; bỏ khóa/chặn cứng, hiện trạng thái mất mạng; ngoại lệ an toàn vẫn giữ | Đạt |
| C | Ngoại tuyến 8 ngày | Tiếp tục trạng thái fail-open có giới hạn; xếp sự kiện tối thiểu để đồng bộ sau | Đạt |
| D | Có mạng lại sau 2 ngày, chính sách mới xác thực hợp lệ | Cập nhật phiên bản mới và tiếp tục áp dụng ngay sau xác minh | Đạt |
| E | Có mạng lại nhưng chứng chỉ/chữ ký hoặc tính toàn vẹn không hợp lệ | Từ chối chính sách chưa xác minh; không coi dữ liệu không hợp lệ là chính sách mới | Đạt |
| F | Bất kỳ trạng thái nào | Ngoại lệ an toàn và cuộc gọi khẩn cấp hệ điều hành không bị chặn | Đạt |

Đây là mô phỏng bảng quyết định để nghiệm thu lựa chọn sản phẩm. TASK-039/TASK-041 đã hiện thực và xác minh logic cache/ngưỡng bằng thời gian giả lập; chưa kiểm thử mất mạng vật lý, đồng hồ hệ điều hành hoặc thi hành policy trên agent Windows thật. Các phần tích hợp đó tiếp tục ở nghiệm thu hệ thống.

## Ghi chú triển khai

Mốc hết hạn phải dựa trên thời gian đã xác minh và không được kéo dài do đồng hồ hệ thống bị chỉnh lùi; cơ chế cụ thể cần phối hợp TASK-048. Hàng đợi chỉ chứa siêu dữ liệu được cho phép trong F3-01, không chứa nội dung duyệt web hoặc URL đầy đủ. Đồng bộ lại phải chống phát lại/trùng theo TASK-040.
