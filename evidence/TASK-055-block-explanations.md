# Biên bản xác minh TASK-055 — Giải thích mọi lần chặn

- Trạng thái: Chủ dự án xác nhận cả thông báo ứng dụng và website hiện lý do/người đặt luật; TASK-055 Done theo phạm vi minh bạch prototype.
- Người triển khai: Codex; người xác minh: Chủ dự án.
- Phạm vi: thông báo nêu đối tượng, lý do và người đặt luật; domain block không giả làm lỗi mạng.

## Đầu ra

- `app/block_explanations.py`: kiểm tra và định dạng giải thích rõ ràng.
- `app/application_enforcement.py`: lý do và `rule_set_by` đi vào thông báo ứng dụng, kể cả thất bại kết thúc tiến trình.
- `app/dns_filter.py`: callback khi block domain; vẫn trả DNS `REFUSED` và chuyển thông tin qua callback, không giả mạo nội dung website.
- `app/tray_agent.py`: notification Windows cho website; hàng đợi an toàn giữa DNS worker và luồng giao diện; demo riêng cho từng loại.
- `app/safe_search_dns.py`: tùy chọn chạy DNS demo cùng tray notice với một domain `.example` bị chặn.

Chủ dự án đã xác nhận ngày 2026-12-05: notification ứng dụng hiển thị; notification website cũng hiển thị sau truy vấn `blocked-demo.example.`.

## Kiểm tra ứng dụng

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-blocked-app
```

Kết quả thực tế: chủ dự án xác nhận đã thấy notification ứng dụng. Demo không khởi chạy hoặc kết thúc ứng dụng thật.

## Kiểm tra website bằng hostname tổng hợp

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.safe_search_dns --upstream-ip 1.1.1.1 --port 15353 --debug --show-notices --block-domain blocked-demo.example --block-reason "Miền thử nằm trong danh sách chặn." --rule-set-by "Phụ huynh"
```

Proxy chạy loopback cổng 15353, không đổi DNS máy. Chủ dự án xác nhận tray hiện notification website sau truy vấn `blocked-demo.example.`. `nslookup` lại in `No response from server`; không ghi nhận phép kiểm tra `nslookup` là PASS. Proxy đã ghi nhận block và gửi callback thông báo; phản hồi DNS cần tiếp tục điều tra trong TASK-051/054. Hostname `.example` dành cho thử nghiệm, không trỏ tới website thật. Để dừng demo, bấm phải biểu tượng OpenGuard Kids ở khay và chọn **Thoát agent**.

Tiêu chí TASK-055 đạt: cả hai loại thông báo đều giải thích rõ quyết định và người đặt luật thay vì chỉ để người dùng thấy lỗi mạng. Phạm vi tích hợp proxy service LocalSystem ↔ tray qua IPC và detector tiến trình thật vẫn chưa triển khai.
