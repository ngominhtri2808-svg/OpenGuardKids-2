# OpenGuard Kids 0.1.0 x64 Alpha

- Bộ cài EXE và payload ZIP chứa runtime riêng. Máy trẻ cần Windows x64 phù hợp và kết nối tới backend HTTPS khi ghép đôi.
- Tích hợp Windows Service tự khởi động, tray trong phiên thường, Start Menu và tùy chọn Desktop. Có trình gỡ qua danh sách ứng dụng của Settings.
- Setup kiểm chứng chỉ HTTPS, tên máy chủ và SHA-256 của chứng chỉ trước khi ghép. Chọn lọc tự động IPv4 hoặc tắt lọc. Lọc DNS hệ thống trong bản x64 chỉ bật khi trẻ là phiên Windows duy nhất và tray hiện diện.
- Đây là bản Alpha unsigned. Build và smoke test x64 đã đạt. Việc cài sạch, sử dụng và gỡ bộ cài mới trên Windows mục tiêu còn chờ nghiệm thu.

[Hướng dẫn cài và gỡ](../trien-khai/INSTALLATION_GUIDE.md) · [Kết quả kiểm thử](WINDOWS_TEST_MATRIX.md) · [Giới hạn](KNOWN_ISSUES.md)
