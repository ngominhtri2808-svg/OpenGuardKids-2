# Rà soát bảo mật bản x64

Dashboard là Jinja2 và JavaScript do FastAPI/Uvicorn phục vụ. Backend lưu SQLite/WAL qua SQLAlchemy, agent có SQLite/WAL riêng trong ProgramData. Windows Service trao đổi với backend qua HTTPS/WSS, tải policy, đẩy heartbeat và hàng đợi sự kiện. Python/Tkinter tray chạy quyền thường. Đường dẫn quản trị chính nằm ở dashboard, service thực thi quota/lịch, luật ứng dụng và proxy DNS. Quy trình build C#/.NET nhúng payload ZIP.

| Thành phần | Kiểm soát trong mã | Điều kiện nghiệm thu |
| --- | --- | --- |
| Phụ huynh và backend | Cookie phiên, CSRF, hạn chế thử đăng nhập, Argon2, TOTP, kiểm ownership và audit | Xác minh trên endpoint production khi có. |
| Thiết bị | Ghép đôi có đồng ý, access/refresh token, thu hồi, DPAPI và ACL, Ed25519, TLS 1.2+ kiểm CA/hostname/pin | Thử luân chuyển chứng thư/khóa và refresh khi hết hạn. Setup mới kiểm TLS trước khi ghép. |
| IPC | HTTP loopback, token ngẫu nhiên ACL theo SID, danh sách lệnh và schema, giới hạn thời gian và kích thước. Tray dùng kết nối trực tiếp và từ chối redirect | Chưa có xác thực danh tính service ở tầng Windows hoặc thực thi named pipe của TASK-005. |
| LocalSystem | Program Files cho binary, ProgramData cho dữ liệu, tray limited. Service cấu hình DNS, đọc phiên Windows và xử lý tiến trình của SID ghép đôi | Chưa có bằng chứng cho tài khoản service hạn quyền hoặc tác vụ đặc quyền được tách. |
| Installer/update | UAC, staging Program Files, runtime tự tìm module nội bộ, cài offline phụ thuộc, có đường rollback runtime | Cần chạy cài sạch, upgrade, rollback, mất điện và Authenticode. Cập nhật qua bộ cài. |
| Quyền riêng tư | Tray minh bạch, xử lý dữ liệu tối thiểu, luồng xóa và thời hạn lưu. Dữ liệu ProgramData giữ lại khi gỡ | Thử nhiều phiên và trình duyệt. [PRIVACY](../../PRIVACY.md) |

Ứng dụng chạy ở user mode, dùng API Windows. Mã không ghi phím, thu thập màn hình, nội dung tin nhắn hoặc URL đầy đủ. Chưa có kiểm thử bảo mật độc lập. SHA-256 dùng đối chiếu tính toàn vẹn qua nguồn tin cậy. Authenticode xác minh nhà phát hành khi có chứng thư phù hợp.

Lint tĩnh kiểm các lỗi Python nghiêm trọng. Kiểm tra phụ thuộc bằng pip-audit ngày 13/12/2026 không tìm thấy mục công bố cho danh sách phiên bản đã ghim. Phạm vi này là các gói Python trong lock, chưa bao phủ toàn bộ thư viện native, Windows và trình duyệt. [Inventory](../../scripts/agent-runtime.lock)
