# Giao diện Cyber Security Premium — 13/12/2026

## Màn hình và luồng

| Kết quả | Phạm vi |
| --- | --- |
| PASS | Tổng quan phụ huynh dùng lưới Bento, hiển thị kết nối gần nhất, trạng thái dịch vụ do Agent báo, phiên bản chính sách, yêu cầu và số quy tắc ứng dụng. Biểu đồ 7 ngày tổng hợp thời lượng các phiên ứng dụng đã kết thúc và số lần chặn, giới hạn theo gia đình đang đăng nhập. |
| PASS | Trang trẻ có lời chào, minh họa, vòng thời gian, lịch hôm nay và ứng dụng được cho phép theo quy tắc đã lưu. Vòng thời gian dùng hạn mức cơ bản và heartbeat khớp phiên bản chính sách. Trang ghi rõ giờ thưởng được tính riêng. Các yêu cầu thêm thời gian vẫn gửi từ Tray. |
| PASS | Đăng nhập, đăng ký và TOTP dùng cùng màu, kiểu chữ, viền và nút. Đăng nhập giữ luồng TOTP, CSRF, hiện/ẩn mật khẩu, trạng thái chờ và thông báo lỗi. |
| PASS | Hạn mức, lịch tuần, ứng dụng, trang web, cài đặt thiết bị, yêu cầu, nhật ký, báo cáo và cài đặt bảo mật dùng chung shell, card, điều khiển, bảng và biểu đồ. Các bước cài Agent dưới dạng trang hướng dẫn và tải xuống dùng cùng giao diện. |
| PARTIAL | Tray, cửa sổ báo chặn, báo cáo và hộp thoại mã thoát dùng màu Navy/Cyan trong Tkinter. Verifier nguồn và kiểm tra đóng gói đạt. Phần quan sát thủ công trên VM kỳ này bao phủ dashboard phụ huynh demo. |
| NOT TESTED | Trình đọc màn hình thật, điện thoại vật lý, Windows 10, thiết lập DPI Windows thật và cài sạch EXE mới. Đã kiểm cây accessibility của trình duyệt và các kích thước CSS tương đương DPI. |

Giao diện tham chiếu dùng minh họa 3D. Mã nguồn dùng khiên và nhân vật SVG riêng, cùng khung thẻ Navy, điểm nhấn Cyan/Violet và thanh điều hướng thích ứng theo chiều rộng. Chế độ sáng đã lưu tiếp tục hoạt động. Tài khoản trẻ trong portal vẫn dùng phiên xem giới hạn do phụ huynh mở. Các ảnh mẫu có màn hình PIN trẻ, hộp thư nhắn riêng và thành tích. Dự án hiện dùng phiên xem giới hạn và luồng yêu cầu được Agent gửi lên. Trình cài native tiếp tục dùng các câu hỏi PowerShell hiện có.

## Kiểm thử và build

- **PASS Chromium headless** với 20 trang demo × 28 kích thước CSS, gồm sáu độ phân giải yêu cầu qua các mức mô phỏng 100%, 125%, 150%, 175% và 200%, cùng 360px và 390px. Không ghi nhận tràn ngang toàn trang, ảnh lỗi hay ngoại lệ JavaScript. PASS menu, Escape, đổi giao diện, hiện/ẩn mật khẩu, hỗ trợ quên mật khẩu, reduced motion và kiểm tra heading trong cây accessibility. Năm cặp màu thường dùng đo được 6,51:1–14,71:1.
- **PASS trên VM cho dashboard demo.** Quan sát cạnh nhau các phần khiên, trạng thái máy mất liên lạc, thống kê, biểu đồ, duyệt yêu cầu và hồ sơ trẻ trong Edge của `OpenGuardKids-Lab`. Chỉnh tiếp căn hàng nhãn ngày trên biểu đồ và xác nhận bằng Chromium. Bằng chứng lưu dạng văn bản theo AGENTS.md.
- **PASS backend thật với SQLite tạm và dữ liệu tổng hợp.** HTTP loopback qua đăng ký, đăng nhập sai/đúng, CSRF, dashboard, bảy trang chức năng và chuyển/thoát chế độ trẻ. Verifier tổng quan kiểm cửa sổ bảy ngày, cách chia ngày ICT, chặn dữ liệu gia đình khác, heartbeat đúng chính sách và tránh cảnh báo an toàn sai khi Agent báo degraded. Verifier trang trẻ, điều hướng và TOTP cũng đạt.
- **PASS hồi quy sau khi chạy lại** 81 bài đạt, 0 lỗi còn mở, 3 NOT TESTED trong lượt này. Lần chạy sandbox đạt 77 bài, 4 bài vướng TLS loopback hoặc quyền desktop Windows. Các bài câu hỏi cài đặt, watchdog, tổng hợp bảo mật và luồng biểu tượng Tray đều đạt khi chạy lại có cấp quyền. Ba bài chờ môi trường lab là `031_service_store`, `032_http_csrf` và `078_https_link`. Log nằm tại `dist/regression-logs/cyber-ui-regression-final` và `dist/regression-logs/cyber-ui-regression-retries`.
- **PASS build Agent Windows x64** bằng quy trình tạo ZIP, nhúng ZIP vào EXE và smoke test của repository. Các tệp nằm trong `dist/cyber-ui-release`. SHA-256 EXE `10aa03455d42f12c66515d82c883301cd93db35b8dce34b6a5019d5285e1aecb`. Portal được phục vụ trực tiếp từ Jinja/CSS/JS như trước, dùng bản kiểm browser và verifier backend thay cho bước biên dịch frontend.
- **NOT TESTED hiệu năng so với bản trước** trên thiết bị thật. Biểu đồ tổng hợp bằng một truy vấn SQL nhóm, và giao diện mới dùng SVG/CSS sẵn có trên trình duyệt.

## Tệp

- Token, component và asset trong `static/css/{tokens,parent,child}.css`, `static/js/ui.js`, `static/{favicon,security-shield,child-art}.svg`.
- Shell và trang trong `templates/{_parent_base,parent_dashboard_real,parent_login,parent_register,parent_totp,child_friendly_report}.html`. Cập nhật phiên bản cache ở `templates/{child_policy_history,install_download,parent_dashboard,parent_install,quota_settings}.html`.
- Dữ liệu chỉ đọc và demo trong `app/dashboard_demo.py`, `app/services/parent_overview.py`, `app/routes/{parent_policies,parent_usage_reports,child_view}.py`. Native trong `app/tray_agent.py`. Mở rộng `scripts/verify_parent_overview.py` và giả lập vị trí con trỏ trong `scripts/verify_tray_icon_thread.py`.

## Khởi chạy

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.dashboard_demo:app --host 127.0.0.1 --port 18765
```

Mở `http://127.0.0.1:18765/parent-preview`, `/child-report-preview` hoặc `/login-preview` để xem bằng dữ liệu tổng hợp. Để dùng tài khoản và dữ liệu thật, khởi động backend HTTPS theo [README](../README.md) và vào `/auth/login`. Các bài kiểm thử dùng tài khoản tổng hợp trong cơ sở dữ liệu tạm. Việc chạy EXE, ghép thiết bị và nghiệm thu vẫn thực hiện trong môi trường lab theo [hướng dẫn](../docs/trien-khai/INSTALLATION_GUIDE.md).
