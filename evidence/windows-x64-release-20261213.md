# Kết quả xác minh OpenGuard Kids x64

Ngày 13/12/2026. Build và kiểm tra tự động trên host Windows x64. Ca ứng dụng dùng dữ liệu tổng hợp, SQLite tạm và giao tiếp loopback khi cần. Các ca trong Windows 11 VM của bản lab trước nằm ở biên bản riêng.

| Hạng mục | Kết quả |
| --- | --- |
| Build EXE và ZIP x64 | PASS. EXE 35.281.920 byte, ZIP 35.274.346 byte. |
| PE và payload trong EXE | PASS. Kiến trúc AMD64, SHA-256 payload trùng ZIP. |
| Runtime độc lập | PASS. CPython 3.14.10, Tcl 9.0.4, OpenSSL 3.5.9, SQLite 3.50.4. Đã xác minh thư viện Tcl nằm trong runtime giải nén. |
| Hồi quy | 81 PASS, 0 FAIL, 3 NOT RUN. Log tuyệt đối trong workspace tại dist/regression-logs/release-regression-final/results.json và các log theo ca cùng thư mục. |
| Phụ thuộc | PASS pip-audit với 26 gói Python đã ghim, không có mục công bố trong dữ liệu tra cứu. Kiểm lint Python và type check builder đạt. |
| Ký Authenticode | EXE hiện NotSigned. Chưa chạy chế độ ký khi thiếu chứng thư phù hợp. |
| Chuyển vào VM | PASS. OpenGuardKids-Lab, C:\Users\Public\Documents\OpenGuardKids-LabSetup\2d66f189. Thư mục chứa EXE, SHA-256 và hai tệp tin cậy công khai. |
| Cài sạch / ghép / reboot / gỡ x64 | BLOCKED. VM đang dùng bản cũ đã ghép. Có checkpoint Windows 11 sạch cho lượt chạy riêng với Administrator. |
| Windows 10, máy vật lý, backend production, GitHub Actions | NOT RUN. |

Ba verifier NOT RUN gồm TASK-031 Service Store cần service đã cài và policy kỳ vọng, TASK-032 HTTP CSRF cần phiên đăng nhập tương tác, và TASK-078 HTTPS Link cần chạy từ VM. Ca TASK-078 Loopback đã chạy backend HTTPS/WSS và kiểm tra CSRF, ghép đôi và đồng bộ với dữ liệu tổng hợp. Xem [ma trận](../docs/phat-hanh/WINDOWS_TEST_MATRIX.md) và [manifest SHA-256](../dist/release-x64/SHA256SUMS.txt).
