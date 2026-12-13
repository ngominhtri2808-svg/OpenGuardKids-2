# Hạn chế còn mở của bản x64

- **Nghiệm thu.** VM Windows 11 có bản trước đã ghép. Bản mới có đường nâng cấp cho các bản x64 độc lập. Di trú từ runtime cũ cần quy trình riêng hoặc VM sạch. TASK-084 cần người chạy độc lập.
- **Ký số.** EXE unsigned. Chưa có chứng thư production, timestamp hoặc kiểm chứng SmartScreen/Defender với bản x64.
- **DNS và nhiều phiên.** Lọc IPv4 qua proxy. IPv6 và DNS mã hóa do ứng dụng tự thiết lập nằm ngoài phạm vi. Bản x64 chỉ chuyển DNS hệ thống khi trẻ là phiên Windows duy nhất và tray hiện diện. App Controller giới hạn theo phiên console của SID ghép đôi.
- **IPC/service.** LocalSystem vận hành service. IPC hiện dùng HTTP loopback cùng token ACL. Xác thực danh tính service ở tầng Windows và phân tách đặc quyền còn mở.
- **Backend riêng.** Cần cấu hình máy chủ HTTPS, lưu trữ và khóa. Địa chỉ lab và khóa riêng không đi cùng bản x64.
- **Trang tải.** Backend lab hiện phục vụ bộ cài lab cũ ở trang /install. Bản x64 Alpha được bàn giao trực tiếp trong dist/release-x64.
- **Vận hành.** Mất tray dẫn đến dừng theo F5-15. Sau bước dừng có chủ ý, quản trị viên có thể khởi động lại service hoặc Windows. Mất điện trong lúc thay runtime chưa được thử.
