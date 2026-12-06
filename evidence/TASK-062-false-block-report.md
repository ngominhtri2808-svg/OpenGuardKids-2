# Biên bản TASK-062 — Báo chặn nhầm

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex (tray/API/portal)
- Người nghiệm thu lab: Chủ dự án
- Trạng thái: Done — chủ dự án xác nhận portal

## Kết quả triển khai

- Tray lab sau khi ghép thiết bị có thể hiển thị nút báo cáo sau khi nhận thông báo website bị chặn.
- API nhận `POST /reports/false-block` chỉ với miền đăng ký chuẩn; không nhận URL đầy đủ hoặc trường mở rộng.
- API xác định child/device từ bearer token và mã hóa miền lưu trữ bằng DataCipher.
- Phụ huynh có trang **Báo chặn nhầm** riêng từng hồ sơ; truy vấn yêu cầu session và xác minh quyền sở hữu child.
- Yêu cầu hiển thị ở trạng thái **Chờ xem lại**. Không tự đổi chính sách hay allow-list.

## Chủ dự án cần xác minh

1. Khởi động lại API để route mới được nạp (và SQLite tạo bảng mới).
2. Trên portal, mở hồ sơ trẻ, bấm **Ghép thiết bị lab**, xác nhận consent, lấy mã dùng một lần.
3. Trong PowerShell thường tại `G:\open`, đặt `$env:OPENGUARD_LAB_AGENT_API_URL = 'http://127.0.0.1:8000'` rồi chạy:

   ```powershell
   \.venv\Scripts\python.exe -m app.tray_agent --report-false-block --demo-blocked-domain
   ```

4. Nhập pairing code ở prompt ẩn. Khi thông báo `blocked-demo.example` hiện, bấm thông báo hoặc biểu tượng khay để mở cửa sổ agent; bấm **Báo chặn nhầm website này**.
5. Xác nhận tray báo gửi thành công. Ở portal, mở **Báo chặn nhầm**, tải lại và xác nhận hiện đúng `blocked-demo.example`, fingerprint/ID thiết bị vừa ghép và trạng thái **Chờ xem lại**.

| Kiểm tra | Kết quả |
| --- | --- |
| Nút gửi xuất hiện sau thông báo chặn | Chủ dự án gửi thành công |
| API nhận và lưu báo cáo | Chủ dự án xác nhận báo cáo xuất hiện trên portal |
| Portal hiện đúng miền cấp hai và thiết bị sau tải lại | PASS — `blocked-demo.example`, Windows, agent `0.1.0-lab`, device `ac07f092-cb80-438d-8f74-b70b819fe8ac` |
| Mã báo cáo và thời điểm portal | `f13ada2c-203c-4350-9f36-f2f16d5759c3`; 18:06:45 ngày 05/12/2026 |
| URL/path/query/subdomain bị loại khỏi dữ liệu báo cáo | Schema chỉ nhận miền cấp hai; giao diện hiển thị đúng miền tối thiểu |

Không dùng miền thật hoặc đổi DNS Windows cho phép thử này. Verifier tự động chưa được chạy; cần ảnh/chụp kết quả portal của chủ dự án trước khi đánh dấu Done.
