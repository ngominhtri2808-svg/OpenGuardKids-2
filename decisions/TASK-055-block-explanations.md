# Quyết định TASK-055 — Giải thích mọi lần chặn

- Trạng thái: Done theo phạm vi minh bạch prototype; chủ dự án xác nhận hai loại notification trên Windows ngày 2026-12-05.
- Căn cứ: NT4 / TASK-055; phụ thuộc TASK-050, TASK-051 và TASK-027.
- Nguyên tắc: nêu rõ đối tượng, lý do và người đặt luật; không trình bày DNS `REFUSED` như thể đó là trang giải thích.

## Cách hiển thị

- **Ứng dụng:** `handle_application_decision()` gửi thông báo Windows có tên ứng dụng, lý do và người đặt luật. Nếu không thể kết thúc tiến trình, thông báo nêu rõ ứng dụng có thể vẫn đang chạy và không báo chặn thành công.
- **Website:** DNS proxy chỉ trả `REFUSED` cho hostname bị chặn; callback chuyển lý do, hostname gốc và người đặt luật tới khay hệ thống để hiện thông báo Windows riêng. Không chèn trang giả vào HTTPS hay giả mạo lỗi trình duyệt.
- Người đặt luật là dữ liệu caller truyền vào; demo mặc định dùng nhãn `Phụ huynh` cho rule gia đình.

## Giới hạn

Proxy demo có thể chạy cùng UI trong phiên người dùng tương tác bằng `--show-notices`. Chưa nối DNS proxy chạy ở service `LocalSystem` với tray qua IPC; chưa có detector tiến trình thật để tự phát hiện ứng dụng đang chạy. Hai phần tích hợp đó không được tuyên bố là hoàn thành bởi các thông báo demo.

`nslookup` trong bài thử domain hiện báo `No response from server` dù notification đã hiện. Ghi nhận đây là vấn đề phản hồi DNS của proxy, tiếp tục xử lý trong phần DNS/TASK-051/054; không ảnh hưởng bằng chứng rằng thông báo nêu rõ lý do và người đặt luật.
