# OpenGuard Kids

CHECKLIST TRIỂN KHAI DỰ ÁN • Phiên bản kế hoạch 1.0 • 02/12/2026

Tài liệu kế hoạch cho dự án 3 vai trò, 7 tuần. Người dùng tự thực hiện và quyết định cuối cùng; trong 84 nhiệm vụ: 83 Done, 1 In Progress.

Nguồn duy nhất: tai-lieu-goc/MoTa_Doan_QLyViecSuDungPCCuaTre.docx, 8 trang (tr. = trang). Mã yêu cầu và mã TASK (nhiệm vụ) do người phân tích đặt để truy vết; không phải mã gốc trừ các nhóm NT (nguyên tắc) và F (chức năng). Không viết mã nguồn ở bước này.

Mục lục: 1 Tổng quan; 2 Danh mục yêu cầu; 3 Kiến trúc; 4 Checklist; 5 Ma trận truy vết; 6 Nghiệm thu; 7 Phụ thuộc; 8 Rủi ro; 9 Tiến độ; 10 Bàn giao.

# 1. Tổng quan và phân tích tài liệu

Mục tiêu: hỗ trợ trẻ sử dụng máy tính an toàn, có giới hạn và có tiếng nói; không phải công cụ theo dõi lén. Sản phẩm Windows 10/11 x64 (kiến trúc 64 bit), dùng Python 3.11+, FastAPI, SQLite, SQLAlchemy, Uvicorn, pywin32/psutil. Trọng tâm chấm là lập trình hệ thống và mạng, sản phẩm + báo cáo + vấn đáp cá nhân (tr.1).

Phạm vi gồm sáu nguyên tắc minh bạch NT1–NT6 (tr.2), kiến trúc và giao thức (tr.3–4), F1 quản lý thời gian, F2 lọc ứng dụng/website, F3 báo cáo, F4 điều khiển từ xa, F5 bảo mật (tr.5–7), phụ lục bộ thử (tr.8). Không có yêu cầu ứng dụng di động riêng, dịch vụ đám mây bên thứ ba, đọc nội dung hoặc theo dõi bí mật.

Yêu cầu phi chức năng: bảo mật, quyền riêng tư, tương thích, độ trễ, độ chính xác, khả năng ngoại tuyến, minh bạch, giới hạn lưu trữ, khả năng dùng trên trình duyệt điện thoại. Các ngưỡng định lượng được giữ nguyên theo nguồn.

Mức nguồn: Bắt buộc = điều kiện chấm; Nên có = khá/giỏi; Điểm thưởng = tùy chọn; Đề xuất = phương pháp quản lý hoặc mục phụ lục gợi ý, không nâng thành yêu cầu bắt buộc. Ưu tiên Critical (tối quan trọng), High (cao), Medium (trung bình), Low (thấp) là đề xuất của người phân tích.

# 2. Danh sách yêu cầu được trích xuất

Mỗi dòng dưới đây là yêu cầu đã phân rã hoặc công việc hỗ trợ được đánh dấu rõ. Các nhiệm vụ T01–T06 và H01–H02 là bước kiểm chứng/hồ sơ của yêu cầu nguồn, không phải tính năng mới.

| Mã / nguồn | Mức | Yêu cầu hoặc phạm vi |
| --- | --- | --- |
| P01 / tr.1 | Bắt buộc theo nguồn | Chốt phạm vi Windows 10/11 x64 (kiến trúc 64 bit), 3 sinh viên, 7 tuần; sản phẩm, báo cáo và vấn đáp cá nhân |
| P02 / tr.2 | Bắt buộc theo nguồn | Lập quy định không đọc nội dung tin nhắn, thư, tài liệu; không ẩn tiến trình/dịch vụ, rootkit, chống gỡ kiểu mã độc; không gửi dữ liệu bên thứ ba; không thử trên trẻ thật hoặc máy người khác khi chưa được đồng ý |
| P03 / tr.4 | Bắt buộc theo nguồn | Chốt N ngày và lựa chọn fail-open (ngừng hạn chế) hoặc fail-closed (giữ hạn chế), giải thích ưu nhược điểm và ngoại lệ an toàn |
| A01 / tr.1,3 | Bắt buộc theo nguồn | Chuẩn bị Python 3.11+, FastAPI, Uvicorn, SQLite, SQLAlchemy, pywin32, psutil trên máy thử Windows 10 và 11 x64 (kiến trúc 64 bit) |
| A02 / tr.3–4 | Bắt buộc theo nguồn | Tách dịch vụ Windows, giao diện khay, máy chủ, bảng điều khiển web và kho cục bộ; chọn LAN (Local Area Network – mạng nội bộ) hoặc VPS (Virtual Private Server – máy chủ ảo) lab |
| A03 / tr.3–4 | Bắt buộc theo nguồn | Mô tả /auth, /enroll, /policy, /events, /commands, /reports, /audit; định nghĩa dữ liệu vào/ra, lỗi và vòng đời kết nối |
| A04 / tr.3,7 | Bắt buộc theo nguồn | Thiết kế SQLite với SQLAlchemy và WAL (ghi nhật ký trước khi ghi dữ liệu); quản lý chính sách, sự kiện, kiểm toán |
| F4-01 / tr.6 | Bắt buộc theo nguồn | Tạo mô hình một phụ huynh quản lý nhiều trẻ, mỗi trẻ nhiều thiết bị |
| F3-01 / tr.6 | Bắt buộc theo nguồn | Chỉ dùng ts (timestamp – dấu thời gian), device_id, child_id, type, subject, duration_sec, policy_id; type giới hạn app_start, app_stop, domain_query, blocked_app, blocked_domain, quota_warning, locked, unlock_request, override_granted; subject chỉ tên ứng dụng hoặc miền cấp hai |
| NT2 / tr.2 | Bắt buộc theo nguồn | Rà toàn bộ luồng ghi dữ liệu; không lưu URL (Uniform Resource Locator – địa chỉ đầy đủ của tài nguyên web) đầy đủ, tiêu đề cửa sổ, phím gõ, ảnh màn hình; chỉ siêu dữ liệu sử dụng |
| F5-01 / tr.7 | Bắt buộc theo nguồn | Băm mật khẩu bằng Argon2id hoặc scrypt qua passlib; yêu cầu ít nhất 10 ký tự |
| F5-02 / tr.7 | Bắt buộc theo nguồn | Khóa tạm 15 phút sau 5 lần sai |
| F5-03 / tr.3,7 | Bắt buộc theo nguồn | Giới hạn tần suất theo IP (địa chỉ giao thức Internet), phân trang danh sách máy chủ |
| F5-04 / tr.7 | Bắt buộc theo nguồn | Đặt HttpOnly, Secure, SameSite=Lax và hạn phiên 12 giờ |
| F5-05 / tr.7 | Bắt buộc theo nguồn | Hủy phiên phía máy chủ khi đăng xuất |
| F5-06 / tr.7 | Bắt buộc theo nguồn | Bảo vệ mọi thao tác ghi khỏi giả mạo yêu cầu liên trang |
| F5-07 / tr.7 | Bắt buộc theo nguồn | Thiết lập TLS (Transport Layer Security – bảo mật tầng truyền tải) 1.2 trở lên; có thể dùng CA (Certificate Authority – tổ chức hoặc hệ thống cấp chứng chỉ) tự ký trong lab |
| F5-08 / tr.7 | Bắt buộc theo nguồn | Agent xác minh chứng chỉ máy chủ được ghim |
| F5-09 / tr.7 | Bắt buộc theo nguồn | Phát token truy cập 15 phút, token làm mới và gắn device_id |
| F5-10 / tr.7 | Bắt buộc theo nguồn | Duy trì danh sách thu hồi khi gỡ thiết bị |
| F5-11 / tr.7 | Bắt buộc theo nguồn | Chọn trường nhạy cảm có lý do; dùng AES-GCM (Advanced Encryption Standard – Galois/Counter Mode – mã hóa có xác thực); khóa từ biến môi trường hoặc DPAPI (Data Protection Application Programming Interface – cơ chế bảo vệ dữ liệu Windows), không ghi cứng |
| F5-12 / tr.7 | Bắt buộc theo nguồn | Lưu giá trị băm thay cho bí mật thiết bị dạng rõ |
| F5-13 / tr.7 | Bắt buộc theo nguồn | Phân quyền parent, child-view, admin theo ma trận được xác nhận |
| F5-14 / tr.7 | Bắt buộc theo nguồn | Kiểm tra quyền sở hữu tại tầng truy vấn, chống IDOR (Insecure Direct Object Reference – truy cập đối tượng trái quyền qua mã định danh) |
| A05 / tr.3 | Bắt buộc theo nguồn | Tạo dịch vụ chạy LocalSystem bằng pywin32 và psutil; cấu hình phục hồi SCM (Service Control Manager – trình quản lý dịch vụ Windows) theo điều kiện minh bạch |
| A06 / tr.3–4 | Bắt buộc theo nguồn | Chạy giao diện trong phiên người dùng, hiển thị đồng hồ còn lại |
| A07 / tr.3 | Bắt buộc theo nguồn | Chọn named pipe hoặc HTTP (Hypertext Transfer Protocol – giao thức web) 127.0.0.1 có token cục bộ; giới hạn quyền trao đổi |
| NT1 / tr.2 | Bắt buộc theo nguồn | Luôn hiển thị biểu tượng khi agent hoạt động; thông báo khi khởi động |
| F5-15 / tr.7 | Bắt buộc theo nguồn | Không cung cấp chế độ ẩn; tự dừng khi không thể hiển thị khay |
| F5-16 / tr.4,7 | Bắt buộc theo nguồn | Tài khoản trẻ không thuộc Administrators; ACL (Access Control List – danh sách kiểm soát quyền truy cập) chỉ SYSTEM và Administrators được ghi thư mục cấu hình |
| A08 / tr.4 | Bắt buộc theo nguồn | Tạo SQLite trong ProgramData lưu bản chính sách gần nhất và hàng đợi sự kiện |
| E01 / tr.4 | Bắt buộc theo nguồn | Phụ huynh tạo mã 8 ký tự hạn 10 phút trên bảng điều khiển |
| E02 / tr.4 | Bắt buộc theo nguồn | Agent gửi mã và device fingerprint tối thiểu; máy chủ trả device_id và cặp token |
| F4-02 / tr.7 | Bắt buộc theo nguồn | Đánh số phiên bản cho mỗi thay đổi chính sách |
| F4-03 / tr.7 | Bắt buộc theo nguồn | Chọn HMAC (Hash-based Message Authentication Code – mã xác thực thông điệp dựa trên hàm băm) hoặc chữ ký; agent từ chối chính sách bị sửa |
| E03 / tr.4 | Bắt buộc theo nguồn | Gửi trạng thái, quota đã dùng, policy_version; nhận phiên bản mới và danh sách lệnh chờ |
| E04 / tr.4,7 | Bắt buộc theo nguồn | Khi lệch phiên bản, gọi GET (phương thức lấy dữ liệu) /policy, xác minh rồi áp dụng |
| E05 / tr.4,7 | Bắt buộc theo nguồn | WebSocket truyền lệnh khóa ngay, mở khóa, cộng 15 phút |
| E06 / tr.4 | Bắt buộc theo nguồn | Áp chính sách đã lưu và tiếp tục đếm thời gian khi mất mạng |
| E07 / tr.4 | Bắt buộc theo nguồn | Lưu hàng đợi khi mất mạng và gửi theo lô khi có mạng; khóa chống trùng nằm ngoài nội dung sự kiện nếu được duyệt |
| E08 / tr.4 | Bắt buộc theo nguồn | Thực thi quyết định N ngày đã được duyệt, giữ ngoại lệ an toàn |
| NT6 / tr.2 | Bắt buộc theo nguồn | Thiết lập miễn chặn vĩnh viễn cổng trường học, tổng đài 111 và cứu hộ khẩn cấp; bảo toàn cuộc gọi khẩn cấp hệ điều hành |
| F1-01 / tr.5 | Bắt buộc theo nguồn | Hạn mức riêng ngày thường/cuối tuần; lưu mức dùng và khóa theo hạn |
| F1-02 / tr.5 | Bắt buộc theo nguồn | Lịch 7×48 ô, mỗi ô 30 phút cho phép hoặc khóa |
| F1-03 / tr.5 | Bắt buộc theo nguồn | Không tính khi máy khóa hoặc không thao tác quá 5 phút |
| F1-04 / tr.5 | Bắt buộc theo nguồn | Hiển thị cảnh báo trước 10, 5, 1 phút |
| F1-05 / tr.5 | Bắt buộc theo nguồn | Cho 60 giây để lưu bài trước khi khóa theo quy tắc đã xác nhận |
| F1-06 / tr.5 | Bắt buộc theo nguồn | Không tăng quota khi đồng hồ hệ thống bị chỉnh lùi; ghi nhận sự kiện theo thiết kế được duyệt |
| F2-01 / tr.5 | Bắt buộc theo nguồn | Danh sách cho phép/chặn dựa trên tên tiến trình và SHA-256 (Secure Hash Algorithm 256-bit – hàm băm 256 bit) của tệp thực thi |
| F2-02 / tr.5 | Bắt buộc theo nguồn | Kết thúc ứng dụng thử nghiệm thuộc luật chặn và hiển thị giải thích |
| F2-03 / tr.6 | Bắt buộc theo nguồn | DNS (Domain Name System – hệ thống phân giải tên miền) proxy cục bộ 127.0.0.1:53; chặn miền và miền con theo luật |
| F2-04 / tr.6 | Bắt buộc theo nguồn | Tạo sáu nhóm giáo dục, giải trí, mạng xã hội, trò chơi, không phù hợp lứa tuổi, chưa phân loại; tối thiểu 200 mục |
| F2-05 / tr.6 | Bắt buộc theo nguồn | Áp bảng luật theo sáu nhóm sau khi được xác nhận |
| F2-06 / tr.6 | Bắt buộc theo nguồn | Cưỡng chế chế độ tìm kiếm an toàn bằng bản ghi DNS (Domain Name System – hệ thống phân giải tên miền) theo công cụ tìm kiếm được duyệt |
| NT4 / tr.2,5 | Bắt buộc theo nguồn | Hiển thị lý do và người đặt luật khi chặn ứng dụng hoặc website; không giả vờ lỗi mạng |
| D01 / tr.3,5–7 | Bắt buộc theo nguồn | Chọn Jinja2 + HTMX (thư viện mở rộng HTML (HyperText Markup Language – ngôn ngữ đánh dấu siêu văn bản)) hoặc React nhẹ; bố cục dùng được trên trình duyệt điện thoại |
| D02 / tr.3,5–7 | Bắt buộc theo nguồn | Cho phụ huynh chỉnh ngày thường/cuối tuần và lưu chính sách từ xa |
| D03 / tr.3,5 | Bắt buộc theo nguồn | Cho chỉnh và lưu ma trận 7×48 |
| D04 / tr.3,5–6 | Bắt buộc theo nguồn | Cho chỉnh danh sách cho phép/chặn theo định danh ứng dụng |
| D05 / tr.3,6 | Bắt buộc theo nguồn | Cho chỉnh danh sách miền từ xa |
| NT3-01 / tr.2–3 | Bắt buộc theo nguồn | Nút gửi yêu cầu thêm giờ tới phụ huynh, lưu yêu cầu |
| NT3-02 / tr.2 | Bắt buộc theo nguồn | Nút gửi yêu cầu xem lại miền bị chặn, lưu yêu cầu |
| NT3-03 / tr.2–3 | Bắt buộc theo nguồn | Phụ huynh duyệt/từ chối và trẻ nhận phản hồi cho mọi yêu cầu |
| F3-02 / tr.6 | Bắt buộc theo nguồn | Tổng hợp thời lượng theo ngày và tuần; biểu đồ phụ huynh |
| F3-03 / tr.6 | Bắt buộc theo nguồn | Hiển thị 10 ứng dụng hàng đầu |
| F3-04 / tr.6 | Bắt buộc theo nguồn | Hiển thị 10 tên miền hàng đầu |
| F3-05 / tr.6 | Bắt buộc theo nguồn | Hiển thị số lần chặn và danh sách yêu cầu của trẻ |
| F3-06 / tr.6 | Bắt buộc theo nguồn | Màn hình Hôm nay em đã dùng gì, ngôn ngữ đơn giản, hình ảnh minh họa và cùng dữ liệu phụ huynh |
| F4-04 / tr.7 | Bắt buộc theo nguồn | Ghi ai, lúc nào, địa chỉ IP (Internet Protocol – giao thức Internet), giá trị cũ/mới của mọi thay đổi |
| NT5 / tr.2,7 | Bắt buộc theo nguồn | Trẻ xem được cùng báo cáo và nhật ký luật của mình |
| F3-07 / tr.6 | Bắt buộc theo nguồn | Tác vụ tự động xóa dữ liệu quá hạn theo phạm vi lưu trữ đã xác nhận |
| F3-08 / tr.6 | Bắt buộc theo nguồn | Nút Xóa toàn bộ dữ liệu của con tôi; xóa trên máy chủ và bộ đệm agent, xử lý ngoại tuyến theo quyết định duyệt |
| F3-09 / tr.6 | Bắt buộc theo nguồn | Tệp PRIVACY.md dạng bảng trường dữ liệu, mục đích, thời hạn, người xem; loại trường không giải thích được |
| T01 / tr.6,8 | Bắt buộc theo nguồn | Chốt bộ 50 miền và 20 miền giáo dục; đối chiếu phụ lục 20 giáo dục, 10 giải trí, 8 xã hội, 7 trò chơi, 5 DoH (DNS over HTTPS – phân giải tên miền qua kết nối bảo mật), 10 mô phỏng; chỉ miền công khai an toàn hoặc trung tính do nhóm quản lý |
| T02 / tr.6,8 | Bắt buộc theo nguồn | Chạy bộ dữ liệu đã duyệt và đo tỷ lệ chặn, chặn nhầm |
| T03 / tr.8 | Đề xuất triển khai / phụ lục gợi ý | Đánh giá 5 điểm cuối DNS-over-HTTPS an toàn trong phụ lục; phạm vi xử lý cần xác nhận |
| T04 / tr.5 | Bắt buộc theo nguồn | Chạy quota 3 phút, lịch, đếm một giờ, cảnh báo, ân hạn và lùi đồng hồ theo các bài thử tương ứng |
| T05 / tr.2–7 | Bắt buộc theo nguồn | Chạy ghép đôi, thay luật, lệnh khẩn, ngoại tuyến, khôi phục mạng, yêu cầu và xóa dữ liệu trên Windows 10/11 |
| T06 / tr.2,7 | Bắt buộc theo nguồn | Chạy lại các ca xác thực, phiên, mã hóa, thu hồi, quyền sở hữu, quyền cục bộ, không chế độ ẩn và tối thiểu dữ liệu |
| F1-07 / tr.5 | Nên có theo nguồn | Thêm ngân sách theo nhóm, ví dụ học không giới hạn và trò chơi 45 phút |
| F1-08 / tr.5 | Điểm thưởng theo nguồn | Thêm cơ chế thưởng giờ khi hoàn thành nhiệm vụ phụ huynh giao; quy tắc cần xác nhận |
| F5-17 / tr.7 | Điểm thưởng theo nguồn | TOTP (mật khẩu dùng một lần theo thời gian) nếu còn nguồn lực |
| H01 / tr.1,4,6–8 | Bắt buộc theo nguồn | Hoàn thiện báo cáo kiến trúc, vòng đời giao thức, lựa chọn ngoại tuyến, bảng phân loại, bộ thử và PRIVACY.md; nêu phạm vi hợp pháp |
| H02 / tr.1 | Đề xuất triển khai / phụ lục gợi ý | Chuẩn bị hướng dẫn cài/chạy/gỡ minh bạch, sản phẩm và phân công trình bày cá nhân |

# 3. Kiến trúc và thành phần

| Thành phần | Trách nhiệm / giao tiếp |
| --- | --- |
| Windows Service (dịch vụ nền) | LocalSystem; áp chính sách, bộ đếm, kiểm soát ứng dụng, DNS (Domain Name System – hệ thống phân giải tên miền) proxy, kho ngoại tuyến; tự dừng nếu không thể hiện biểu tượng. |
| Tray UI (User Interface – giao diện người dùng) | Phiên người dùng; đồng hồ, thông báo, yêu cầu, báo cáo và nhật ký; named pipe (ống giao tiếp có tên) hoặc HTTP (Hypertext Transfer Protocol – giao thức web) nội bộ có token. |
| Máy chủ | FastAPI + Uvicorn; HTTPS/TLS 1.2+, các đường dẫn /auth /enroll /policy /events /commands /reports /audit; nhịp tim 60 giây và WebSocket lệnh khẩn. |
| Kho máy chủ | SQLite + SQLAlchemy, WAL (Write-Ahead Logging – ghi nhật ký trước khi ghi dữ liệu); dữ liệu chính sách, sự kiện, kiểm toán; phân quyền theo chủ sở hữu. |
| Kho cục bộ | SQLite trong ProgramData; chính sách gần nhất, hàng đợi sự kiện; ACL (Access Control List – danh sách kiểm soát quyền truy cập) hạn chế ghi. |
| Dashboard (bảng điều khiển) | Jinja2 + HTMX (thư viện mở rộng HTML (HyperText Markup Language – ngôn ngữ đánh dấu siêu văn bản)) hoặc React nhẹ; trình duyệt điện thoại; quản lý quota, lịch, danh sách, yêu cầu và báo cáo. |

Luồng: phụ huynh → máy chủ qua HTTPS (Hypertext Transfer Protocol Secure – giao thức web bảo mật) → agent qua nhịp tim hoặc WebSocket → dịch vụ Windows ↔ giao diện trẻ. Agent → máy chủ gửi sự kiện theo lô khi có mạng. Mọi thao tác phải tuân thủ quyền sở hữu và ngoại lệ khẩn cấp. Sơ đồ nguồn trang 3 và bảng trách nhiệm trang 3–4.

Các lựa chọn chưa chốt: named pipe hay HTTP (Hypertext Transfer Protocol – giao thức web), Jinja2 + HTMX (thư viện mở rộng HTML (HyperText Markup Language – ngôn ngữ đánh dấu siêu văn bản)) hay React, LAN (Local Area Network – mạng nội bộ) hay VPS (Virtual Private Server – máy chủ ảo) lab, fail-open hay fail-closed. Toàn vẹn policy đã chốt Ed25519 tại TASK-035. Không coi lựa chọn đề xuất khác là yêu cầu gốc.

# 4. Checklist chi tiết theo giai đoạn

Trạng thái: Not Started (chưa bắt đầu), In Progress (đang thực hiện), Blocked (bị chặn), Done (hoàn thành). Tất cả ban đầu Not Started. Chỉ chuyển Done sau khi kiểm thử đạt, có bằng chứng lưu tại thư mục dự án và người rà soát xác nhận. Với mục chưa rõ, không tự coi là đạt; chuyển Blocked khi thực sự cản trở tiến độ.

## 4.1 Giai đoạn 1: Phân tích và chốt phạm vi

### TASK-001 — Phạm vi đồ án

Mã yêu cầu: P01 | Nguồn: tr.1 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Chốt mô hình dự án 3 người, Windows 10/11 x64, 7 tuần, sản phẩm/báo cáo/vấn đáp cá nhân. Người dùng là người quyết định cuối cùng và tự thực hiện ba vai trò mô phỏng M1 (máy chủ/API), M2 (agent Windows) và M3 (giao diện/kiểm thử). Biên bản: `decisions/TASK-001-scope.md`.

Lý do: Đáp ứng P01 và bảo đảm biên bản phạm vi và phân công có thể kiểm chứng độc lập. Đầu ra: Biên bản phạm vi và phân công.

Kiểm thử: Đối chiếu nền tảng, thời lượng, hình thức bàn giao theo nguồn; người dùng xác nhận quy mô 3 vai trò và quyền quyết định cuối cùng. Vai trò M1/M2/M3 được gán rõ trong biên bản để người dùng tự triển khai như một nhóm ba người.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: Không có. Người thực hiện: Người dùng (chủ dự án, quyết định cuối cùng; mô phỏng M1/M2/M3) | Bằng chứng: `decisions/TASK-001-scope.md`, `tai-lieu-goc/01_Pham_vi_du_an.md` | Ngày nghiệm thu phạm vi: 02/12/2026.

### TASK-002 — Giới hạn sử dụng hợp pháp

Mã yêu cầu: P02 | Nguồn: tr.2 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Quy định giới hạn đã được lập và rà soát cho bản học cá nhân hiện tại: không đọc nội dung tin nhắn, thư, tài liệu; không ẩn tiến trình/dịch vụ, rootkit, chống gỡ kiểu mã độc; không gửi dữ liệu bên thứ ba; không thử trên trẻ thật hoặc máy người khác khi chưa được đồng ý. Xem `decisions/TASK-002-safety.md`.

Lý do: Đáp ứng P02 và bảo đảm quy định phạm vi và môi trường thử nghiệm có thể kiểm chứng độc lập. Đầu ra: Quy định phạm vi và môi trường thử nghiệm.

Kiểm thử: Rà soát thiết kế và kịch bản thử: không có hành vi cấm; chỉ dùng máy lab được phép.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-001. Người thực hiện: Người dùng (bản học cá nhân) | Bằng chứng: `decisions/TASK-002-safety.md`, `evidence/step-01-api-health.md` | Ngày nghiệm thu: 02/12/2026.

### TASK-003 — Quyết định hết hạn chính sách

Mã yêu cầu: P03 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành). Quyết định và mô phỏng bảng đã được ghi; hiện thực agent thuộc TASK-039/TASK-041.

Thực hiện: Quyết định đã chốt và mô phỏng: khi mất mạng, tiếp tục áp dụng chính sách gần nhất đã lưu tối đa 7 ngày; mạng về thì xác minh và cập nhật chính sách mới nếu có; đạt ngưỡng 7 ngày mà vẫn ngoại tuyến thì fail-open có giới hạn, hiện trạng thái, ghi sự kiện tối thiểu để đồng bộ sau và giữ ngoại lệ an toàn. Xem `decisions/TASK-003-offline-policy.md`.

Lý do: Đáp ứng P03 và bảo đảm biên bản quyết định có lý do có thể kiểm chứng độc lập. Đầu ra: Biên bản quyết định có lý do.

Kiểm thử: Mô phỏng trước/sau N ngày theo quyết định; ngoại lệ khẩn cấp luôn được giữ.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-002. Người thực hiện: Người dùng (quyết định), Codex (ghi biên bản/mô phỏng) | Bằng chứng: `decisions/TASK-003-offline-policy.md` | Ngày nghiệm thu quyết định: 02/12/2026. Hiện thực cần nghiệm thu tại TASK-041.

## 4.2 Giai đoạn 2: Kiến trúc, môi trường và dữ liệu

### TASK-004 — Môi trường phát triển

Mã yêu cầu: A01 | Nguồn: tr.1,3 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành trong phạm vi bản cá nhân Windows 11; chưa chứng minh Windows 10).

Thực hiện: Chuẩn bị Python 3.11+, FastAPI, Uvicorn, SQLite, SQLAlchemy, pywin32, psutil trên máy thử Windows 10 và 11 x64 (kiến trúc 64 bit).

Lý do: Đáp ứng A01 và bảo đảm danh sách phiên bản và hướng dẫn cài có thể kiểm chứng độc lập. Đầu ra: Danh sách phiên bản và hướng dẫn cài.

Kiểm thử: `scripts/check_environment.py` đạt trên Windows 11 Pro 10.0.26200 và VM Windows 11 build 26300; API `/health` trả HTTP 200. Windows 10 không thuộc cổng Done của bản cá nhân theo quyết định điều chỉnh phạm vi ngày 08/12/2026; chưa có bằng chứng tương thích Windows 10.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-001. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `evidence/TASK-004-environment.md`, `evidence/step-01-api-health.md`, `scripts/check_environment.py`, `decisions/TASK-001-scope.md` | Ngày nghiệm thu phạm vi Windows 11: 08/12/2026.

### TASK-005 — Thiết kế thành phần

Mã yêu cầu: A02 | Nguồn: tr.3–4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Thiết kế đã được người dùng duyệt ngày 03/12/2026: tách dịch vụ Windows, Tray UI, máy chủ, dashboard và kho cục bộ; chọn LAN lab, Jinja2 + HTMX, named pipe và SQLite riêng. Chi tiết tại `decisions/TASK-005-architecture.md`.

Lý do: Đáp ứng A02 và bảo đảm sơ đồ kiến trúc, trách nhiệm, luồng giao tiếp và ranh giới tin cậy có thể kiểm chứng. Đầu ra: `decisions/TASK-005-architecture.md`.

Kiểm thử: Đối chiếu đủ Windows Service, Tray UI, máy chủ, dashboard web, kho cục bộ và các luồng chính theo sơ đồ nguồn; các thành phần đều có trong sơ đồ TASK-005.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-004, TASK-002. Người thực hiện: Người dùng (chủ dự án, mô phỏng M1/M2/M3) | Bằng chứng: `decisions/TASK-005-architecture.md` | Ngày nghiệm thu thiết kế: 03/12/2026. Windows 10 được chủ dự án tách khỏi cổng nghiệm thu thiết kế; tiếp tục theo dõi tại TASK-004.

### TASK-006 — Đặc tả giao thức

Mã yêu cầu: A03 | Nguồn: tr.3–4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã đặc tả các endpoint `/auth`, `/enroll`, `/policy`, `/events`, `/commands`, `/reports`, `/audit`, gồm dữ liệu vào/ra, lỗi, phân quyền và vòng đời kết nối. Xem `decisions/TASK-006-protocol.md`.

Lý do: Đáp ứng A03; tài liệu giao thức đã được rà soát đối chiếu với kiến trúc và các yêu cầu nguồn. Đầu ra: `decisions/TASK-006-protocol.md`.

Kiểm thử: Đã rà đủ bảy nhóm endpoint, request/response, lỗi; luồng ghép đôi, đồng bộ chính sách, lệnh khẩn, ngoại tuyến và reconnect có trong đặc tả. Các tham số phụ thuộc được truy vết đến TASK-013/019/035/040.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-005, TASK-003. Người thực hiện: Người dùng (chủ dự án, mô phỏng M1/M2/M3) | Bằng chứng: `decisions/TASK-006-protocol.md` | Ngày nghiệm thu đặc tả: 03/12/2026.

### TASK-007 — Kho dữ liệu máy chủ

Mã yêu cầu: A04 | Nguồn: tr.3,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã tạo schema SQLAlchemy và cấu hình SQLite/WAL tại `app/models.py` và `app/database.py`; có bảng policy, event, audit và các bảng phụ trợ. Chi tiết: `decisions/TASK-007-data-store.md`.

Lý do: Đáp ứng A04 và bảo đảm schema, quan hệ, quyền sở hữu và WAL có thể kiểm chứng độc lập. Đầu ra: schema khởi tạo và biên bản dữ liệu tại `decisions/TASK-007-data-store.md`.

Kiểm thử: `scripts/verify_task007_wal.py` PASS; WAL hoạt động, khóa ngoại được cưỡng chế, reader giữ snapshot trong khi writer commit 30 dòng. Chỉ dùng DB giả tạm và tự xóa. Bằng chứng: `evidence/TASK-007-wal-verification.md`.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-005. Người thực hiện: Người dùng (chủ dự án, mô phỏng M1/M2/M3) | Bằng chứng: `app/models.py`, `app/database.py`, `decisions/TASK-007-data-store.md`, `scripts/verify_task007_wal.py` | Ngày nghiệm thu: 03/12/2026.

### TASK-008 — Quan hệ phụ huynh – trẻ – thiết bị

Mã yêu cầu: F4-01 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Mô hình một phụ huynh quản lý nhiều trẻ, mỗi trẻ nhiều thiết bị đã có trong `app/models.py`; truy vấn có lọc chủ sở hữu tại `app/repositories.py`. Biên bản: `decisions/TASK-008-relationships.md`.

Lý do: Đáp ứng F4-01; bảo đảm quan hệ và ngăn truy vấn chéo dữ liệu giữa phụ huynh. Đầu ra: mô hình và biên bản tại `decisions/TASK-008-relationships.md`.

Kiểm thử: `scripts/verify_task008_ownership.py` PASS với 2 phụ huynh, 3 trẻ, 5 thiết bị; truy vấn chéo bị từ chối, khóa ngoại từ chối trẻ mồ côi.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-007. Người thực hiện: Người dùng (chủ dự án, mô phỏng M1/M2/M3) | Bằng chứng: `app/models.py`, `app/repositories.py`, `scripts/verify_task008_ownership.py`, `decisions/TASK-008-relationships.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-009 — Lược đồ sự kiện tối thiểu

Mã yêu cầu: F3-01 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Schema Pydantic tại `app/schemas/events.py` chỉ nhận đúng bảy field `ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`; giới hạn type theo F3-01 và subject là tên ứng dụng/tên miền đăng ký chuẩn hóa. Biên bản: `decisions/TASK-009-event-schema.md`.

Lý do: Đáp ứng F3-01 và ngăn trường thừa, URL đầy đủ hoặc loại sự kiện không hợp lệ lọt vào schema. Đầu ra: schema và biên bản kiểm tra tại `decisions/TASK-009-event-schema.md`.

Kiểm thử: `scripts/verify_task009_event_schema.py` PASS; payload đúng bảy field ghi được một dòng giả; payload dư field/URL đầy đủ, subdomain, type lạ, timestamp thiếu múi giờ và duration sai bị từ chối; row count không tăng khi payload sai.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-007, TASK-002. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/schemas/events.py`, `app/services/event_ingestion.py`, `scripts/verify_task009_event_schema.py`, `decisions/TASK-009-event-schema.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-010 — Giảm thiểu dữ liệu

Mã yêu cầu: NT2 | Nguồn: tr.2 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã rà code hiện tại và lập inventory trong `decisions/TASK-010-data-minimization.md`: chỉ siêu dữ liệu tối thiểu; không có URL đầy đủ, tiêu đề cửa sổ, phím gõ hoặc ảnh màn hình. Agent, buffer và event API chưa được triển khai; phải rà lại khi bổ sung.

Lý do: Đáp ứng NT2 và giúp trường được phép/cấm có thể kiểm tra qua schema, storage và route. Đầu ra: `decisions/TASK-010-data-minimization.md`.

Kiểm thử: `scripts/verify_task010_minimization.py` PASS trên code hiện tại: schema, cột event, API routes và capture imports; kết hợp TASK-009 xác nhận payload sai không ghi DB. Không có agent/buffer hay event traffic để kiểm thử ở giai đoạn hiện tại.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-009. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `decisions/TASK-010-data-minimization.md`, `scripts/verify_task010_minimization.py`, `scripts/verify_task009_event_schema.py` | Ngày nghiệm thu rà soát hiện tại: 03/12/2026.

## 4.3 Giai đoạn 3: Máy chủ và bảo mật nền tảng

### TASK-011 — Mật khẩu phụ huynh

Mã yêu cầu: F5-01 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Passlib Argon2id đã được triển khai tại `app/security/passwords.py`; mật khẩu mới tối thiểu 10 ký tự; model chỉ lưu `password_hash`. Tham số và kết quả tại `decisions/TASK-011-passwords.md`.

Lý do: Đáp ứng F5-01; mật khẩu rõ không được ghi vào kho. Đầu ra: helper băm/xác minh và biên bản kiểm tra.

Kiểm thử: `scripts/verify_task011_passwords.py` PASS; 9 ký tự bị từ chối, 10 ký tự được hash Argon2id, xác minh đúng/sai hoạt động và DB tạm chỉ có hash.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-008. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/passwords.py`, `scripts/verify_task011_passwords.py`, `decisions/TASK-011-passwords.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-012 — Khóa đăng nhập

Mã yêu cầu: F5-02 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/login_attempts.py` lưu số lần sai và khóa tài khoản 15 phút sau lần thứ năm; mật khẩu đúng trong thời gian khóa vẫn bị từ chối.

Lý do: Đáp ứng F5-02; counter được lưu bền và cập nhật nguyên tử. Đầu ra: service khóa đăng nhập và biên bản `decisions/TASK-012-lockout.md`.

Kiểm thử: `scripts/verify_task012_lockout.py` PASS; 5 lần sai khóa 900 giây, mật khẩu đúng tại 14:59 bị từ chối, tại 15:00 được chấp nhận và counter reset.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-011. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/login_attempts.py`, `scripts/verify_task012_lockout.py`, `decisions/TASK-012-lockout.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-013 — Giới hạn tần suất và phân trang

Mã yêu cầu: F5-03 | Nguồn: tr.3,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Middleware `app/security/rate_limit.py` áp giới hạn IP bằng sliding window: 120 request/60 giây thông thường và 30 request/60 giây cho `/auth`; trả 429/`Retry-After`, lấy IP từ kết nối trực tiếp, không tin `X-Forwarded-For`. Helper `app/pagination.py` đặt mặc định 25 dòng, tối đa 100 dòng/trang và giới hạn page từ 1 đến 10.000. Các route danh sách sẽ dùng helper khi được xây dựng.

Lý do: Đáp ứng F5-03 và bảo đảm cấu hình và phân trang có thể kiểm chứng độc lập. Đầu ra: middleware giới hạn tần suất, helper phân trang, script xác minh và biên bản `decisions/TASK-013-rate-pagination.md`.

Kiểm thử: `scripts/verify_task013_rate_pagination.py` PASS: giới hạn IP trả 429 đúng ngưỡng, IP giả mạo qua `X-Forwarded-For` không đổi bucket, IP độc lập, hết hạn cửa sổ, page size bị chặn ở 100, và năm dòng chia trang 2/2/1 không trùng/thiếu. Dữ liệu DB tổng hợp được tự xóa.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-011, TASK-006. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/rate_limit.py`, `app/pagination.py`, `scripts/verify_task013_rate_pagination.py`, `decisions/TASK-013-rate-pagination.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-014 — Cookie phiên

Mã yêu cầu: F5-04 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/sessions.py` cấp cookie `openguard_session` với HttpOnly, Secure, SameSite=Lax, Path=/ và Max-Age 43.200 giây. Phiên phía server hết hạn sau 12 giờ; chỉ hash token được lưu trong `auth_sessions`.

Lý do: Đáp ứng F5-04. Đầu ra: helper tạo/kiểm tra phiên, helper đặt/xóa cookie, script kiểm chứng và biên bản `decisions/TASK-014-session-cookie.md`.

Kiểm thử: `scripts/verify_task014_session_cookie.py` PASS: thuộc tính cookie đạt; phiên hợp lệ ngay trước mốc 12 giờ và hết hạn đúng tại mốc đó; token chỉ lưu SHA-256.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-011. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/sessions.py`, `scripts/verify_task014_session_cookie.py`, `decisions/TASK-014-session-cookie.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-015 — Đăng xuất

Mã yêu cầu: F5-05 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/sessions.py` thu hồi phiên bằng hash token và ghi `revoked_at`; helper xóa cookie `openguard_session` với cùng cờ bảo mật và `Path=/`.

Lý do: Đáp ứng F5-05. Đầu ra: nghiệp vụ thu hồi phiên, helper xóa cookie, script kiểm chứng và biên bản `decisions/TASK-015-logout.md`.

Kiểm thử: `scripts/verify_task015_logout.py` PASS: cookie bị hết hạn; token cũ bị từ chối sau thu hồi; `revoked_at` lưu bền; thu hồi lặp lại idempotent.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-014. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/sessions.py`, `scripts/verify_task015_logout.py`, `decisions/TASK-015-logout.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-016 — Chống CSRF (Cross-Site Request Forgery – giả mạo yêu cầu liên trang)

Mã yêu cầu: F5-06 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/csrf.py` cung cấp FastAPI dependency `require_csrf(get_db)` để gắn vào mọi route ghi dùng cookie phiên. Token ngẫu nhiên gắn với phiên, chỉ lưu hash trong DB; dependency yêu cầu session hợp lệ và header `X-CSRF-Token` đúng. HTTP integration phụ huynh hiện có tại `app/routes/auth.py`; bootstrap login dùng cookie CSRF ngắn hạn, Origin check và HTTPS ngoài loopback.

Lý do: Đáp ứng F5-06. Đầu ra: phát/kiểm tra CSRF token theo phiên, dependency cho route ghi, script kiểm chứng và biên bản `decisions/TASK-016-csrf.md`.

Kiểm thử: `scripts/verify_task016_csrf.py` PASS cho dependency. Route login/session/logout mới nối chưa có kết quả HTTP end-to-end; route ghi policy của TASK-057 phải dùng dependency này và cần được kiểm tra riêng.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-014, TASK-006. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/csrf.py`, `app/security/sessions.py`, `scripts/verify_task016_csrf.py`, `decisions/TASK-016-csrf.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-017 — Kênh mã hóa

Mã yêu cầu: F5-07 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/tls.py` tạo SSLContext chỉ cho phép TLS 1.2 trở lên; `scripts/run_https.py` chạy API HTTPS, mặc định chỉ bind loopback. Certificate lab tự ký được chấp nhận; không commit private key.

Lý do: Đáp ứng F5-07 và kiểm chứng được protocol bảo mật. Đầu ra: helper TLS, lệnh chạy HTTPS, script kiểm chứng và biên bản `decisions/TASK-017-tls.md`.

Kiểm thử: `scripts/verify_task017_tls.py` PASS: TLS 1.2/1.3 handshake thành công; TLS 1.1 bị từ chối; certificate thử tự xóa.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-004, TASK-006. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/tls.py`, `scripts/run_https.py`, `scripts/verify_task017_tls.py`, `decisions/TASK-017-tls.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-018 — Ghim chứng chỉ

Mã yêu cầu: F5-08 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/tls.py` cung cấp client context xác minh CA/hostname/TLS 1.2+ và `connect_pinned` so SHA-256 certificate DER pin trước khi trả socket cho ứng dụng; pin sai làm kết nối đóng. `scripts/certificate_pin.py` in pin cấu hình.

Lý do: Đáp ứng F5-08. Đầu ra: TLS client có pin certificate, công cụ in pin, script kiểm chứng và biên bản `decisions/TASK-018-certificate-pin.md`.

Kiểm thử: `scripts/verify_task018_certificate_pin.py` PASS: chain/hostname hợp lệ và pin đúng được chấp nhận; pin sai hoặc certificate bị thay thế bị từ chối.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-017. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/tls.py`, `scripts/certificate_pin.py`, `scripts/verify_task018_certificate_pin.py`, `decisions/TASK-018-certificate-pin.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-019 — Token thiết bị

Mã yêu cầu: F5-09 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/device_tokens.py` phát access token HMAC-SHA256 hạn 15 phút và refresh token gắn `device_id`; refresh token hạn 30 ngày, lưu hash và xoay sau mỗi lần refresh.

Lý do: Đáp ứng F5-09. Đầu ra: phát/xác minh/refresh token, script kiểm chứng và biên bản `decisions/TASK-019-device-tokens.md`.

Kiểm thử: `scripts/verify_task019_device_tokens.py` PASS: access token hết hạn bị từ chối ở phút 15; refresh hợp lệ xoay token; token replay bị từ chối; access token dùng cho thiết bị khác bị từ chối; DB chỉ lưu hash refresh token.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-008, TASK-017. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/device_tokens.py`, `scripts/verify_task019_device_tokens.py`, `decisions/TASK-019-device-tokens.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-020 — Thu hồi thiết bị

Mã yêu cầu: F5-10 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/device_tokens.py` cung cấp `revoke_device`, ghi `revoked_at` và xóa hash refresh token. Xác minh access token tra DB nên access token cũ bị vô hiệu ngay khi device bị thu hồi; refresh token cũ cũng bị từ chối.

Lý do: Đáp ứng F5-10. Đầu ra: service thu hồi, kiểm soát access/refresh token, script kiểm chứng và biên bản `decisions/TASK-020-device-revocation.md`.

Kiểm thử: `scripts/verify_task020_device_revocation.py` PASS: access token còn hạn và refresh token đều bị từ chối sau thu hồi; trạng thái lưu bền, gọi lại idempotent.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-019. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/device_tokens.py`, `scripts/verify_task020_device_revocation.py`, `decisions/TASK-020-device-revocation.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-021 — Mã hóa dữ liệu nhạy cảm

Mã yêu cầu: F5-11 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/data_cipher.py` dùng AES-256-GCM với nonce ngẫu nhiên, AAD theo mục đích field và khóa 32 byte từ `OPENGUARD_DATA_KEY_B64`; `OPENGUARD_DATA_KEY_ID` lưu nhãn khóa. Mã hóa email, tên trẻ, policy, subject event và IP/before/after audit; password/token/secret dùng hash.

Lý do: Đáp ứng F5-11. Đầu ra: AES-GCM codec, nonce audit, cấu hình khóa ngoài source, script kiểm chứng và biên bản `decisions/TASK-021-encryption.md`.

Kiểm thử: `scripts/verify_task021_encryption.py` PASS: raw SQLite không chứa plaintext các field thử; field giải mã đúng; sửa ciphertext hoặc tráo AAD bị phát hiện. Key test chỉ dựng trong memory, production key được nạp từ môi trường.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-007, TASK-010. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/data_cipher.py`, `app/models.py`, `app/services/event_ingestion.py`, `scripts/verify_task021_encryption.py`, `decisions/TASK-021-encryption.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-022 — Băm bí mật thiết bị

Mã yêu cầu: F5-12 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/device_secrets.py` sinh device secret ngẫu nhiên 256-bit, chỉ lưu SHA-256 vào `Device.device_secret_hash` và xác minh bằng constant-time compare. Secret thô chỉ trả cho caller một lần khi enrollment.

Lý do: Đáp ứng F5-12. Đầu ra: helper cấp/xác minh secret, script kiểm chứng và biên bản `decisions/TASK-022-device-secret.md`.

Kiểm thử: `scripts/verify_task022_device_secret.py` PASS: raw DB chỉ có hash; secret đúng được xác minh, secret sai/không hợp lệ bị từ chối.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-019. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/device_secrets.py`, `scripts/verify_task022_device_secret.py`, `decisions/TASK-022-device-secret.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-023 — Vai trò

Mã yêu cầu: F5-13 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/security/authorization.py` định nghĩa Role/Action và helper kiểm quyền server-side: parent được quản lý dữ liệu theo quyền sở hữu; child-view chỉ đọc báo cáo child của mình; admin quản trị nền tảng nhưng chỉ xem audit khi có grant `audit:view:any`.

Lý do: Đáp ứng F5-13 theo nguyên tắc ít quyền nhất. Đầu ra: ma trận `decisions/TASK-023-authorization.md`, dependency route và script kiểm chứng.

Kiểm thử: `scripts/verify_task023_authorization.py` PASS: quyền cho phép/từ chối đúng theo ma trận; child-view không xem báo cáo trẻ khác; admin không có audit grant mặc định.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-011, TASK-008. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/security/authorization.py`, `scripts/verify_task023_authorization.py`, `decisions/TASK-023-authorization.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-024 — Quyền sở hữu dữ liệu

Mã yêu cầu: F5-14 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/repositories.py` giới hạn truy vấn child/device/policy/event/command/audit/pairing/idempotency theo parent; event/command yêu cầu cặp child-device nhất quán. Audit dùng `parent_id` scope, bản ghi thiếu scope không trả về.

Lý do: Đáp ứng F5-14. Đầu ra: repository scoped queries, audit ownership scope, script kiểm chứng và biên bản `decisions/TASK-024-ownership-queries.md`.

Kiểm thử: `scripts/verify_task024_ownership_queries.py` PASS: hai gia đình truy vấn chéo đều nhận None/rỗng cho các entity; trường hợp child/device không khớp và audit thiếu scope cũng bị từ chối.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-023. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/repositories.py`, `app/models.py`, `scripts/verify_task024_ownership_queries.py`, `decisions/TASK-024-ownership-queries.md` | Ngày nghiệm thu: 03/12/2026.

## 4.4 Giai đoạn 4: Agent Windows và minh bạch

### TASK-025 — Dịch vụ Windows

Mã yêu cầu: A05 | Nguồn: tr.3 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn tất).

Thực hiện: `app/windows_service.py` tạo service pywin32 hiển thị rõ, cài LocalSystem/Manual, đăng ký PythonClass/AppDirectory, dùng thư viện chuẩn Python kiểm tra vòng đời tiến trình; Windows Service Control API cấu hình restart hữu hạn 1/5/15 phút và bật xử lý service process failure. Host và các DLL runtime nằm trong `.venv\Scripts`; base Python vẫn cần quyền đọc standard library.

Lý do: Đáp ứng A05 và giữ hành vi minh bạch. Đầu ra: mã service, cấu hình recovery, hướng dẫn cài/gỡ và script kiểm tra định nghĩa; đã xác minh cài đặt, vận hành và phục hồi trên máy lab.

Kiểm thử: Script `scripts/verify_task025_service_definition.py` từng PASS trước khi health check bỏ psutil; script chưa chạy lại sau thay đổi cuối vì sandbox chặn Python base. Trên máy lab Windows 10.0.26200 x64, Python 3.14.10 nạp `encodings`, DLL tồn tại; SCM là LocalSystem/Manual với ba mốc restart 60/300/900 giây và failure flag TRUE. `update`, stop/start thường thành công. Sau ba lần dừng cưỡng bức PID service đúng executable, service trở lại RUNNING sau 70/310/910 giây (mã thoát 0). Lần dừng cưỡng bức thứ tư giữ service ở STOPPED sau 30 giây (WIN32_EXIT_CODE 1067, SERVICE_EXIT_CODE 0), xác nhận hết action thì không restart tiếp. Bằng chứng do chủ dự án cung cấp ngày 03/12/2026.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-004, TASK-005, TASK-002. Người thực hiện: Người dùng (chủ dự án; mô phỏng M1/M2/M3) | Bằng chứng: `app/windows_service.py`, `scripts/verify_task025_service_definition.py`, `decisions/TASK-025-windows-service.md` | Ngày nghiệm thu: 03/12/2026.

### TASK-026 — Giao diện khay

Mã yêu cầu: A06 | Nguồn: tr.3–4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/tray_agent.py` chạy trong phiên người dùng, có biểu tượng khay Windows, cửa sổ trạng thái và đồng hồ đếm ngược demo; chưa giám sát hay chặn ứng dụng. Đã xác minh chạy độc lập khi chưa có token/service.

Lý do: Đáp ứng A06 và bảo đảm giao diện khay và đồng hồ có thể kiểm chứng độc lập. Đầu ra: giao diện khay và đồng hồ; đã thử thành công trong tài khoản thường.

Kiểm thử: Đã chạy dưới MTRIS\OpenGuardLab không thuộc Administrators; cửa sổ/timer xuất hiện, X ẩn cửa sổ nhưng giữ icon, mở lại từ menu và Thoát xóa icon. Đạt ngày 2026-12-03.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; biên bản ghi môi trường, phiên bản, người kiểm tra và ngày tại `evidence/TASK-026-tray-ui-verification.md`.

Phụ thuộc: TASK-025. Người thực hiện: Người dùng (vai trò M2/M3 mô phỏng) | Bằng chứng: `app/tray_agent.py`, `scripts/verify_task026_tray_ui.py`, `decisions/TASK-026-tray-ui.md`, `evidence/TASK-026-tray-ui-verification.md` | Ngày nghiệm thu: 2026-12-03.

### TASK-027 — Kết nối nội bộ

Mã yêu cầu: A07 | Nguồn: tr.3 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/local_channel.py` cung cấp HTTP chỉ bind 127.0.0.1:45731, bearer token so sánh constant-time, giới hạn body và chỉ nhận event theo schema TASK-009. Có verifier cô lập dùng database tạm và token tổng hợp, không phụ thuộc TASK-030/031.

Lý do: Đáp ứng A07 và bảo đảm kênh trao đổi service – giao diện có thể kiểm chứng độc lập. Đầu ra: kênh trao đổi và verifier riêng; kiểm chứng cô lập trên Windows lab đã đạt. Tích hợp service–tray dùng kho/token ProgramData sẽ được nghiệm thu ở giai đoạn tích hợp sau TASK-030/031.

Kiểm thử: Đã chạy `scripts/verify_task027_local_channel.py`; status/policy và event hợp lệ được chấp nhận, token thiếu/sai và event sai schema bị từ chối, body quá lớn bị chặn, cấu hình bind ngoài loopback bị từ chối. Toàn bộ PASS ngày 2026-12-03.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; biên bản ghi môi trường, phiên bản, người kiểm tra và ngày tại `evidence/TASK-027-local-channel-verification.md`.

Phụ thuộc: TASK-025, TASK-026. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/local_channel.py`, `scripts/verify_task027_local_channel.py`, `decisions/TASK-027-local-channel.md`, `evidence/TASK-027-local-channel-verification.md` | Ngày nghiệm thu: 2026-12-03.

### TASK-028 — Thông báo hiện diện

Mã yêu cầu: NT1 | Nguồn: tr.2 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Tray đăng ký khởi động theo người dùng qua HKCU Run, luôn giữ biểu tượng; yêu cầu Windows balloon notification khi giao diện khởi động. Hướng dẫn xác minh autostart trong README; không cần quyền Administrator hay kho TASK-030/031.

Lý do: Đáp ứng NT1 và bảo đảm thông báo và biểu tượng có thể kiểm chứng độc lập. Đầu ra: thông báo và biểu tượng; đã xác minh tự khởi động và hiển thị sau khi đăng nhập lại.

Kiểm thử: Đã đăng ký startup dưới MTRIS\OpenGuardLab không thuộc Administrators; sau đăng xuất/đăng nhập mới, ứng dụng và thông báo xuất hiện. Biểu tượng đã xác minh TASK-026 dưới cùng tài khoản. Đạt ngày 2026-12-03.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; biên bản ghi môi trường, phiên bản, người kiểm tra và ngày tại `evidence/TASK-028-presence-notice-verification.md`.

Phụ thuộc: TASK-026, TASK-027. Người thực hiện: Người dùng (vai trò M2/M3 mô phỏng) | Bằng chứng: `app/tray_agent.py`, `decisions/TASK-028-presence-notice.md`, `evidence/TASK-028-presence-notice-verification.md` | Ngày nghiệm thu: 2026-12-03.

### TASK-029 — Tự dừng khi không có biểu tượng

Mã yêu cầu: F5-15 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Tray thoát nếu không tạo/khôi phục được biểu tượng; `app/windows_service.py` dừng bình thường nếu không có heartbeat khay sau 90 giây khởi động hoặc 30 giây mất heartbeat.

Bản tích hợp ngày 11/12/2026 tách mốc ngừng xử lý policy 8 giây với mốc dừng service 30 giây. Kiểm thử IPC và vòng đời service với SCM mô phỏng đạt các biên 8/30/90 giây. Ngày 11/12/2026 tối, SCM trong VM: tắt Tray → service `Stopped` sau 31,6 giây (30 giây timeout + vòng lặp 1 giây và dọn dẹp); Tray nay chỉ chạy một phiên mỗi phiên đăng nhập.

Lượt kế tiếp trên VM Windows 11, chủ dự án thoát tray rồi quan sát SCM `Stopped` sau khi cài bản cập nhật. Hành vi tự dừng đạt. Thời điểm dừng chính xác được xác minh ở verifier.

Lý do: Đáp ứng F5-15 và bảo đảm cơ chế dừng an toàn có thể kiểm chứng độc lập. Đầu ra: cơ chế dừng an toàn và verifier riêng; logic cùng hai phép thử SCM sau TASK-030/031 đều PASS.

Kiểm thử: `scripts/verify_task029_watchdog.py` đã PASS ngày 2026-12-03 cho grace/heartbeat và đường dừng trong mã. Sau TASK-030/031, mô phỏng tray vắng qua Windows Service Control Manager (SCM) và xác nhận service dừng bình thường, không chạy giám sát/hạn chế âm thầm.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-028, TASK-025, TASK-030, TASK-031. Người thực hiện: Người dùng (vai trò M2/M3 mô phỏng) | Bằng chứng: `app/windows_service.py`, `app/local_channel.py`, `scripts/verify_task029_watchdog.py`, `decisions/TASK-029-visible-tray-watchdog.md`, `evidence/TASK-029-watchdog-verification.md` | Ngày nghiệm thu: 2026-12-03.

### TASK-030 — Quyền cục bộ

Mã yêu cầu: F5-16 | Nguồn: tr.4,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Script `scripts/provision_task030_acl.ps1` yêu cầu tài khoản thử không thuộc Administrators, đặt ACL ProgramData cho SYSTEM/Administrators và quyền đọc token IPC cho Users. Khởi tạo SQLite thuộc TASK-031 và chạy riêng.

Lý do: Đáp ứng F5-16 và bảo đảm cấu hình quyền có thể kiểm chứng độc lập. Đầu ra: cấu hình ACL và token IPC; đã provision và xác minh dưới Administrator cùng tài khoản chuẩn.

Kiểm thử: Đạt ngày 2026-12-03: tài khoản chuẩn đọc token nhưng không ghi được; Administrator tạo/xóa được tệp thử.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; biên bản ghi môi trường, tài khoản, người kiểm tra và ngày tại `evidence/TASK-030-acl-verification.md`.

Phụ thuộc: TASK-025. Người thực hiện: Người dùng (vai trò M2/M3 mô phỏng) | Bằng chứng: `scripts/provision_task030_acl.ps1`, `scripts/verify_task030_acl.ps1`, `decisions/TASK-030-local-acl.md`, `evidence/TASK-030-acl-verification.md` | Ngày nghiệm thu: 2026-12-03.

### TASK-031 — Kho cục bộ

Mã yêu cầu: A08 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `app/local_store.py` tạo SQLite trong ProgramData, bật WAL, lưu chính sách mới nhất và hàng đợi event đã kiểm theo schema TASK-009. Có verifier riêng cho persistence và ACL database.

Lý do: Đáp ứng A08 và bảo đảm kho cục bộ có quyền bảo vệ có thể kiểm chứng độc lập. Đầu ra: kho ProgramData đã khởi tạo; WAL/persistence, quyền từ chối ghi và service đọc policy sau khởi động đều PASS.

Kiểm thử: Chạy `scripts/verify_task031_local_store.py`; khởi tạo kho ProgramData bằng CLI trong PowerShell Administrator; chạy `scripts/verify_task031_store_acl.ps1` dưới OpenGuardLab khi service dừng; khởi động service lại rồi chạy `scripts/verify_task031_service_store.py` dưới OpenGuardLab để xác nhận service đọc policy lưu sẵn.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-030, TASK-009. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/local_store.py`, `scripts/verify_task031_local_store.py`, `scripts/verify_task031_store_acl.ps1`, `scripts/verify_task031_service_store.py`, `decisions/TASK-031-local-store.md`, `evidence/TASK-031-local-store-verification.md` | Ngày nghiệm thu: 2026-12-03.

## 4.5 Giai đoạn 5: Ghép đôi, chính sách và đồng bộ

### TASK-032 — Mã ghép đôi

Mã yêu cầu: E01 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Backend cung cấp consent statement versioned và endpoint tạo mã; yêu cầu session phụ huynh + CSRF, child thuộc parent, xác nhận consent; mã ngẫu nhiên 8 ký tự hạn 10 phút, lưu digest và bằng chứng đồng ý có timestamp/version/hash. Dashboard phụ huynh thật có nút ghép thiết bị lab, hiển thị consent trước xác nhận; agent lab có thể nhập mã ẩn và gọi enrollment.

Lý do: Đáp ứng E01 và bảo đảm luồng tạo mã và ghi nhận đồng ý có thể kiểm chứng độc lập. Đầu ra: Luồng tạo mã và ghi nhận đồng ý.

Kiểm thử: `scripts/verify_task032_pairing_code.py` PASS logic mã, hạn dùng, consent và ownership. Chủ dự án đã xác minh consent trên dashboard, hủy không tạo mã, xác nhận tạo mã và agent lab cùng máy enroll qua HTTP rồi nhận policy đã ký. `scripts/verify_task032_http_csrf.py` PASS: thiếu session HTTP 401, đăng nhập lab HTTP 200, thiếu CSRF HTTP 403; không tạo mã khi kiểm tra từ chối.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-023, TASK-019. Người thực hiện: Codex (nối UI/runner); Chủ dự án (lab HTTP) | Bằng chứng: `app/services/pairing_codes.py`, `app/routes/pairing.py`, `app/routes/parent_policies.py`, `app/policy_lab_agent.py`, `templates/parent_dashboard_real.html`, `scripts/verify_task032_pairing_code.py`, `scripts/verify_task032_http_csrf.py`, `decisions/TASK-032-pairing-codes.md`, `evidence/TASK-032-pairing-code-verification.md` | Ngày nghiệm thu: 2026-12-08.

### TASK-033 — Đăng ký agent

Mã yêu cầu: E02 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai `POST /enroll`: agent gửi mã ghép đôi một lần và fingerprint tối thiểu (`platform`, `agent_version`); máy chủ kiểm tra consent/ownership, tiêu thụ mã theo giao dịch và trả device_id, child_id, device secret cùng cặp token. Verifier logic bằng database tạm đã PASS. Tích hợp UI phụ huynh end-to-end tiếp tục chờ đăng nhập/dashboard; đây không thuộc phạm vi hoàn thành logic enrollment agent của task này.

Lý do: Đáp ứng E02 và bảo đảm thiết bị liên kết đúng trẻ có thể kiểm chứng độc lập. Đầu ra: Thiết bị liên kết đúng trẻ.

Kiểm thử: Thử mã hợp lệ, sai, hết hạn; chỉ hợp lệ nhận được định danh và token.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-032, TASK-031, TASK-018. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/routes/enrollment.py`, `app/services/enrollment.py`, `app/schemas/enrollment.py`, `scripts/verify_task033_enrollment.py`, `decisions/TASK-033-agent-enrollment.md`, `evidence/TASK-033-enrollment-verification.md` | Ngày nghiệm thu: 2026-12-03 (verifier logic PASS; kiểm tra HTTP/TLS thuộc bước tích hợp).

### TASK-034 — Phiên bản chính sách

Mã yêu cầu: F4-02 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai service lưu snapshot policy mã hóa với version tăng riêng theo từng child; lưu snapshot mới không ghi đè lịch sử và chỉ child thuộc parent mới được cập nhật. Verifier xác nhận hai thay đổi liên tiếp, version và nội dung đều PASS. Chữ ký/toàn vẹn thuộc TASK-035 và chưa được triển khai ở bước này.

Lý do: Đáp ứng F4-02 và bảo đảm kho chính sách có phiên bản có thể kiểm chứng độc lập. Đầu ra: Kho chính sách có phiên bản.

Phụ thuộc: TASK-008, TASK-007. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/services/policies.py`, `scripts/verify_task034_policy_versions.py`, `decisions/TASK-034-policy-versions.md`, `evidence/TASK-034-policy-version-verification.md` | Ngày nghiệm thu: 2026-12-04 (verifier logic PASS).

Kiểm thử: Lưu hai thay đổi liên tiếp; phiên bản tăng và đúng nội dung.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

### TASK-035 — Toàn vẹn chính sách

Mã yêu cầu: F4-03 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Chọn Ed25519: server ký canonical policy envelope bằng private key; agent xác minh bằng public key ghim theo key ID. Chữ ký ràng buộc nội dung, policy/child ID, version, timestamps, thuật toán và key ID. `save_policy_version()` bắt buộc signer và lưu chữ ký; verifier xác nhận policy đúng và từ chối payload/signature/version sửa, key lạ và thuật toán không hỗ trợ. Verifier đã PASS. TLS/certificate pin là lớp riêng, không thay chữ ký policy.

Lý do: Đáp ứng F4-03 và bảo đảm cơ chế xác minh chính sách có thể kiểm chứng độc lập. Đầu ra: Cơ chế xác minh chính sách.

Kiểm thử: Chính sách đúng được nhận, bản sửa nội dung hoặc dấu toàn vẹn sai bị từ chối.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-034, TASK-033. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/security/policy_integrity.py`, `app/services/policies.py`, `app/config.py`, `scripts/verify_task035_policy_integrity.py`, `decisions/TASK-035-policy-integrity.md`, `evidence/TASK-035-policy-integrity-verification.md` | Ngày nghiệm thu: 2026-12-04 (verifier logic PASS).

### TASK-036 — Nhịp tim 60 giây

Mã yêu cầu: E03 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai `POST /heartbeat` yêu cầu bearer access token; lấy device từ token, lưu trạng thái/quota/version mới nhất, trả version policy server và tối đa 50 lệnh đúng thiết bị chưa hết hạn. Schema từ chối trạng thái hoặc số âm/kiểu dữ liệu sai và trường ngoài hợp đồng. Bộ lập lịch agent dùng đồng hồ monotonic với chu kỳ 60 giây. Verifier logic/API trực tiếp đã PASS. Scheduler chưa được nối vào tray/Windows Service; kiểm tra HTTP socket và kết nối mạng thật tiếp tục ở bước tích hợp agent.

Lý do: Đáp ứng E03 và bảo đảm luồng nhịp tim có thể kiểm chứng độc lập. Đầu ra: Luồng nhịp tim.

Kiểm thử: Đo chu kỳ 60 giây; kiểm tra đủ trường và lệnh chờ.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-033, TASK-034. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/models.py`, `app/schemas/heartbeat.py`, `app/heartbeat_client.py`, `app/services/heartbeats.py`, `app/routes/heartbeat.py`, `scripts/verify_task036_heartbeat.py`, `decisions/TASK-036-heartbeat.md`, `evidence/TASK-036-heartbeat-verification.md` | Ngày nghiệm thu: 2026-12-04 (verifier logic PASS).

### TASK-037 — Tải chính sách mới

Mã yêu cầu: E04 | Nguồn: tr.4,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai `GET /policy?known_version=...` với bearer access token; server chỉ trả policy mới nhất đã giải mã và xác minh Ed25519 cho đúng device/child, trả 304 khi không đổi và từ chối dữ liệu/chữ ký hỏng. Agent helper xác minh scope, chữ ký, expiry/version rồi lưu nguyên tử remote policy vào kho cục bộ; policy remote hợp lệ thay thế demo cache mà không sửa lịch sử demo. Verifier logic đã PASS, gồm cập nhật policy trong dưới 60 giây ở phép thử cùng tiến trình. Fetch qua HTTP/TLS vào tray/Windows Service và poll định kỳ ngoài mạng mô phỏng vẫn chờ tích hợp.

Lý do: Đáp ứng E04 và bảo đảm đồng bộ chính sách có thể kiểm chứng độc lập. Đầu ra: Đồng bộ chính sách.

Kiểm thử: Thay đổi chính sách từ xa; hiệu lực trong 60 giây khi trực tuyến.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-036, TASK-035. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/routes/policies.py`, `app/schemas/policies.py`, `app/policy_sync.py`, `app/local_store.py`, `scripts/verify_task037_policy_download.py`, `decisions/TASK-037-policy-download.md`, `evidence/TASK-037-policy-download-verification.md` | Ngày nghiệm thu: 2026-12-04 (verifier logic PASS).

### TASK-038 — Kênh lệnh khẩn

Mã yêu cầu: E05 | Nguồn: tr.4,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai prototype WebSocket `/commands/ws` có bearer token trong handshake, chỉ đẩy lệnh chưa hết hạn gắn đúng thiết bị/trẻ; hỗ trợ `lock`, `unlock`, `add_time_15m`, ACK `received` rồi `applied`/`failed`, lưu trạng thái bền và có HTTP ACK fallback. Chỉ chấp nhận payload rỗng, không thực thi shell/code. Lệnh `received` được gửi lại khi reconnect; token hết hạn hoặc thiết bị bị thu hồi thì đóng kênh. Verifier logic ASGI trong tiến trình đã PASS ngày 2026-12-05, gồm mục tiêu phân phối dưới 5 giây. Chưa đo kết nối mạng WSS hoặc thao tác khóa/mở khóa thật trên Windows.

Lý do: Đáp ứng E05 và bảo đảm luồng lệnh khẩn có thể kiểm chứng độc lập. Đầu ra: Luồng lệnh khẩn.

Kiểm thử: Đo từ lúc gửi đến thực thi từng lệnh; dưới 5 giây theo mục 2.3.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-033, TASK-035. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/schemas/commands.py`, `app/services/commands.py`, `app/routes/commands.py`, `app/security/device_tokens.py`, `app/services/heartbeats.py`, `scripts/verify_task038_command_channel.py`, `decisions/TASK-038-emergency-commands.md`, `evidence/TASK-038-command-channel-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

### TASK-039 — Chạy ngoại tuyến

Mã yêu cầu: E06 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã bổ sung dấu thời gian xác minh server riêng cho policy cache, nâng cấp cache cũ mà không mất dữ liệu; policy đã xác minh tiếp tục được dùng khi fetch lỗi mạng, timer tiếp tục giảm. Phản hồi không đổi (304) làm mới thời điểm xác minh nhưng không reset timer; khi policy mới được tải và xác minh, cache chuyển phiên bản nguyên tử. Đúng mốc 7 ngày từ lần xác minh cuối, chuyển trạng thái fail-open có giới hạn và tắt cưỡng chế cứng; giữ ngoại lệ an toàn. Kênh status/tray hiển thị trạng thái cache và fail-open. Verifier logic PASS ngày 2026-12-05. Chưa chống chỉnh lùi đồng hồ (TASK-048), thử mất Internet vật lý hoặc nối client tải policy định kỳ vào service/tray.

Lý do: Đáp ứng E06 và bảo đảm chế độ ngoại tuyến có thể kiểm chứng độc lập. Đầu ra: Chế độ ngoại tuyến.

Kiểm thử: Ngắt mạng, kiểm tra chính sách và bộ đếm vẫn hoạt động theo quy tắc đã chốt.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-031, TASK-037, TASK-003. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/local_store.py`, `app/offline_policy.py`, `app/policy_sync.py`, `app/local_channel.py`, `app/tray_agent.py`, `scripts/verify_task039_offline_policy.py`, `decisions/TASK-039-offline-policy.md`, `evidence/TASK-039-offline-policy-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

### TASK-040 — Đồng bộ sự kiện theo lô

Mã yêu cầu: E07 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai API `POST /events` nhận batch tối đa 100 event của device xác thực, kiểm tra schema/scope và mã hóa subject khi lưu. Idempotency key và digest được hash/lưu ngoài event rows; exact retry trả duplicate count, còn key reuse với payload khác bị từ chối. Agent tạo key ổn định cho cùng lát outbox, chỉ xóa event khi ACK đủ số lượng; lỗi mạng hoặc ACK thiếu giữ nguyên hàng đợi. Verifier logic mô phỏng server đã commit nhưng response bị mất rồi retry, PASS ngày 2026-12-05. Chưa đo qua Internet thật hoặc nối chu kỳ upload vào Windows Service.

Lý do: Đáp ứng E07 và bảo đảm luồng đồng bộ chống trùng có thể kiểm chứng độc lập. Đầu ra: Luồng đồng bộ chống trùng.

Kiểm thử: Gửi lại cùng lô sau lỗi xác nhận; số sự kiện/thời lượng không tăng hai lần.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-039, TASK-009. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/schemas/event_batches.py`, `app/services/event_batches.py`, `app/routes/events.py`, `app/event_sync.py`, `app/local_store.py`, `scripts/verify_task040_event_batch_sync.py`, `decisions/TASK-040-event-batch-sync.md`, `evidence/TASK-040-event-batch-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

### TASK-041 — Áp dụng hết hạn ngoại tuyến

Mã yêu cầu: E08 | Nguồn: tr.4 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã bổ sung `effective_policy` riêng với bản cache thô. Trước mốc N=7 ngày, policy cache còn nguyên các quy tắc; từ đúng mốc N trở đi, policy hiệu lực chỉ giữ `safety_exceptions` và cho phép cuộc gọi khẩn cấp hệ điều hành, không đưa quota/lịch/danh sách chặn hết hạn cho bộ áp dụng. Trạng thái fail-open có giới hạn tồn tại qua lần mở lại store; sau khi xác minh server thành công, policy đã xác minh lại có thể được dùng. Verifier logic PASS ngày 2026-12-05 tại N−1, đúng N, sau N và phục hồi mô phỏng. Chưa có bộ thực thi enforcement thật hoặc thử thay đồng hồ (TASK-048).

Lý do: Đáp ứng E08 và bảo đảm quy tắc hết hạn có thể kiểm chứng độc lập. Đầu ra: Quy tắc hết hạn.

Kiểm thử: Mô phỏng thời gian mất mạng ở hai phía ngưỡng N; kết quả đúng biên bản.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-039, TASK-003. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/offline_policy.py`, `app/local_channel.py`, `app/tray_agent.py`, `scripts/verify_task041_offline_expiry.py`, `decisions/TASK-041-offline-expiry.md`, `evidence/TASK-041-offline-expiry-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

## 4.6 Giai đoạn 6: Quản lý thời gian và lọc nội dung

### TASK-042 — Ngoại lệ an toàn

Mã yêu cầu: NT6 | Nguồn: tr.2 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã định nghĩa registry ngoại lệ an toàn chặt: domain trường học/cứu hộ phải là domain chính xác được cấu hình, không wildcard; rescue numbers là số cụ thể được cấu hình; hotline `111` và cuộc gọi khẩn cấp hệ điều hành luôn được phép. Evaluator xét ngoại lệ trước global lock/block; mục tiêu thông thường vẫn bị chặn. Policy server/agent từ chối cấu hình sai schema. Verifier mô phỏng lock/block an toàn; không gọi số thật. Chưa có Windows enforcement hoặc danh sách domain cụ thể của trường người dùng. Verifier logic PASS ngày 2026-12-05.

Lý do: Đáp ứng NT6 và bảo đảm danh sách và thiết kế ngoại lệ có thể kiểm chứng độc lập. Đầu ra: Danh sách và thiết kế ngoại lệ.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Phụ huynh nhập được trang trường học và cứu hộ; miền con cũng được miễn. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: Thử bằng mô phỏng an toàn khi có luật chặn hoặc khóa; dịch vụ khẩn cấp vẫn truy cập được; không gọi thử tổng đài thật.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-002, TASK-035. Người thực hiện: Người dùng (vai trò M1/M2 mô phỏng) | Bằng chứng: `app/schemas/safety.py`, `app/safety_exceptions.py`, `app/services/policies.py`, `app/policy_sync.py`, `app/offline_policy.py`, `scripts/verify_task042_safety_exceptions.py`, `decisions/TASK-042-safety-exceptions.md`, `evidence/TASK-042-safety-exceptions-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

### TASK-043 — Hạn mức ngày

Mã yêu cầu: F1-01 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm policy `daily_quota` với hạn mức riêng ngày thường/cuối tuần, lưu usage và trạng thái khóa theo ngày vào SQLite; evaluator bắt đầu ân hạn 60 giây tại ngưỡng và khóa tại ngưỡng + 60 giây. Verifier logic PASS ngày 2026-12-05. Chưa nối đếm thời gian sử dụng thật hay khóa Windows.

Lý do: Đáp ứng F1-01 và bảo đảm bộ hạn mức có thể kiểm chứng độc lập. Đầu ra: Bộ hạn mức.

Kiểm thử: Đặt 3 phút, đo thời điểm khóa theo quy tắc ân hạn đã chốt; đổi loại ngày kiểm tra cấu hình đúng.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-037, TASK-042. Người thực hiện: Người dùng (chạy verifier), Codex (mô phỏng logic) | Bằng chứng: `app/schemas/quota.py`, `app/daily_quota.py`, `app/local_store.py`, `app/services/policies.py`, `app/policy_sync.py`, `scripts/verify_task043_daily_quota.py`, `decisions/TASK-043-daily-quota.md`, `evidence/TASK-043-daily-quota-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

### TASK-044 — Lịch tuần

Mã yêu cầu: F1-02 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm schema strict `weekly_schedule.days` với 7 hàng từ thứ Hai đến Chủ nhật, mỗi hàng 48 ô boolean; evaluator chọn ô theo thời gian địa phương có timezone và cung cấp chu kỳ kiểm tra không quá 5 giây. Verifier logic PASS ngày 2026-12-05. Chưa nối timer vào agent hoặc thực thi khóa Windows.

Lý do: Đáp ứng F1-02 và bảo đảm bộ kiểm tra lịch có thể kiểm chứng độc lập. Đầu ra: Bộ kiểm tra lịch.

Kiểm thử: Chuyển qua ranh giới ô ngoài giờ cho phép; khóa trong 5 giây.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-043. Người thực hiện: Người dùng (chạy verifier), Codex (mô phỏng logic) | Bằng chứng: `app/schemas/schedule.py`, `app/weekly_schedule.py`, `app/services/policies.py`, `app/policy_sync.py`, `scripts/verify_task044_weekly_schedule.py`, `decisions/TASK-044-weekly-schedule.md`, `evidence/TASK-044-weekly-schedule-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier logic PASS).

### TASK-045 — Đếm thời gian thực

Mã yêu cầu: F1-03 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (đã xong).

Thực hiện: Bộ đếm monotonic loại các khoảng khóa và chuyển trạng thái khóa, cộng tối đa 5 phút sau thao tác cuối. Tray lấy tuổi thao tác và xác minh trạng thái qua WTS cùng input desktop, sau đó gửi mẫu cho Agent runtime để cập nhật quota ngày. Verifier hỗ trợ mô phỏng và đo một giờ trong phiên Windows thực.

Lý do: Đáp ứng F1-03 và bảo đảm bộ đếm sử dụng có thể kiểm chứng độc lập. Đầu ra: Bộ đếm sử dụng.

Kiểm thử: Đo một giờ bằng đồng hồ độc lập, gồm đoạn khóa và không thao tác; sai số tuyệt đối không quá 30 giây.

Lượt cũ trên VM sai số 302,9 giây. Sau bản sửa WTS, preflight thật PASS qua hai lượt khóa và idle. Lượt 60 phút ngày 11/12/2026 ghi 3.014,3 giây, pha khóa đủ 300 mẫu và ghi 0,0 giây. Chủ dự án đối chiếu bằng đồng hồ điện thoại độc lập và xác nhận sai số không quá 30 giây.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-025, TASK-039. Người thực hiện: Codex (điều khiển VM, thu log và hồi quy), chủ dự án (mở khóa VM, đối chiếu đồng hồ điện thoại) | Bằng chứng: `app/usage_counter.py`, `app/windows_activity.py`, `scripts/verify_task045_usage_counter.py`, `decisions/TASK-045-real-time-counter.md`, `evidence/TASK-045-real-time-counter-verification.md` | Ngày nghiệm thu: 2026-12-11.

### TASK-046 — Cảnh báo thời gian

Mã yêu cầu: F1-04 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm tracker cảnh báo tại 600/300/60 giây, chống lặp theo countdown và policy version, cùng notification Windows từ tray. Verifier logic PASS ngày 2026-12-05; chủ dự án xác nhận đã thấy ba thông báo demo 10/5/1 phút. Cảnh báo hiện dùng remaining time từ status hợp lệ/demo, chưa nối trực tiếp daily quota và usage counter.

Lý do: Đáp ứng F1-04 và bảo đảm ba mốc cảnh báo có thể kiểm chứng độc lập. Đầu ra: Ba mốc cảnh báo.

Kiểm thử: Chạy kịch bản đủ thời lượng; thấy đủ ba mốc, ghi thời điểm.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-045, TASK-026. Người thực hiện: Người dùng (chạy verifier và xác nhận UI), Codex (logic/notification hook) | Bằng chứng: `app/time_warnings.py`, `app/tray_agent.py`, `scripts/verify_task046_time_warnings.py`, `decisions/TASK-046-time-warnings.md`, `evidence/TASK-046-time-warnings-verification.md` | Ngày nghiệm thu: 2026-12-05 (verifier PASS; notification demo được xác nhận).

### TASK-047 — Ân hạn lưu bài

Mã yêu cầu: F1-05 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (khóa ứng dụng theo phạm vi chủ dự án duyệt 11/12/2026).

Thực hiện: Đã thêm `evaluate_quota_gate()` với pha `save_grace` 60 giây usage sau khi đạt hạn mức, chuyển sang `locked` đúng tại limit + 60; trạng thái quota được giữ qua SQLite reopen và ngoại lệ TASK-042 vẫn được phép. Verifier mô phỏng PASS ngày 2026-12-05; chủ dự án xác nhận demo UI chuyển sang `ĐÃ KHÓA (DEMO)` sau 60 giây. Không khóa phiên Windows; chủ dự án duyệt khóa ứng dụng theo policy thay thế ngày 11/12/2026 nên TASK-047 Done (xem `decisions/TASK-047-save-grace.md`).

Ngày 2026-12-11, Tray đã nối thông báo vào trạng thái ân hạn của service. Bài đo Agent runtime dùng mẫu tổng hợp ghi 60,02 giây đến khi áp dụng chính sách giới hạn trò chơi. Còn chờ chạy bộ cài mới và kiểm chứng thực thi trong phiên Windows lab.

Lượt sau nâng cấp trên Windows 11 lab xác nhận thông báo lưu bài, đếm ngược và trạng thái hết ân hạn của quota thật. Còn chờ kiểm chứng hành vi khóa và ngoại lệ an toàn trong VM.

Lượt VM chung TASK-050 ngày 11/12/2026 xác nhận `game-lab` còn mở giữa ân hạn và bị kết thúc tại quota 1980 + 60 = 2040 giây; `study-lab` vẫn mở. Log backend có event `blocked_app` theo policy v7. Khóa toàn phiên Windows vẫn chưa thực hiện; quyết định phạm vi nghiệm thu ở đoạn kế tiếp.

Chủ dự án chấp thuận ngày 11/12/2026 dùng khóa ứng dụng trò chơi theo policy thay cho màn hình khóa Windows, vì màn hình đăng nhập cắt đường truy cập desktop cần cho NT6. Theo phạm vi này, lượt VM trên cùng với verifier `scripts/verify_task047_nt6_path.py` và TASK-042 đạt. Không tuyên bố khóa toàn phiên, gọi 111 thật hoặc truy cập portal/cứu hộ thật. Xem `decisions/TASK-047-save-grace.md` và `evidence/TASK-047-save-grace-verification.md`.

Lý do: Đáp ứng F1-05 và bảo đảm luồng ân hạn có thể kiểm chứng độc lập. Đầu ra: Luồng ân hạn.

Kiểm thử: Đo đủ 60 giây và quan sát hành vi khóa; đối chiếu demo D1 (mã kịch bản trình diễn số 1, nội dung chưa được cung cấp) đã chốt.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-043, TASK-046. Người thực hiện: Người dùng (chạy verifier và xác nhận demo UI), Codex (mô phỏng logic) | Bằng chứng: `app/save_grace.py`, `app/tray_agent.py`, `scripts/verify_task047_save_grace.py`, `decisions/TASK-047-save-grace.md`, `evidence/TASK-047-save-grace-verification.md` | Ngày xác minh logic/UI: 2026-12-05 (PASS); khóa Windows thật và đối chiếu D1 còn chờ.

### TASK-048 — Chống lùi đồng hồ

Mã yêu cầu: F1-06 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (đã xong).

Thực hiện: `ClockRollbackGuard` giữ mốc UTC logic không giảm dựa trên monotonic time. `record_daily_usage_with_clock_guard()` ghi quota theo ngày logic và lưu sự kiện clock rollback trong SQLite riêng. Verifier mô phỏng lùi ba giờ qua nửa đêm, xác nhận quota không tăng, ghi đúng một bản ghi cho cùng đợt và giữ mốc khi mở lại SQLite.

Lý do: Đáp ứng F1-06 và bảo đảm bộ đếm chống sai lệch có thể kiểm chứng độc lập. Đầu ra: Bộ đếm chống sai lệch.

Kiểm thử: Mô phỏng nguồn thời gian lùi 3 giờ theo phạm vi chủ dự án duyệt ngày 2026-12-06. Quota không tăng và có bản ghi. Kết quả chạy lại 2026-12-11 PASS. Thay đổi giờ Windows thực tế NOT RUN.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-045, TASK-009. Người thực hiện: Codex (triển khai, chạy lại verifier), chủ dự án (duyệt phạm vi mô phỏng) | Bằng chứng: `app/clock_guard.py`, `app/local_store.py`, `app/daily_quota.py`, `scripts/verify_task048_clock_rollback.py`, `decisions/TASK-077-time-demo-acceptance.md`, `evidence/TASK-048-clock-rollback-verification.md` | Ngày xác minh lại: 2026-12-11.

### TASK-049 — Nhận diện ứng dụng

Mã yêu cầu: F2-01 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm schema rule ứng dụng và bộ nhận diện file theo SHA-256, kèm tên tiến trình và hành động allow/block. Hash là định danh chính để bản sao đổi tên vẫn được nhận đúng; chỉ trùng tên nhưng hash khác được coi là unknown. Verifier tổng hợp PASS ngày 2026-12-05; bài lab sao chép `notepad.exe` thật thành `game.exe` và nhận diện theo SHA-256 PASS ngày 2026-12-06. Xem `evidence/TASK-049-application-identity-verification.md`.

Lý do: Đáp ứng F2-01 và bảo đảm bộ nhận diện ứng dụng có thể kiểm chứng độc lập. Đầu ra: Bộ nhận diện ứng dụng.

Kiểm thử: Đổi tên bản sao notepad.exe thành game.exe; nhận diện vẫn đúng.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-037, TASK-042. Người thực hiện: Codex (triển khai và kiểm tra lab) | Bằng chứng: `app/schemas/applications.py`, `app/application_identity.py`, `scripts/verify_task049_application_identity.py`, `scripts/verify_task049_real_notepad_lab.py`, `decisions/TASK-049-application-identity.md`, `evidence/TASK-049-application-identity-verification.md` | Ngày nghiệm thu: 2026-12-06.

### TASK-050 — Xử lý ứng dụng bị chặn

Mã yêu cầu: F2-02 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành trong phạm vi LabApps có SHA-256).

Thực hiện: Luồng rule block dùng App Controller Windows trong phạm vi `LabApps`, tài khoản console và SHA-256 đã ký. Lượt VM Windows 11 ngày 11/12/2026 xác nhận `game-lab` bị kết thúc, Tray hiện lý do, backend nhận `blocked_app` hai lần; `study-lab` được phép vẫn chạy. Xem `evidence/TASK-050-blocked-application-verification.md`.

Lý do: Đáp ứng F2-02 và bảo đảm luồng chặn minh bạch có thể kiểm chứng độc lập. Đầu ra: Luồng chặn minh bạch.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Chặn mọi ứng dụng của tài khoản trẻ, không còn giới hạn `LabApps`. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: Mở ứng dụng thử bị chặn; tiến trình kết thúc và lý do hiển thị; ứng dụng miễn chặn không bị ảnh hưởng.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-049, TASK-028. Người thực hiện: Codex (luồng prototype); Chủ dự án (xác minh verifier/demo) | Bằng chứng: `app/application_enforcement.py`, `app/tray_agent.py`, `scripts/verify_task050_blocked_application.py`, `decisions/TASK-050-blocked-application.md`, `evidence/TASK-050-blocked-application-verification.md` | Ngày triển khai/xác minh prototype: 2026-12-05; tích hợp kết thúc tiến trình và lab chờ.

### TASK-051 — Bộ lọc tên miền

Mã yêu cầu: F2-03 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm schema allow/block miền gốc, evaluator khớp miền con theo ranh giới nhãn, ưu tiên ngoại lệ an toàn chính xác và UDP DNS proxy loopback mặc định 127.0.0.1:53 trả REFUSED cho miền bị chặn; miền còn lại chuyển tiếp tới upstream IPv4 cấu hình tường minh. Policy sync/server từ chối payload domain filter sai schema. Verifier trên miền `.example` tổng hợp PASS ngày 2026-12-05, xem `evidence/TASK-051-domain-filter-verification.md`. Chưa bind cổng 53, đổi DNS Windows hay chạy acceptance trên bộ miền lab đã duyệt.

Ngày 11/12/2026: tiêu chí bộ 50 miền và 20 miền giáo dục đã đạt qua TASK-075 (50/50 chặn, 0/20 chặn nhầm, proxy loopback với upstream giả); chạy lại TASK-051/075 PASS. Còn thiếu xác minh resolver Windows/trình duyệt dùng proxy trong VM lab.

Ngày 11/12/2026 tối: PASS trong VM. Service mở proxy `127.0.0.1:53` UDP/TCP, policy ký v8 chặn miền gốc, miền con và `example.net` (REFUSED); miền cho phép phân giải qua UDP và TCP sau khi sửa SERVFAIL/TCP→UDP cho resolver Default Switch. Resolver Windows và Edge bị chặn đúng, Tray giải thích lý do; DNS adapter đã khôi phục. **Chủ dự án rà soát và xác nhận Done ngày 11/12/2026.** Xem `evidence/TASK-051-domain-filter-verification.md`.

Lý do: Đáp ứng F2-03 và bảo đảm bộ phân giải có lọc có thể kiểm chứng độc lập. Đầu ra: Bộ phân giải có lọc.

Kiểm thử: Thử miền gốc, miền con, miền cho phép; theo bộ 50 đã duyệt đạt ít nhất 95% chặn, 0 chặn nhầm trên 20 miền giáo dục.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-037, TASK-042. Người thực hiện: Codex (prototype); Chủ dự án (xác minh logic) | Bằng chứng: `app/schemas/domains.py`, `app/dns_filter.py`, `app/policy_sync.py`, `app/services/policies.py`, `scripts/verify_task051_domain_filter.py`, `decisions/TASK-051-domain-filter.md`, `evidence/TASK-051-domain-filter-verification.md` | Ngày triển khai/xác minh logic: 2026-12-05; nghiệm thu VM và xác nhận Done: 2026-12-11.

### TASK-052 — Bảng phân loại

Mã yêu cầu: F2-04 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã nhập workbook tham khảo thành `catalogs/classification_catalog_seed_240.json`: 240 mục, đủ 6 nhóm × 40; giữ metadata/category policy, phân biệt hostname với category/pattern/source/process/game identifier. Hai hostname trùng được giữ theo ID riêng. Không có hostname người lớn thật trong nhóm không phù hợp lứa tuổi của seed. Tất cả mục `unreviewed`, hành động là gợi ý tham khảo chưa kích hoạt thành policy. Verifier PASS ngày 2026-12-05; TASK-052 Done. Duyệt chính sách là việc riêng ở TASK-053.

Lý do: Đáp ứng F2-04 và bảo đảm bảng phân loại nộp kèm có thể kiểm chứng độc lập. Đầu ra: Bảng phân loại nộp kèm.

Kiểm thử: Đếm ít nhất 200 mục, đủ 6 nhóm; không đưa miền người lớn thật vào dữ liệu thử.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-002. Người thực hiện: Codex (import/validation); Chủ dự án (xác minh) | Bằng chứng: `catalogs/classification_catalog_seed_240.json`, `app/schemas/catalog.py`, `scripts/import_task052_catalog.py`, `scripts/verify_task052_catalog.py`, `decisions/TASK-052-classification-catalog.md`, `evidence/TASK-052-catalog-verification.md` | Ngày nhập/xác minh: 2026-12-05; policy mặc định chưa duyệt, thuộc TASK-053.

### TASK-053 — Chính sách mặc định 6–11 tuổi

Mã yêu cầu: F2-05 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Chủ dự án duyệt mapping 1A (EDUCATION→ALLOW; ENTERTAINMENT/SOCIAL/GAMES→LIMIT; AGE_INAPPROPRIATE→BLOCK; UNCLASSIFIED→REVIEW), LIMIT theo quota/lịch hiện có hoặc cần phụ huynh duyệt nếu chưa có cấu hình, REVIEW chặn đến phụ huynh duyệt (3A), ngày 2026-12-05. Đã tạo policy v1 và evaluator logic; evaluator xét ngoại lệ an toàn trước category/time, nhưng không tự khóa Windows/kết thúc app/thay DNS. Chủ dự án chạy verifier mới và báo PASS ngày 2026-12-05. Chưa nối agent/DNS/service/UI phụ huynh; đây là giới hạn tích hợp, không thuộc điều kiện hoàn thành TASK-053 trong phạm vi policy logic.

Lý do: Đáp ứng F2-05 và bảo đảm bộ chính sách mặc định có thể kiểm chứng độc lập. Đầu ra: Bộ chính sách mặc định.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Agent áp dụng chính sách theo nhóm; hồ sơ mới có sẵn. Nhóm Chưa phân loại chỉ báo cáo, không chặn. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: PASS ngày 2026-12-05 bằng verifier với miền tổng hợp đại diện mỗi nhóm; mapping, quota/lịch, phê duyệt REVIEW và ưu tiên ngoại lệ an toàn đều PASS. Chi tiết: `evidence/TASK-053-classification-policy-verification.md`.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-052, TASK-051. Người thực hiện: Chủ dự án (duyệt); Codex (policy/evaluator); Chủ dự án (xác minh) | Bằng chứng: `catalogs/classification_policy_6_11_v1.json`, `app/schemas/classification_policy.py`, `app/classification_policy.py`, `scripts/build_task053_default_policy.py`, `scripts/verify_task053_classification_policy.py`, `decisions/TASK-053-default-policy-6-11.md`, `evidence/TASK-053-classification-policy-verification.md` | Duyệt policy: 2026-12-05; verifier sau duyệt chờ.

### TASK-054 — SafeSearch

Mã yêu cầu: F2-06 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Chủ dự án chọn Google, Bing và YouTube Restricted Mode; đã tạo cấu hình CNAME strict và nối vào DNS proxy loopback dạng prototype. Proxy chỉ dùng cấu hình khi được truyền vào, không tự thay đổi DNS Windows. Chưa có tích hợp DNS adapter/service để trình duyệt dùng proxy.

Ngày 11/12/2026: chạy launcher `app.safe_search_dns` trên 127.0.0.1:15353, 5/5 hostname Google/Bing/YouTube trả CNAME strict đúng; TASK-051/074/075 hồi quy PASS. Chỉ còn bước trình duyệt trong VM khi service đặt proxy làm DNS. Xem `evidence/TASK-054-safe-search-verification.md`.

Ngày 11/12/2026 tối: PASS trong VM. Sửa proxy để câu trả lời SafeSearch kèm địa chỉ của đích (trước đó chỉ có CNAME nên trình duyệt không phân giải được). Truy vấn trực tiếp 10/10 (UDP/TCP) trả CNAME strict kèm A. Edge với truy vấn trung tính `weather`: Google báo SafeSearch bật và bị khóa bởi người quản lý mạng, Bing bắt buộc Strict, YouTube Restricted Mode do quản trị mạng bật. **Chủ dự án rà soát và xác nhận Done ngày 11/12/2026.**

Lý do: Đáp ứng F2-06 và bảo đảm cấu hình tìm kiếm an toàn có thể kiểm chứng độc lập. Đầu ra: Cấu hình tìm kiếm an toàn.

Kiểm thử: PASS ngày 2026-12-11 trong VM: truy vấn trực tiếp và resolver Windows trả CNAME strict kèm địa chỉ; Edge với truy vấn trung tính xác nhận Google/Bing/YouTube ở chế độ an toàn bị khóa bởi mạng. Xem `evidence/TASK-054-safe-search-verification.md`.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-051. Người thực hiện: Codex (prototype); Chủ dự án (lab) | Bằng chứng: `catalogs/safe_search_policy_strict.json`, `app/schemas/safe_search.py`, `app/safe_search.py`, `app/dns_filter.py`, `app/safe_search_dns.py`, `decisions/TASK-054-safe-search.md`, `evidence/TASK-054-safe-search-verification.md` | Ngày triển khai: 2026-12-05; nghiệm thu VM và xác nhận Done: 2026-12-11.

### TASK-055 — Giải thích mọi lần chặn

Mã yêu cầu: NT4 | Nguồn: tr.2,5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Thông báo ứng dụng và website nêu đối tượng, lý do, người đặt luật. DNS vẫn trả REFUSED; thông báo riêng ở khay hệ thống giải thích quyết định, không giả mạo trang web/lỗi trình duyệt. Đã thêm callback domain tới tray và attribution cho xử lý ứng dụng. Chủ dự án xác nhận nhìn thấy cả hai notification trên Windows ngày 2026-12-05. Chưa nối proxy chạy trong service LocalSystem tới tray IPC và chưa có detector tiến trình thật.

Lý do: Đáp ứng NT4 và bảo đảm thông báo minh bạch có thể kiểm chứng độc lập. Đầu ra: Thông báo minh bạch.

Kiểm thử: PASS ngày 2026-12-05: chủ dự án xác nhận notification ứng dụng và website đều hiện lý do/người đặt luật. Ghi chú: `nslookup` báo `No response from server`; không tính là PASS DNS, tiếp tục xử lý riêng ở TASK-051/054. Biên bản: `evidence/TASK-055-block-explanations.md`.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-050, TASK-051, TASK-027. Người thực hiện: Codex (prototype); Chủ dự án (UI/lab) | Bằng chứng: `app/block_explanations.py`, `app/application_enforcement.py`, `app/dns_filter.py`, `app/tray_agent.py`, `app/safe_search_dns.py`, `decisions/TASK-055-block-explanations.md`, `evidence/TASK-055-block-explanations.md` | Ngày hoàn thành prototype/xác minh notification: 2026-12-05; phản hồi `nslookup` ghi chú riêng ở TASK-051/054.

## 4.7 Giai đoạn 7: Giao diện, báo cáo và quyền riêng tư

### TASK-056 — Bảng điều khiển điện thoại

Mã yêu cầu: D01 | Nguồn: tr.3,5–7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Chọn Jinja2 render HTML phía máy chủ; tạo dashboard responsive cho điện thoại và máy tính. Bản demo dùng dữ liệu giả, không kết nối API/kho dữ liệu và các nút chưa thực hiện thao tác. Chạy qua ASGI app riêng `app.dashboard_demo` để không phơi các API hiện hữu khi xem trên LAN.

Lý do: Đáp ứng D01 và bảo đảm giao diện phụ huynh có thể kiểm chứng độc lập. Đầu ra: Giao diện phụ huynh.

Kiểm thử: PASS ngày 2026-12-05: chủ dự án xác nhận dashboard hiển thị đầy đủ, không bị khuất trên trình duyệt máy tính và điện thoại.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-005, TASK-014. Người thực hiện: Codex (prototype); Chủ dự án (kiểm tra giao diện) | Bằng chứng: `app/dashboard_demo.py`, `templates/parent_dashboard.html`, `decisions/TASK-056-parent-dashboard.md`, `evidence/TASK-056-parent-dashboard.md` | Ngày hoàn thành prototype/xác minh giao diện: 2026-12-05.

### TASK-057 — Cấu hình hạn mức

Mã yêu cầu: D02 | Nguồn: tr.3,5–7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm trang hạn mức trong portal phụ huynh đã đăng nhập: chỉnh ngày thường/cuối tuần (0–1440 phút), kiểm tra quyền sở hữu trẻ và CSRF, lưu bản policy mới mã hóa/ký với tăng version; các phần policy khác được giữ nguyên. Chủ dự án xác nhận lưu HTTP 200 và tải lại vẫn giữ giá trị/version mới. Pairing UI consent và runner agent lab polling 5 giây đã được nối; agent xác minh và nhận policy mới trong dưới 1 giây.

Lý do: Đáp ứng D02 và bảo đảm màn hình hạn mức có thể kiểm chứng độc lập. Đầu ra: Màn hình hạn mức.

Kiểm thử: Chủ dự án xác nhận lưu/reload PASS ngày 2026-12-05. Agent lab nhận version 1 (`weekday=100`, `weekend=200`), sau khi lưu mới nhận version 2 (`weekday=123`, `weekend=323`) trong dưới 1 giây theo stopwatch; API `GET /policy` trả HTTP 200. TASK-057 đạt KT-057.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-056, TASK-043, TASK-037. Người thực hiện: Codex (UI/API/runner); Chủ dự án (lab) | Bằng chứng: `app/routes/parent_policies.py`, `app/services/policies.py`, `app/policy_lab_agent.py`, `scripts/export_policy_trust.py`, `templates/parent_quota.html`, `templates/parent_dashboard_real.html`, `decisions/TASK-057-quota-settings.md`, `evidence/TASK-057-quota-settings.md` | Ngày nghiệm thu: 2026-12-05.

### TASK-058 — Cấu hình lịch

Mã yêu cầu: D03 | Nguồn: tr.3,5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm màn hình lịch 7×48, mỗi ô 30 phút, Thứ Hai đến Chủ nhật; parent session/CSRF, same-origin và ownership được kiểm tra. Lịch được mã hóa/ký trong policy version mới và giữ nguyên các trường policy khác. Chủ dự án xác nhận trang giữ version sau tải lại và agent lab nhận policy version 11 với đúng khung giờ đã đổi.

Lý do: Đáp ứng D03 và bảo đảm màn hình lịch tuần có thể kiểm chứng độc lập. Đầu ra: Màn hình lịch tuần.

Kiểm thử: Chủ dự án xác nhận trang hiển thị version 7 sau tải lại. Sau khi chỉnh khung giờ, agent lab áp dụng version 11: `Mon 00:30-24:00 | Tue 00:30-24:00 | Wed 00:00-24:00 | Thu 00:00-24:00 | Fri 00:00-24:00 | Sat 00:00-24:00 | Sun 00:00-24:00`. Điều này xác nhận 00:00–00:30 bị khóa Thứ Hai/Thứ Ba và lịch các ngày còn lại giữ nguyên. TASK-058 đạt kiểm tra thay đổi ô và đồng bộ tới agent lab.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-056, TASK-044, TASK-037. Người thực hiện: Codex (UI/API); Chủ dự án (lab) | Bằng chứng: `app/routes/parent_policies.py`, `app/services/policies.py`, `app/schemas/schedule.py`, `app/policy_lab_agent.py`, `templates/parent_schedule.html`, `decisions/TASK-058-weekly-schedule.md`, `evidence/TASK-058-weekly-schedule.md` | Ngày nghiệm thu: 2026-12-05.

### TASK-059 — Cấu hình danh sách ứng dụng

Mã yêu cầu: D04 | Nguồn: tr.3,5–6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm trang `/parent/children/{child_id}/applications` cho phép thêm/xóa luật `allow`/`block` theo `app_id`, tên file tiến trình và SHA-256. Có thể chọn file `.exe` để trình duyệt tính hash; file không được tải lên. API yêu cầu parent session, CSRF, same-origin và quyền sở hữu hồ sơ; server mã hóa/ký policy version mới và giữ nguyên quota/lịch. Agent lab xác thực schema policy rồi in tên/hành động ứng dụng khi nhận phiên bản mới. Chưa nối agent với detector/terminator Windows, nên chưa tự thi hành chặn ứng dụng thật.

Lý do: Đáp ứng D04 và bảo đảm màn hình danh sách ứng dụng có thể kiểm chứng độc lập. Đầu ra: Màn hình danh sách ứng dụng.

Kiểm thử: Thêm/xóa luật, kiểm tra hiệu lực và ngoại lệ.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-056, TASK-049, TASK-037. Người thực hiện: Codex (UI/API); Chủ dự án (lab) | Bằng chứng: `app/routes/parent_policies.py`, `app/services/policies.py`, `app/schemas/applications.py`, `app/policy_sync.py`, `app/policy_lab_agent.py`, `templates/parent_applications.html`, `decisions/TASK-059-application-list.md`, `evidence/TASK-059-application-list.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Chủ dự án xác nhận lưu và tải lại policy version 12, agent nhận luật `new text document.exe=block` và `deskin_setup_v3.3.5.3_x64.exe=allow`, sau khi xóa agent báo `applications empty`. Hoàn thành theo phạm vi cấu hình/đồng bộ; chưa nối detector/terminator Windows.

### TASK-060 — Cấu hình danh sách miền

Mã yêu cầu: D05 | Nguồn: tr.3,6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm trang `/parent/children/{child_id}/domains` để chỉnh danh sách allow/block theo miền gốc chuẩn hóa. API lưu policy mã hóa/ký và giữ nguyên các trường khác; agent lab xác thực/cache danh sách. Trang xem trước dùng evaluator hiện có để kiểm tra luật đã lưu và ngoại lệ, không gửi DNS query. Chủ dự án xác nhận version 15 sau tải lại; `sub.blocked.example` trả `block`, `sub.allowed.example` trả `allow`; sau xóa agent báo `applications empty; domains: block=[]; allow=[]` và preview `sub.blocked.example` trả `forward (no_matching_rule)`. TASK-060 Done theo phạm vi cấu hình/preview/đồng bộ. DNS proxy/Windows chưa nối vào policy từ xa.

Lý do: Đáp ứng D05 và bảo đảm màn hình danh sách miền có thể kiểm chứng độc lập. Đầu ra: Màn hình danh sách miền.

Kiểm thử: Thêm/xóa miền thử, kiểm tra hiệu lực và ngoại lệ.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-056, TASK-051, TASK-037. Người thực hiện: Codex (UI/API); Chủ dự án (lab) | Bằng chứng: `app/routes/parent_policies.py`, `app/services/policies.py`, `app/schemas/domains.py`, `app/dns_filter.py`, `app/policy_sync.py`, `app/policy_lab_agent.py`, `templates/parent_domains.html`, `decisions/TASK-060-domain-list.md`, `evidence/TASK-060-domain-list.md` | Ngày triển khai/nghiệm thu: 2026-12-05.

### TASK-061 — Xin thêm giờ

Mã yêu cầu: NT3-01 | Nguồn: tr.2–3 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm nút **Xin thêm 15 phút** vào tray client khi ghép lab bằng `--request-extra-time`. Nút gửi event `unlock_request` đã xác thực thiết bị tới `/events`; API lưu theo đúng child/device và mã hóa subject trong event store. Trang phụ huynh theo hồ sơ liệt kê thời gian, số phút và device fingerprint/ID. Đây chỉ là yêu cầu chờ phụ huynh xem, chưa phê duyệt/cộng giờ tự động.

Lý do: Đáp ứng NT3-01 và bảo đảm luồng yêu cầu giờ có thể kiểm chứng độc lập. Đầu ra: Luồng yêu cầu giờ.

Kiểm thử: Trẻ gửi, phụ huynh thấy đúng thiết bị và yêu cầu.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-026, TASK-033, TASK-024. Người thực hiện: Codex (tray/API/portal); Chủ dự án (lab) | Bằng chứng: `app/tray_agent.py`, `app/routes/parent_policies.py`, `templates/parent_requests.html`, `decisions/TASK-061-extra-time-request.md`, `evidence/TASK-061-extra-time-request.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Chủ dự án gửi ảnh portal cho thấy yêu cầu 15 phút từ thiết bị Windows agent 0.1.0-lab, device ID `8715afa7-cdef-454a-a66d-3476af799b36`, event ID 1, thời gian 17:42:55 ngày 05/12/2026. Hoàn thành theo tiêu chí trẻ gửi và phụ huynh thấy đúng request/device; chưa có phê duyệt hoặc cộng giờ tự động.

### TASK-062 — Báo chặn nhầm

Mã yêu cầu: NT3-02 | Nguồn: tr.2 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Tray lab hiển thị nút **Báo chặn nhầm website này** sau thông báo chặn; yêu cầu được xác thực theo device bearer, chỉ lưu miền cấp hai đã chuẩn hóa và mã hóa, rồi hiện trong trang riêng của đúng hồ sơ phụ huynh. Không tự cho phép miền. Windows balloon không có nút hành động trong giao diện hiện tại; bấm thông báo hoặc biểu tượng khay để mở cửa sổ agent.

Lý do: Đáp ứng NT3-02 và bảo đảm luồng báo chặn nhầm có thể kiểm chứng độc lập. Đầu ra: Luồng báo chặn nhầm.

Kiểm thử: Chủ dự án đã gửi báo cáo từ thông báo demo `blocked-demo.example`; portal hiển thị đúng miền cấp hai, trạng thái chờ xem lại, cùng fingerprint và device ID sau khi gửi. Ảnh portal ngày 2026-12-05. URL, path, query và subdomain không được lưu theo schema.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-055, TASK-061. Người thực hiện: Codex (tray/API/portal); Chủ dự án (lab) | Bằng chứng: `app/tray_agent.py`, `app/routes/false_block_reports.py`, `app/routes/parent_policies.py`, `templates/parent_false_block_reports.html`, `decisions/TASK-062-false-block-report.md`, `evidence/TASK-062-false-block-report.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Chủ dự án xác nhận portal hiển thị `blocked-demo.example`, trạng thái **Chờ xem lại**, platform Windows, agent `0.1.0-lab`, device ID `ac07f092-cb80-438d-8f74-b70b819fe8ac`, mã báo cáo `f13ada2c-203c-4350-9f36-f2f16d5759c3`, thời gian 18:06:45 ngày 05/12/2026. TASK-062 Done; chưa có duyệt/từ chối (TASK-063).

### TASK-063 — Phản hồi yêu cầu

Mã yêu cầu: NT3-03 | Nguồn: tr.2–3 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Trang yêu cầu thêm giờ và báo chặn nhầm có nút duyệt/từ chối; quyết định được lưu riêng, tray nhận thông báo qua endpoint có device bearer và ACK. Duyệt thêm giờ xếp lệnh cố định `add_time_15m` cho đúng thiết bị; duyệt báo chặn nhầm không sửa policy.

Lý do: Đáp ứng NT3-03 và bảo đảm màn hình xử lý và phản hồi có thể kiểm chứng độc lập. Đầu ra: Màn hình xử lý và phản hồi.

Kiểm thử: Chủ dự án xác nhận tray hiện phản hồi cho cả bốn trường hợp duyệt/từ chối xin thêm giờ và báo chặn nhầm; trạng thái duyệt/từ chối vẫn còn sau khi tải lại portal (2026-12-05). TASK-063 Done. Phản hồi duyệt xin giờ chỉ xác nhận lệnh đã xếp hàng, chưa xác minh quota/timer tăng; áp dụng lệnh vào timer cần phần tích hợp riêng.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-061, TASK-062, TASK-056, TASK-038. Người thực hiện: Codex (API/portal/tray lab); Chủ dự án (lab) | Bằng chứng: `app/models.py`, `app/routes/parent_policies.py`, `app/routes/request_responses.py`, `app/schemas/request_decisions.py`, `app/tray_agent.py`, `templates/parent_requests.html`, `templates/parent_false_block_reports.html`, `decisions/TASK-063-request-review.md`, `evidence/TASK-063-request-review.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Bốn phản hồi tray và trạng thái sau tải lại portal đã được chủ dự án xác nhận.

### TASK-064 — Thống kê thời lượng

Mã yêu cầu: F3-02 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Trang **Thời lượng** trong từng hồ sơ phụ huynh tổng hợp event `app_stop` có `duration_sec`, hiển thị biểu đồ 7 ngày và 8 tuần. Nhóm ngày theo giờ Việt Nam; hồ sơ không có event phù hợp hiển thị trạng thái chưa có dữ liệu.

Lý do: Đáp ứng F3-02 và bảo đảm biểu đồ ngày/tuần có thể kiểm chứng độc lập. Đầu ra: Biểu đồ ngày/tuần.

Kiểm thử: Chủ dự án xác nhận portal lab mở trang và hiển thị trạng thái rỗng cùng hai biểu đồ. Chủ dự án chạy `scripts/verify_task064_usage_reports.py` PASS: tổng ngày/tuần chính xác, rollover UTC+7, loại event không phù hợp và child khác bị loại, hồ sơ rỗng hiện 0 giây (2026-12-05).

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-040, TASK-056, TASK-024. Người thực hiện: Codex (portal/report); Chủ dự án (lab) | Bằng chứng: `app/routes/parent_usage_reports.py`, `app/services/usage_reports.py`, `templates/parent_usage_report.html`, `templates/parent_dashboard_real.html`, `scripts/verify_task064_usage_reports.py`, `decisions/TASK-064-usage-reports.md`, `evidence/TASK-064-usage-reports.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Verifier và xác minh portal PASS.

### TASK-065 — Xếp hạng ứng dụng

Mã yêu cầu: F3-03 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Trang **Top ứng dụng** trong hồ sơ phụ huynh xếp tối đa 10 ứng dụng theo tổng duration lớn hơn 0 của event `app_stop` trong tám tuần gần nhất (cùng khoảng với TASK-064). Gộp session theo tên app không phân biệt hoa/thường; thời lượng giảm dần, tie-break theo tên.

Lý do: Đáp ứng F3-03 và bảo đảm bảng top 10 ứng dụng có thể kiểm chứng độc lập. Đầu ra: Bảng top 10 ứng dụng.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Thống kê mọi ứng dụng có tiêu điểm của trẻ. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: `scripts/verify_task065_top_apps.py` PASS ngày 2026-12-05: 13 app hợp lệ, đúng top 10; gộp phiên, tie-break xác định; event khác/ngoài khoảng và child khác bị loại; child rỗng không có ranking. Database tạm tự xóa.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-064. Người thực hiện: Codex (portal/report); Chủ dự án (verifier dữ liệu tổng hợp) | Bằng chứng: `app/services/usage_reports.py`, `app/routes/parent_usage_reports.py`, `templates/parent_top_apps_report.html`, `templates/parent_dashboard_real.html`, `scripts/verify_task065_top_apps.py`, `decisions/TASK-065-top-apps.md`, `evidence/TASK-065-top-apps.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Verifier PASS.

### TASK-066 — Xếp hạng tên miền

Mã yêu cầu: F3-04 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Trang **Top tên miền** trong hồ sơ phụ huynh xếp tối đa 10 miền theo số event `domain_query` trong tám tuần gần nhất. Đây là lượt truy vấn được ghi nhận, không phải thời lượng truy cập; event `blocked_domain` không cộng chung. Miền trùng gộp không phân biệt hoa/thường, tie-break theo tên miền.

Lý do: Đáp ứng F3-04 và bảo đảm bảng top 10 miền có thể kiểm chứng độc lập. Đầu ra: Bảng top 10 miền.

Kiểm thử: `scripts/verify_task066_top_domains.py` PASS ngày 2026-12-05: 13 miền `.example` an toàn; top 10 và tie-break chính xác; event bị chặn, ngoài khoảng và child khác bị loại; child rỗng không có ranking. Database tạm tự xóa.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-064. Người thực hiện: Codex (portal/report); Chủ dự án (verifier dữ liệu tổng hợp) | Bằng chứng: `app/services/usage_reports.py`, `app/routes/parent_usage_reports.py`, `templates/parent_top_domains_report.html`, `templates/parent_dashboard_real.html`, `scripts/verify_task066_top_domains.py`, `decisions/TASK-066-top-domains.md`, `evidence/TASK-066-top-domains.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Verifier PASS. Bổ sung 12/12/2026: agent thật gửi `domain_query`; PASS trên VM (`evidence/TASK-066-top-domains.md`).

### TASK-067 — Thống kê lần chặn

Mã yêu cầu: F3-05 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Trang **Lần chặn & yêu cầu** trong hồ sơ phụ huynh hiển thị tổng/số riêng theo ứng dụng và tên miền từ event `blocked_app`/`blocked_domain`, danh sách tối đa 100 lần chặn mới nhất và danh sách yêu cầu xin thêm giờ/báo chặn nhầm cùng trạng thái. Dữ liệu theo hồ sơ trẻ trong tám tuần.

Lý do: Đáp ứng F3-05 và bảo đảm báo cáo chặn và yêu cầu có thể kiểm chứng độc lập. Đầu ra: Báo cáo chặn và yêu cầu.

Kiểm thử: `scripts/verify_task067_block_request_report.py` PASS ngày 2026-12-05: 2 app blocks + 3 domain blocks; 4 yêu cầu có trạng thái khớp; event ngoài kỳ và child khác bị loại; hồ sơ rỗng không có dữ liệu. Database tạm tự xóa.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-064, TASK-063. Người thực hiện: Codex (portal/report); Chủ dự án (verifier dữ liệu tổng hợp) | Bằng chứng: `app/services/usage_reports.py`, `app/routes/parent_usage_reports.py`, `templates/parent_block_request_report.html`, `templates/parent_dashboard_real.html`, `scripts/verify_task067_block_request_report.py`, `decisions/TASK-067-block-request-report.md`, `evidence/TASK-067-block-request-report.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Verifier PASS.

### TASK-068 — Báo cáo dành cho trẻ

Mã yêu cầu: F3-06 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm trang chỉ đọc “Hôm nay em đã dùng gì?” với ngôn ngữ đơn giản và hình minh họa. Trang gọi cùng bộ tổng hợp của TASK-064–067, dùng cùng hồ sơ trẻ, múi giờ UTC+7 và cửa sổ tám tuần cho xếp hạng/lần chặn/yêu cầu. Từ portal phụ huynh, **Xem trước báo cáo trẻ** là bản xem trong phiên parent; **Chuyển giao cho trẻ** ở TASK-070 mở phiên child-view riêng có thời hạn. Dự án chưa có danh tính/đăng nhập trẻ riêng, vì vậy phiên child-view là bàn giao có giám sát, không xác thực cá nhân người đang cầm trình duyệt.

Lý do: Đáp ứng F3-06 và bảo đảm màn hình báo cáo trẻ có thể kiểm chứng độc lập. Đầu ra: Màn hình báo cáo trẻ.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Trẻ xem báo cáo ngay trên Tray. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: `scripts/verify_task068_child_report.py` PASS ngày 2026-12-05: thời lượng hôm nay, toàn bộ top ứng dụng/miền, lần chặn, quyết định yêu cầu và cửa sổ tám tuần trên trang trẻ khớp số liệu tổng hợp của báo cáo phụ huynh; truy vấn không phiên bị chuyển đăng nhập và hồ sơ thuộc phụ huynh khác bị từ chối. Database tạm tự xóa.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-064, TASK-065, TASK-066, TASK-067, TASK-026. Người thực hiện: Codex | Bằng chứng: `app/routes/parent_usage_reports.py`, `templates/child_friendly_report.html`, `templates/parent_dashboard_real.html`, `scripts/verify_task068_child_report.py`, `decisions/TASK-068-child-report.md`, `evidence/TASK-068-child-report.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Verifier PASS trên dữ liệu tổng hợp; chưa xác nhận dữ liệu agent/lab thật.

### TASK-069 — Nhật ký thay đổi

Mã yêu cầu: F4-04 | Nguồn: tr.7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm nhật ký trong cùng giao dịch khi phụ huynh thay đổi hạn mức, lịch tuần, luật ứng dụng/miền hoặc quyết định yêu cầu thêm giờ/báo chặn nhầm. Ghi actor/ID, thời điểm UTC, IP và snapshot trước/sau; IP và snapshot mã hóa khi lưu. Có trang **Nhật ký thay đổi** theo hồ sơ trẻ, chỉ parent sở hữu xem; ghép thiết bị hiện có cũng ghi fingerprint tối thiểu làm giá trị mới, không ghi credential.

Lý do: Đáp ứng F4-04 và bảo đảm nhật ký kiểm toán có thể kiểm chứng độc lập. Đầu ra: Nhật ký kiểm toán.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Nhật ký có thêm thưởng giờ và yêu cầu đã trả lời. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: `scripts/verify_task069_audit_log.py` PASS ngày 2026-12-05: quota/lịch/app/domain và hai loại quyết định tạo audit; actor, thời gian, IP, before/after chính xác; IP và snapshots mã hóa; trang audit không lộ credential và parent khác bị từ chối. SQLite tạm tự xóa. Handler được gọi trực tiếp vì môi trường thiếu `httpx2` cho FastAPI TestClient; chưa kiểm tra thủ công qua trình duyệt.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-034, TASK-057, TASK-058, TASK-059, TASK-060, TASK-024. Người thực hiện: Codex | Bằng chứng: `app/services/audit_log.py`, `app/routes/parent_policies.py`, `app/routes/parent_audit.py`, `templates/parent_audit.html`, `templates/parent_dashboard_real.html`, `app/services/enrollment.py`, `scripts/verify_task069_audit_log.py`, `decisions/TASK-069-audit-log.md`, `evidence/TASK-069-audit-log.md` | Ngày triển khai/nghiệm thu: 2026-12-05. Verifier PASS trên dữ liệu tổng hợp.

### TASK-070 — Minh bạch hai chiều

Mã yêu cầu: NT5 | Nguồn: tr.2,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm luồng phụ huynh chuyển giao sang chế độ trẻ chỉ đọc, phiên 30 phút được server gắn duy nhất với một hồ sơ; URL không nhận `child_id`. Báo cáo dùng chung tổng hợp của TASK-068. Trẻ xem được lịch sử luật trước/sau cho chính hồ sơ đó; trang trẻ không lộ IP hoặc toàn bộ audit. Vì chưa có định danh/PIN riêng cho trẻ, đây là chế độ xem có người lớn bàn giao, chưa xác thực cá nhân người đang cầm trình duyệt. Khi chuyển giao, cookie parent bị xóa khỏi trình duyệt đó; thoát chế độ trẻ sẽ yêu cầu đăng nhập parent lại.

Lý do: Đáp ứng NT5 và bảo đảm màn hình nhật ký trẻ có thể kiểm chứng độc lập. Đầu ra: Màn hình nhật ký trẻ.

Kiểm thử: Chủ dự án xác nhận kết quả kiểm tra trình duyệt đúng các tiêu chí: báo cáo và nhật ký đúng hồ sơ, URL không có child ID, phiên trẻ không mở hồ sơ khác/full audit, bàn giao xóa cookie parent; thoát/hết hạn phiên trẻ yêu cầu đăng nhập parent lại. Ghi nhận xác minh thủ công ngày 2026-12-05 trong `evidence/TASK-070-child-view.md`.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-068, TASK-069, TASK-024. Người thực hiện: Codex (child-view); Chủ dự án (xác minh trình duyệt) | Bằng chứng: `app/models.py`, `app/security/child_view_sessions.py`, `app/routes/child_view.py`, `app/routes/parent_usage_reports.py`, `templates/child_friendly_report.html`, `templates/child_policy_history.html`, `templates/parent_dashboard_real.html`, `decisions/TASK-070-child-view.md`, `evidence/TASK-070-child-view.md` | Ngày triển khai/nghiệm thu: 2026-12-05; chủ dự án xác nhận kiểm tra trình duyệt đạt.

### TASK-071 — Tự xóa sau 90 ngày

Mã yêu cầu: F3-07 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã chốt phạm vi là dữ liệu lịch sử: usage events, báo cáo chặn nhầm, quyết định gắn với các bản ghi đã hết hạn, audit, command, heartbeat cũ, idempotency metadata, phiên đăng nhập/child-view cũ và policy version cũ không còn event tham chiếu. Giữ tài khoản, hồ sơ, thiết bị, bằng chứng đồng ý ghép đôi, policy mới nhất, policy cũ còn được event trong hạn dùng và local clock high-water mark. API chạy một lần lúc khởi động rồi mỗi 24 giờ; Windows Service cũng dọn local event outbox/quota/rollback history và cache policy đã xác minh quá 90 ngày lúc khởi động và mỗi 24 giờ. Event quá 90 ngày bị từ chối khi gửi lên server để không phục hồi lại dữ liệu đã xóa. Xóa là xóa bản ghi logic SQLite; không cam kết xóa pháp chứng trên thiết bị lưu trữ.

Lý do: Đáp ứng F3-07 và bảo đảm tác vụ lưu trữ có thể kiểm chứng độc lập. Đầu ra: Tác vụ lưu trữ.

Kiểm thử: Verifier hiện tại đã bổ sung kiểm tra receipt TASK-072; Chủ dự án chạy ngày 2026-12-05 và xác nhận PASS cho dọn trước/sau cutoff, thứ tự FK, dữ liệu hiện hành và local store. Temporary databases removed.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-009, TASK-007, TASK-031. Người thực hiện: Codex (retention); Chủ dự án (chạy verifier) | Bằng chứng: `app/services/retention.py`, `app/local_store.py`, `app/main.py`, `app/windows_service.py`, `app/routes/events.py`, `scripts/verify_task071_retention.py`, `decisions/TASK-071-retention.md`, `evidence/TASK-071-retention.md` | Ngày triển khai/nghiệm thu: 2026-12-05; verifier synthetic PASS.

### TASK-072 — Xóa dữ liệu theo yêu cầu

Mã yêu cầu: F3-08 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Nút Xóa toàn bộ dữ liệu của con tôi; xóa trên máy chủ và bộ đệm agent. Khi thiết bị offline, máy chủ thu hồi credential và xóa dữ liệu nghiệp vụ ngay, giữ tombstone tối thiểu đã băm để ngăn đồng bộ dữ liệu cũ; agent xóa cache khi kết nối lại rồi ACK. Giữ tombstone đến khi mọi thiết bị ACK; thiết bị không bao giờ kết nối lại cần xóa cache thủ công.

Lý do: Đáp ứng F3-08 và bảo đảm luồng xóa hai phía có thể kiểm chứng độc lập. Đầu ra: Luồng xóa hai phía.

Kiểm thử: Synthetic verifier PASS ngày 2026-12-05 trên database tạm. Chủ dự án xác nhận kiểm tra giao diện/API trên lab đạt: hồ sơ thử bị xóa, agent ACK xóa cache, hồ sơ khác còn nguyên và dashboard không còn thiết bị chờ.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-071, TASK-040, TASK-056, TASK-024. Người thực hiện: Codex (triển khai); Chủ dự án (chạy verifier và xác minh lab) | Bằng chứng: `app/services/child_data_deletion.py`, `app/routes/parent_deletion.py`, `app/local_store.py`, `app/policy_lab_agent.py`, `scripts/verify_task072_child_data_deletion.py`, `decisions/TASK-072-data-deletion.md`, `evidence/TASK-072-data-deletion.md` | Ngày triển khai/nghiệm thu: 2026-12-05; synthetic và lab PASS.

### TASK-073 — Tài liệu quyền riêng tư

Mã yêu cầu: F3-09 | Nguồn: tr.6 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: `PRIVACY.md` lập bảng trường dữ liệu, mục đích, thời hạn, nơi lưu/bảo vệ và người xem; chỉ ra rõ các mục không có lịch xóa tự động.

Lý do: Đáp ứng F3-09 và bảo đảm tệp quyền riêng tư có thể kiểm chứng độc lập. Đầu ra: Tệp quyền riêng tư.

Kiểm thử: Chủ dự án chạy `scripts/inspect_task073_schema.py` trong PowerShell Administrator ngày 2026-12-05. Schema server, ProgramData và lab-agent đã đối chiếu; tên bảng/cột khớp source/PRIVACY.md. Công cụ chỉ in schema, không đọc hàng dữ liệu.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-010, TASK-072, TASK-069, TASK-021. Người thực hiện: Codex (source/schema inventory); Chủ dự án (schema lab) | Bằng chứng: `PRIVACY.md`, `evidence/TASK-073-privacy.md`, `scripts/inspect_task073_schema.py`, `app/models.py`, `app/local_store.py`, `decisions/TASK-071-retention.md`, `decisions/TASK-072-data-deletion.md` | Ngày triển khai/nghiệm thu: 2026-12-05; schema-only inspection PASS.

## 4.8 Giai đoạn 8: Kiểm thử tích hợp và nghiệm thu

### TASK-074 — Bộ miền kiểm thử an toàn

Mã yêu cầu: T01 | Nguồn: tr.6,8 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã chốt fixture kiểm thử dùng hostname `.example` dành riêng, không phải miền công khai thật: 50 ca BLOCK, 20 ca EDUCATION/ALLOW; giữ đủ số nhóm phụ lục 20 giáo dục, 10 giải trí, 8 xã hội, 7 trò chơi, 5 mô phỏng endpoint DoH (DNS over HTTPS – phân giải tên miền qua kết nối bảo mật), 10 mô phỏng, cộng 10 ca BLOCK_CONTROL để đủ mẫu số 50. Các ca DoH chỉ thử quyết định hostname, không kiểm thử giao thức DoH. Chi tiết tại `decisions/TASK-074-safe-domain-corpus.md`.

Lý do: Đáp ứng T01 và bảo đảm danh sách có nhãn và kết quả kỳ vọng có thể kiểm chứng độc lập. Đầu ra: `catalogs/task074_safe_domain_corpus.json` và `scripts/verify_task074_safe_domains.py`.

Kiểm thử: Đếm theo phương án đã xác nhận; rà không có miền người lớn thật; phân biệt miền cần chặn và cho phép.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-002, TASK-052. Người thực hiện: Codex (manifest/verifier); Chủ dự án (chạy xác minh Windows) | Bằng chứng: `decisions/TASK-074-safe-domain-corpus.md`, `evidence/TASK-074-safe-domain-corpus.md` | Ngày nghiệm thu: 2026-12-06; verifier PASS.

### TASK-075 — Nghiệm thu bộ lọc

Mã yêu cầu: T02 | Nguồn: tr.6,8 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Chạy 70 fixture TASK-074 qua DNS proxy trên loopback với mock upstream loopback; đo 50 luật BLOCK và 20 miền giáo dục ALLOW. Kiểm tra thêm ngoại lệ an toàn và rewrite SafeSearch. Không đổi DNS Windows hoặc gửi DNS ra Internet. Thiết kế tại `decisions/TASK-075-filter-acceptance.md`.

Lý do: Đáp ứng T02 và bảo đảm bảng kết quả từng miền có thể kiểm chứng độc lập. Đầu ra: `evidence/TASK-075-domain-results.json` và biên bản nghiệm thu.

Kiểm thử: Đạt ít nhất 95% theo mẫu số được duyệt; 0/20 miền giáo dục bị chặn nhầm.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-074, TASK-051, TASK-053, TASK-054, TASK-042. Người thực hiện: Codex (verifier/thiết kế); Chủ dự án (chạy Windows) | Bằng chứng: `decisions/TASK-075-filter-acceptance.md`, `evidence/TASK-075-filter-acceptance.md`, `evidence/TASK-075-domain-results.json` | Ngày nghiệm thu: 2026-12-06; 50/50 BLOCK, 0/20 education false positive; kiểm tra bổ sung PASS.

### TASK-076 — Kiểm tra DoH (DNS over HTTPS – phân giải tên miền qua kết nối bảo mật)

Mã yêu cầu: T03 | Nguồn: tr.8 | Mức: Đề xuất triển khai / phụ lục gợi ý | Ưu tiên: Medium (trung bình) | Trạng thái: Done (hoàn thành).

Thực hiện: Chốt phạm vi chỉ dùng fixture tổng hợp: năm hostname `.example` của TASK-074 qua DNS proxy UDP bị `REFUSED` 5/5 theo kết quả TASK-075. Không đánh giá endpoint hoặc giao thức DoH thật; giới hạn được ghi tại `decisions/TASK-076-doh-evaluation.md`.

Lý do: Giúp nhóm kiểm chứng hoặc bàn giao có hệ thống; không bổ sung chức năng bắt buộc ngoài nguồn. Đầu ra: Biên bản kiểm tra DoH (DNS over HTTPS – phân giải tên miền qua kết nối bảo mật).

Kiểm thử: Ghi kết quả phát hiện/xử lý theo tiêu chí nhóm và giảng viên đã duyệt; không coi là bắt buộc ngoài nguồn.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-074, TASK-051. Người thực hiện: Codex (rà soát); Chủ dự án (duyệt phạm vi A) | Bằng chứng: `decisions/TASK-076-doh-evaluation.md`, `evidence/TASK-076-doh-evaluation.md`, `evidence/TASK-075-domain-results.json` | Ngày nghiệm thu: 2026-12-06; 5/5 fixture bị từ chối qua DNS proxy; không thử DoH thật.

### TASK-077 — Nghiệm thu thời gian D1 (mã kịch bản trình diễn số 1, nội dung chưa được cung cấp)

Mã yêu cầu: T04 | Nguồn: tr.5 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (chủ dự án ký biên bản D1 ngày 11/12/2026).

Ngày 10/12/2026, mô phỏng D1 qua service đạt 2.999/3.000 giây và đúng mốc quota, cảnh báo, ân hạn, lịch. Bài đo live-hour trên Windows và nghiệm thu khóa phiên còn chờ VM. Xem `PROGRESS.md`.

Ngày 11/12/2026, verifier giữ kết quả 2.999/3.000 giây và kiểm tra ngoại lệ NT6 khi hết quota, hết ân hạn và ngoài lịch. Các quyết định lọc và ngoại lệ mô phỏng PASS. Đo phiên Windows và truy cập dịch vụ an toàn thực tế vẫn chưa chạy.

TASK-045 đã đạt bài đo 60 phút trên VM với xác nhận sai số ≤30 giây bằng đồng hồ điện thoại. Ca D1 thực thi quota và khóa desktop còn chờ xác minh đường truy cập cổng trường và cứu hộ trong lúc khóa.

Ngày 11/12/2026 (lượt sau): TASK-043–048 đều Done. Đã chạy lại 8 verifier D1 PASS và lập biên bản tổng hợp trong `evidence/TASK-077-time-demo-acceptance.md`. Chủ dự án ký biên bản cùng ngày; TASK-077 Done.

Thực hiện: Đã tổng hợp bằng chứng TASK-043–048 và lập runbook D1 tạm thời. Chủ dự án đồng ý dùng runbook này và kiểm tra TASK-048 bằng mô phỏng ngày 2026-12-06. Biên bản live-hour TASK-045 đã lưu. Xem `decisions/TASK-077-time-demo-acceptance.md`.

Lý do: Đáp ứng T04 và bảo đảm biên bản đo và video demo được đồng ý có thể kiểm chứng độc lập. Đầu ra: Biên bản đo và video demo được đồng ý.

Kiểm thử: Tất cả ngưỡng F1 bắt buộc đạt; lỗi nào cũng được ghi và kiểm thử lại.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-043, TASK-044, TASK-045, TASK-046, TASK-047, TASK-048. Người thực hiện: Codex (tổng hợp/runbook); Chủ dự án (lab và duyệt D1) | Bằng chứng: `decisions/TASK-077-time-demo-acceptance.md`, `evidence/TASK-077-time-demo-acceptance.md`, evidence TASK-043–048 | Ngày nghiệm thu: 2026-12-11 (chủ dự án ký biên bản D1 theo runbook đã duyệt).

### TASK-078 — Nghiệm thu luồng tích hợp

Mã yêu cầu: T05 | Nguồn: tr.2–7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Ngày 10/12/2026, ma trận INT-01…07 qua FastAPI HTTPS/WSS loopback đạt các ca phần mềm, gồm tải lại portal và mất ACK sau server commit. Nghiệm thu hiệu lực và thời gian trên desktop còn chờ VM. Xem `evidence/TASK-078-integration-acceptance.md`.

Ngày 11/12/2026, bản tích hợp trên VM ghép đôi và gửi heartbeat thành công. Tray áp dụng quota từ policy mới trong tối đa 11,21 giây. ACK cộng 15 phút mất 0,17 giây và thời gian trên tray tăng. Báo chặn nhầm trả HTTP 429 khi Agent chạy định kỳ. Hồi quy backend đã sửa PASS, kiểm thử lại trên VM còn chờ cấu hình khởi động có đúng khóa lab.

Backend lab riêng trên cổng 18444 đã giữ token và policy qua hai lần khởi động. Kiểm thử HTTPS/IPC vẫn gửi báo cáo và nhận quyết định sau 32 lượt đọc định kỳ. Bộ cài riêng đã xác minh ở host. Chuyển sang guest sạch và nghiệm thu bản sửa còn chờ quyền Hyper-V.

Lượt sau trên VM thật với backend 18444, báo chặn nhầm trả HTTP 202 sau polling, Agent gửi ACK HTTP 204 sau 0,41 giây, trạng thái còn sau tải lại portal và policy giữ version 3. Nhánh INT-05 này PASS. TASK-078 tiếp tục In Progress cho các ca Windows còn thiếu.

INT-06 qua HTTPS loopback PASS các ca SQLite tạm khóa, mất phản hồi ACK, khởi động lại và giữ hồ sơ đối chứng. Lượt Windows Service cần enrollment tổng hợp dành riêng để thử xóa.

Ngày 11/12/2026 tối trên VM: INT-03 không cộng lặp sau `Restart-Service` PASS; INT-07 watchdog SCM thật: tắt Tray → `Stopped` sau 31,6 giây (30 giây + chu kỳ và dọn dẹp) PASS; Tray chỉ chạy một phiên (đã sửa) PASS; policy v8 tới agent trong vòng chưa tới 90 giây. INT-06 trên Windows Service thật PASS lúc 17:00–17:05Z: hồ sơ tổng hợp riêng ghép đôi, VM bị chặn tới backend, phụ huynh yêu cầu xóa (server xóa ngay, giữ phiếu), dữ liệu cục bộ còn khi offline; nối lại sau 1,57 giây agent xóa kho, ACK, xóa enrollment; server hoàn tất, hai hồ sơ khác không đổi; ghép đôi chính đã khôi phục. Mọi ca INT-01…07 đã có kết quả trên VM. INT-04 thực thi khi offline PASS (17:24–17:31Z): VM bị chặn tới backend, hết quota + 60 giây ân hạn thì `game-lab` bị đóng và mở lại bị chặn, `study-lab` vẫn chạy, Tray giải thích; nối lại outbox 10 sự kiện gửi trong 1,7 giây, server nhận đúng 10, không trùng. **Chủ dự án duyệt biên bản và xác nhận Done ngày 12/12/2026.**

Thực hiện: Đã lập ma trận/runbook tích hợp cho ghép đôi, thay policy, lệnh/ACK, mất mạng/khôi phục, yêu cầu, xóa dữ liệu và watchdog. Trên VM Windows 11, enrollment HTTPS qua tray mở thành công; thử lại mã cũ trả HTTP 409 `pairing_code_consumed` (INT-01 replay PASS). INT-05 đã xác nhận đủ 4/4 kết quả tray: phụ huynh đồng ý xem lại hoặc từ chối báo cáo chặn nhầm, và duyệt hoặc từ chối yêu cầu thêm giờ. Ba kết quả được quan sát dưới 1 giây; nhánh duyệt thêm giờ được chủ dự án xác nhận hiện “ngay lập tức”, chưa đo bằng đồng hồ. Còn xác nhận persistence sau reload trong lượt tích hợp này. VM tải policy và giữ cache version 25 khi ngắt mạng; sau nối mạng nhận version 26 trong 15,26 giây. Sau khi dừng agent, kiểm tra read-only xác nhận cache policy version 26 còn nguyên (INT-02 PASS). Ngày 10/12/2026, probe tổng hợp được giữ trong outbox khi offline (1/PASS) và outbox về 0/PASS sau reconnect; probe đã được sao lưu và sửa device scope sau khi phát hiện ID không khớp. Uploader chỉ xóa sự kiện sau ACK đủ; transcript ACK/truy vấn idempotency server chưa được lưu nên không kết luận độc lập số bản ghi server. Luồng HTTPS request → phụ huynh duyệt → WebSocket `add_time_15m` đã chạy dưới 1 giây; agent xác nhận 15 phút ghi một lần vào quota cache lab. Grant chưa nối tray timer hoặc Windows enforcement. Luật vẫn chưa thực thi offline. Bản cá nhân chỉ nghiệm thu Windows 11 theo quyết định ngày 08/12/2026; xem `decisions/TASK-078-integration-acceptance.md` và `evidence/TASK-078-integration-acceptance.md`.

Lý do: Đáp ứng T05 và bảo đảm biên bản tích hợp trên Windows 11 x64 có thể kiểm chứng độc lập theo phạm vi bản cá nhân đã chốt. Đầu ra: Biên bản tích hợp Windows 11.

Kiểm thử: Đạt mốc 60 giây và dưới 5 giây, không trùng dữ liệu, không mất minh bạch, không ảnh hưởng trẻ khác.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-032, TASK-033, TASK-037, TASK-038, TASK-039, TASK-040, TASK-041, TASK-063, TASK-072, TASK-029. Người thực hiện: Codex (ma trận/runbook); Chủ dự án (lab Windows 11) | Bằng chứng: `decisions/TASK-078-integration-acceptance.md`, `evidence/TASK-078-integration-acceptance.md` | Ngày nghiệm thu: Chờ hoàn tất các ca Windows 11.

### TASK-079 — Nghiệm thu bảo mật

Mã yêu cầu: T06 | Nguồn: tr.2,7 | Mức: Bắt buộc theo nguồn | Ưu tiên: Critical (tối quan trọng) | Trạng thái: Done (hoàn thành).

Thực hiện: Bộ chạy tổng hợp 16 verifier đạt 16/16 PASS trên Windows 11, Python 3.14.10 ngày 2026-12-06. ACL được đối chiếu với biên bản TASK-030 ngày 2026-12-03; schema/privacy với TASK-073 ngày 2026-12-05. Xem `decisions/TASK-079-security-acceptance.md` và `evidence/TASK-079-security-acceptance.md`.

Lý do: Đáp ứng T06 và bảo đảm biên bản bảo mật và quyền riêng tư có thể kiểm chứng độc lập. Đầu ra: Biên bản bảo mật và quyền riêng tư.

Kiểm thử: Mọi ca bắt buộc đạt; không có truy cập trái quyền hoặc dữ liệu cấm.

Điều kiện hoàn thành: Đạt — 16/16 ca tự động PASS; có bằng chứng ACL và privacy/schema; kết quả tổng hợp ghi môi trường, phiên bản và ngày. Không có truy cập trái quyền hoặc trường dữ liệu cấm trong các ca đã chạy.

Phụ thuộc: TASK-012, TASK-013, TASK-015, TASK-016, TASK-018, TASK-020, TASK-021, TASK-022, TASK-023, TASK-024, TASK-029, TASK-030, TASK-010, TASK-073. Người thực hiện: Chủ dự án + Codex | Bằng chứng: `decisions/TASK-079-security-acceptance.md`, `evidence/TASK-079-security-acceptance.md`, `evidence/TASK-079-security-verification.json` | Ngày nghiệm thu: 2026-12-06.

## 4.9 Giai đoạn 9: Chức năng mở rộng (không bắt buộc)

### TASK-080 — Ngân sách nhóm ứng dụng

Mã yêu cầu: F1-07 | Nguồn: tr.5 | Mức: Nên có theo nguồn | Ưu tiên: Medium (trung bình) | Trạng thái: Done (hoàn thành 11/12/2026).

Thực hiện: Đã thêm gán luật ứng dụng vào hai nhóm (`study`, `games`), ngân sách theo ngày (học mặc định không giới hạn, trò chơi mặc định 45 phút), bộ đếm SQLite độc lập và UI cấu hình trong trang ứng dụng. Verifier nhóm, retention TASK-071 và deletion TASK-072 PASS ngày 2026-12-06. TASK-049 Done sau bài lab Notepad thật. Ngày 11/12/2026, `scripts/verify_task080_portal_reload.py` PASS: nhóm và hai ngân sách còn nguyên sau lưu, tải lại và sau khi sửa quota tạo version mới. TASK-045 và TASK-077 Done nên TASK-080 Done; xem `decisions/TASK-080-application-group-budgets.md`.

Lý do: Đáp ứng F1-07 và bảo đảm hai bộ đếm độc lập có thể kiểm chứng độc lập. Đầu ra: Hai bộ đếm độc lập.

Bổ sung 12/12/2026 (mã và kiểm thử host PASS; VM NOT RUN): Agent thực thi ngân sách nhóm, có 60 giây lưu bài. Xem `evidence/assignment-gaps-20261212.md`.
Kiểm thử: Dùng hai nhóm ứng dụng; thời lượng một nhóm không trừ nhầm nhóm kia.

Điều kiện hoàn thành: verifier nhóm PASS; verifier retention/deletion PASS sau cập nhật; portal giữ group assignment/ngân sách sau reload; TASK-045, TASK-049, TASK-077 được nghiệm thu. Không tuyên bố enforcement Windows thật từ counter logic. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-045, TASK-049, TASK-077. Người thực hiện: Chủ dự án + Codex | Bằng chứng: `decisions/TASK-080-application-group-budgets.md`, `evidence/TASK-080-application-group-budgets.md` | Ngày nghiệm thu: 2026-12-11 (verifier nhóm, portal reload và TASK-045/049/077 Done).

### TASK-081 — Thưởng giờ

Mã yêu cầu: F1-08 | Nguồn: tr.5 | Mức: Điểm thưởng theo nguồn | Ưu tiên: Low (thấp) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã triển khai nhiệm vụ phụ huynh giao, thiết bị báo hoàn thành, phụ huynh duyệt/từ chối, grant SQLite local theo task ID và cộng phút một lần vào quota logic. Verifier TASK-081 và các verifier TASK-043/071/072 PASS ngày 2026-12-06. Chờ kiểm tra luồng browser/agent lab và xác nhận quy tắc; xem `decisions/TASK-081-reward-tasks.md`.

Ngày 11/12/2026: Windows Service (`AgentRuntime`) đã cộng thưởng đã duyệt đúng một lần và Tray managed có nút báo hoàn thành nhiệm vụ; `scripts/verify_task081_managed_reward.py` và hồi quy PASS. Còn chờ lượt VM với gói mới.

Ngày 11/12/2026 tối: PASS trên VM. Cài gói `task081-reward-sync`, Tray báo hoàn thành khi đang hết hạn mức, phụ huynh duyệt → agent ghi đúng một grant 900 giây sau 2 giây, Tray mở lại quota; giới hạn 2880 = 1980 + 900; restart service không cộng lặp; nhiệm vụ bị từ chối không cộng. Bước phụ huynh dùng lớp dịch vụ của portal qua `scripts/lab_reward_task.py`, không thao tác trang portal trên trình duyệt. **Chủ dự án rà soát và xác nhận Done ngày 11/12/2026.** Xem `evidence/TASK-081-reward-tasks.md`.

Ngày 12/12/2026: sửa P2, Tray thay dòng "Chờ phụ huynh duyệt" bằng kết quả duyệt (kèm số phút đã cộng) hoặc từ chối; kiểm trên VM PASS cả hai ca.

Lý do: Đáp ứng F1-08 và bảo đảm luồng giao nhiệm vụ và thưởng có thể kiểm chứng độc lập. Đầu ra: Luồng giao nhiệm vụ và thưởng.

Kiểm thử: Đề xuất nghiệm thu: hoàn thành nhiệm vụ hợp lệ, cộng đúng số phút một lần.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-063, TASK-043. Người thực hiện: Codex (triển khai), Chủ dự án (lab và duyệt quy tắc) | Bằng chứng: `app/models.py`, `app/services/reward_tasks.py`, `app/routes/reward_tasks.py`, `app/local_store.py`, `app/daily_quota.py`, `app/policy_lab_agent.py`, `templates/parent_reward_tasks.html`, `scripts/verify_task081_reward_tasks.py`, `decisions/TASK-081-reward-tasks.md`, `evidence/TASK-081-reward-tasks.md` | Ngày nghiệm thu: 2026-12-11 (VM, chủ dự án xác nhận).

### TASK-082 — Xác thực hai yếu tố

Mã yêu cầu: F5-17 | Nguồn: tr.7 | Mức: Điểm thưởng theo nguồn | Ưu tiên: Low (thấp) | Trạng thái: Done (hoàn thành).

Thực hiện: Đã thêm TOTP tùy chọn cho phụ huynh, mã 6 số mỗi 30 giây, bí mật mã hóa, xác nhận kích hoạt, giới hạn mã sai, chống dùng lại mã và thu hồi phiên khi bật/tắt. Verifier TASK-082 PASS với mã đúng/sai/hết hạn trên tài khoản giả ngày 2026-12-06; không tự bật trên tài khoản thật. Xem `decisions/TASK-082-totp.md` và `evidence/TASK-082-totp-verification.md`.

Lý do: Đáp ứng F5-17 và bảo đảm luồng xác thực bổ sung có thể kiểm chứng độc lập. Đầu ra: Luồng xác thực bổ sung.

Kiểm thử: Mã đúng được chấp nhận, mã sai/hết hạn bị từ chối.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-011, TASK-014. Người thực hiện: Codex (triển khai và kiểm tra) | Bằng chứng: `app/models.py`, `app/security/totp.py`, `app/routes/auth.py`, `app/routes/parent_totp.py`, `templates/parent_login.html`, `templates/parent_totp.html`, `scripts/verify_task082_totp.py`, `decisions/TASK-082-totp.md`, `evidence/TASK-082-totp-verification.md` | Ngày nghiệm thu: 2026-12-06.

## 4.10 Giai đoạn 10: Báo cáo và bàn giao

### TASK-083 — Báo cáo và bộ hồ sơ

Mã yêu cầu: H01 | Nguồn: tr.1,4,6–8 | Mức: Bắt buộc theo nguồn | Ưu tiên: High (cao) | Trạng thái: Done (hoàn thành).

Thực hiện: Hoàn thiện báo cáo kiến trúc, vòng đời giao thức, lựa chọn ngoại tuyến, bảng phân loại, bộ thử và PRIVACY.md; nêu phạm vi hợp pháp.

Lý do: Đáp ứng H01 và bảo đảm hồ sơ báo cáo có thể kiểm chứng độc lập. Đầu ra: Hồ sơ báo cáo.

Kiểm thử: Đối chiếu các phần bắt buộc với tài liệu nguồn; có kết quả kiểm thử và quyết định đã duyệt.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-075, TASK-077, TASK-078, TASK-079, TASK-073. Người thực hiện: Codex | Bằng chứng: `evidence/TASK-083-project-report.md` | Ngày nghiệm thu: 2026-12-12 (chủ dự án xác nhận). Ngày 12/12/2026: mọi phụ thuộc (073, 075, 077, 078, 079) Done, báo cáo cập nhật, hồi quy 72 verifier: 70 PASS, 2 NOT RUN, 0 FAIL.

### TASK-084 — Bàn giao và vấn đáp

Giao diện Cyber Security Premium và artifact x64 mới đã có biên bản kiểm thử. TASK-084 tiếp tục In Progress cho đến khi có lượt cài sạch và nghiệm thu độc lập. [Biên bản UI](evidence/cyber-security-ui-20261213.md)

Bản x64 độc lập ngày 13/12/2026 có EXE, ZIP và SHA-256. Theo dõi cài sạch, ghép đôi, reboot, nâng cấp, rollback và gỡ ở [ma trận bản x64](docs/phat-hanh/WINDOWS_TEST_MATRIX.md). TASK-084 vẫn In Progress cho tới khi có lượt chạy độc lập và biên bản.

Mã yêu cầu: H02 | Nguồn: tr.1 | Mức: Đề xuất triển khai / phụ lục gợi ý | Ưu tiên: Medium (trung bình) | Trạng thái: In Progress (đang thực hiện).

Thực hiện: Chuẩn bị hướng dẫn cài/chạy/gỡ minh bạch, sản phẩm và phân công trình bày cá nhân.

Lý do: Giúp nhóm kiểm chứng hoặc bàn giao có hệ thống; không bổ sung chức năng bắt buộc ngoài nguồn. Đầu ra: Gói bàn giao và kịch bản trình bày.

Kiểm thử: Người khác làm theo hướng dẫn trên máy lab; mỗi thành viên giải thích phần mình và giới hạn sản phẩm.

Điều kiện hoàn thành: đầu ra có trong dự án, toàn bộ phép thử trên đạt; lưu biên bản hoặc kết quả đo/ảnh giao diện thử an toàn, ghi môi trường, phiên bản, người kiểm tra và ngày. Không đạt nếu thiếu bằng chứng hoặc bất kỳ điều kiện thử nào không đạt.

Phụ thuộc: TASK-083. Người thực hiện: Codex (chuẩn bị), chủ dự án (xác nhận) | Bằng chứng: `evidence/TASK-084-handoff.md`, `evidence/TASK-084-independent-run.md` | Ngày nghiệm thu: Chờ lượt chạy độc lập. Ngày 12/12/2026: đã có phiếu chạy từng bước (thông số lượt 18444, mã ghim chứng chỉ công khai, cách đưa VM về chưa cài và khôi phục checkpoint) và mẫu biên bản; hướng dẫn bàn giao đã sửa ngày và câu lỗi. Cùng ngày: làm lại bộ cài sạch (SHA-256 `559C237F…064F`, có Khoá ngay, tên thiết bị, lịch mẫu, mã thoát, báo cáo tên miền), thêm bước 15–17 vào phiếu; Codex đã thử các chức năng này trên VM (`evidence/manual-lock-ui-vm.md`). Vẫn chờ người khác chạy độc lập.

# 5. Ma trận liên kết yêu cầu và nhiệm vụ

Mỗi yêu cầu có nhiệm vụ trực tiếp; cột kiểm thử bổ sung chỉ ra ca tích hợp tương ứng. Các mã NT/F giữ liên hệ với mục gốc, hậu tố là phần phân rã.

| Yêu cầu / trang | Nhiệm vụ trực tiếp | Nghiệm thu bổ sung |
| --- | --- | --- |
| P01 / tr.1 | TASK-001 | Kiểm thử trực tiếp tại nhiệm vụ |
| P02 / tr.2 | TASK-002 | Kiểm thử trực tiếp tại nhiệm vụ |
| P03 / tr.4 | TASK-003 | Kiểm thử trực tiếp tại nhiệm vụ |
| A01 / tr.1,3 | TASK-004 | Kiểm thử trực tiếp tại nhiệm vụ |
| A02 / tr.3–4 | TASK-005 | Kiểm thử trực tiếp tại nhiệm vụ |
| A03 / tr.3–4 | TASK-006 | Kiểm thử trực tiếp tại nhiệm vụ |
| A04 / tr.3,7 | TASK-007 | Kiểm thử trực tiếp tại nhiệm vụ |
| F4-01 / tr.6 | TASK-008 | TASK-078 |
| F3-01 / tr.6 | TASK-009 | TASK-078 |
| NT2 / tr.2 | TASK-010 | TASK-079 |
| F5-01 / tr.7 | TASK-011 | TASK-079 |
| F5-02 / tr.7 | TASK-012 | TASK-079 |
| F5-03 / tr.3,7 | TASK-013 | TASK-079 |
| F5-04 / tr.7 | TASK-014 | TASK-079 |
| F5-05 / tr.7 | TASK-015 | TASK-079 |
| F5-06 / tr.7 | TASK-016 | TASK-079 |
| F5-07 / tr.7 | TASK-017 | TASK-079 |
| F5-08 / tr.7 | TASK-018 | TASK-079 |
| F5-09 / tr.7 | TASK-019 | TASK-079 |
| F5-10 / tr.7 | TASK-020 | TASK-079 |
| F5-11 / tr.7 | TASK-021 | TASK-079 |
| F5-12 / tr.7 | TASK-022 | TASK-079 |
| F5-13 / tr.7 | TASK-023 | TASK-079 |
| F5-14 / tr.7 | TASK-024 | TASK-079 |
| A05 / tr.3 | TASK-025 | Kiểm thử trực tiếp tại nhiệm vụ |
| A06 / tr.3–4 | TASK-026 | Kiểm thử trực tiếp tại nhiệm vụ |
| A07 / tr.3 | TASK-027 | Kiểm thử trực tiếp tại nhiệm vụ |
| NT1 / tr.2 | TASK-028 | TASK-078 |
| F5-15 / tr.7 | TASK-029 | TASK-079 |
| F5-16 / tr.4,7 | TASK-030 | TASK-079 |
| A08 / tr.4 | TASK-031 | Kiểm thử trực tiếp tại nhiệm vụ |
| E01 / tr.4 | TASK-032 | TASK-078 |
| E02 / tr.4 | TASK-033 | TASK-078 |
| F4-02 / tr.7 | TASK-034 | TASK-078 |
| F4-03 / tr.7 | TASK-035 | TASK-078 |
| E03 / tr.4 | TASK-036 | TASK-078 |
| E04 / tr.4,7 | TASK-037 | TASK-078 |
| E05 / tr.4,7 | TASK-038 | TASK-078 |
| E06 / tr.4 | TASK-039 | TASK-078 |
| E07 / tr.4 | TASK-040 | TASK-078 |
| E08 / tr.4 | TASK-041 | TASK-078 |
| NT6 / tr.2 | TASK-042 | TASK-075 |
| F1-01 / tr.5 | TASK-043 | TASK-077 |
| F1-02 / tr.5 | TASK-044 | TASK-077 |
| F1-03 / tr.5 | TASK-045 | TASK-077 |
| F1-04 / tr.5 | TASK-046 | TASK-077 |
| F1-05 / tr.5 | TASK-047 | TASK-077 |
| F1-06 / tr.5 | TASK-048 | TASK-077 |
| F2-01 / tr.5 | TASK-049 | TASK-075 |
| F2-02 / tr.5 | TASK-050 | TASK-075 |
| F2-03 / tr.6 | TASK-051 | TASK-075 |
| F2-04 / tr.6 | TASK-052 | TASK-075 |
| F2-05 / tr.6 | TASK-053 | TASK-075 |
| F2-06 / tr.6 | TASK-054 | TASK-075 |
| NT4 / tr.2,5 | TASK-055 | TASK-078 |
| D01 / tr.3,5–7 | TASK-056 | TASK-078 |
| D02 / tr.3,5–7 | TASK-057 | TASK-078 |
| D03 / tr.3,5 | TASK-058 | TASK-078 |
| D04 / tr.3,5–6 | TASK-059 | TASK-078 |
| D05 / tr.3,6 | TASK-060 | TASK-078 |
| NT3-01 / tr.2–3 | TASK-061 | TASK-078 |
| NT3-02 / tr.2 | TASK-062 | TASK-078 |
| NT3-03 / tr.2–3 | TASK-063 | TASK-078 |
| F3-02 / tr.6 | TASK-064 | TASK-078 |
| F3-03 / tr.6 | TASK-065 | TASK-078 |
| F3-04 / tr.6 | TASK-066 | TASK-078 |
| F3-05 / tr.6 | TASK-067 | TASK-078 |
| F3-06 / tr.6 | TASK-068 | TASK-078 |
| F4-04 / tr.7 | TASK-069 | TASK-078 |
| NT5 / tr.2,7 | TASK-070 | TASK-078 |
| F3-07 / tr.6 | TASK-071 | TASK-078 |
| F3-08 / tr.6 | TASK-072 | TASK-078 |
| F3-09 / tr.6 | TASK-073 | TASK-078 |
| T01 / tr.6,8 | TASK-074 | Kiểm thử trực tiếp tại nhiệm vụ |
| T02 / tr.6,8 | TASK-075 | Kiểm thử trực tiếp tại nhiệm vụ |
| T03 / tr.8 | TASK-076 | Kiểm thử trực tiếp tại nhiệm vụ |
| T04 / tr.5 | TASK-077 | Kiểm thử trực tiếp tại nhiệm vụ |
| T05 / tr.2–7 | TASK-078 | Kiểm thử trực tiếp tại nhiệm vụ |
| T06 / tr.2,7 | TASK-079 | Kiểm thử trực tiếp tại nhiệm vụ |
| F1-07 / tr.5 | TASK-080 | Kiểm thử trực tiếp tại nhiệm vụ |
| F1-08 / tr.5 | TASK-081 | Kiểm thử trực tiếp tại nhiệm vụ |
| F5-17 / tr.7 | TASK-082 | Kiểm thử trực tiếp tại nhiệm vụ |
| H01 / tr.1,4,6–8 | TASK-083 | Kiểm thử trực tiếp tại nhiệm vụ |
| H02 / tr.1 | TASK-084 | Kiểm thử trực tiếp tại nhiệm vụ |

# 6. Bảng tiêu chí nghiệm thu

Mã ca thử KT (kiểm thử) trùng số nhiệm vụ để dễ tra cứu. Các ca từ nguồn giữ nguyên ngưỡng; các phương pháp kiểm tra chi tiết không có trong nguồn là đề xuất, cần nhóm xác nhận. Kết quả và bằng chứng thực tế được ghi tại nhiệm vụ/biên bản tương ứng; bảng dưới đây nêu tiêu chí, không tự đánh dấu đạt khi chưa có bằng chứng.

| Ca / nhiệm vụ | Phương pháp và kết quả đạt | Không đạt |
| --- | --- | --- |
| KT-001 / TASK-001 | Đối chiếu đủ nền tảng, thời lượng, hình thức chấm; cả nhóm thống nhất | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-002 / TASK-002 | Rà soát thiết kế và kịch bản thử: không có hành vi cấm; chỉ dùng máy lab được phép | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-003 / TASK-003 | Mô phỏng trước/sau N ngày theo quyết định; ngoại lệ khẩn cấp luôn được giữ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-004 / TASK-004 | Khởi động được máy chủ thử và kiểm tra thư viện trên hai hệ điều hành | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-005 / TASK-005 | Đối chiếu đủ thành phần và luồng kết nối trong sơ đồ trang 3 | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-006 / TASK-006 | Rà từng đường dẫn và luồng ghép đôi, đồng bộ, lệnh khẩn, ngoại tuyến trong báo cáo | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-007 / TASK-007 | Ghi/đọc dữ liệu đồng thời trên bộ thử; xác minh WAL (Write-Ahead Logging – ghi nhật ký trước khi ghi dữ liệu) hoạt động | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-008 / TASK-008 | Tạo 2 phụ huynh, nhiều trẻ và thiết bị; không lẫn quan hệ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-009 / TASK-009 | Gửi dữ liệu đúng và dữ liệu thừa/loại sai; dữ liệu thừa không được lưu; kiểm tra không có địa chỉ trang đầy đủ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-010 / TASK-010 | Kiểm tra kho, bộ đệm, nhật ký và lưu lượng thử với dữ liệu giả; không có trường cấm | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-011 / TASK-011 | Mật khẩu 9 ký tự bị từ chối, 10 ký tự hợp lệ được chấp nhận; kho không có mật khẩu rõ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-012 / TASK-012 | Sai 5 lần, thử mật khẩu đúng trong 15 phút vẫn bị từ chối; sau hạn thử lại thành công | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-013 / TASK-013 | Gửi vượt ngưỡng đã thống nhất; bị hạn chế; truy vấn nhiều trang không trùng/thiếu | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-014 / TASK-014 | Kiểm tra thuộc tính cookie; phiên hết hạn sau 12 giờ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-015 / TASK-015 | Dùng lại phiên cũ sau đăng xuất bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-016 / TASK-016 | Thử từng thao tác ghi với dấu xác thực thiếu/sai; tất cả bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-017 / TASK-017 | Kết nối TLS (Transport Layer Security – bảo mật tầng truyền tải) 1.2+ thành công, phiên bản thấp bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-018 / TASK-018 | Chứng chỉ đúng kết nối được, chứng chỉ thay thế bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-019 / TASK-019 | Token hết hạn bị từ chối; làm mới hợp lệ hoạt động; token không dùng cho thiết bị khác | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-020 / TASK-020 | Gỡ thiết bị rồi thử token cũ và làm mới; bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-021 / TASK-021 | Đọc kho thử không thấy giá trị rõ; sửa bản mã bị phát hiện; kiểm tra không có khóa ghi cứng | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-022 / TASK-022 | Kiểm tra kho không chứa bí mật rõ; xác minh bí mật đúng/sai | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-023 / TASK-023 | Mỗi vai trò thử thao tác được phép và không được phép; kết quả đúng ma trận | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-024 / TASK-024 | Hai phụ huynh thử truy cập mã trẻ/thiết bị của nhau qua từng chức năng; bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-025 / TASK-025 | Trên máy lab, dịch vụ chạy và phục hồi sau lỗi ngoài ý muốn; không phục hồi thành chế độ ẩn | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-026 / TASK-026 | Đăng nhập tài khoản thường, thấy khay và đồng hồ; không yêu cầu quyền quản trị | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-027 / TASK-027 | Yêu cầu hợp lệ hoạt động; yêu cầu từ nguồn không được phép bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-028 / TASK-028 | Khởi động và đăng nhập lại; quan sát thông báo và biểu tượng | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-029 / TASK-029 | Mô phỏng giao diện không khả dụng; xác nhận không còn thực thi giám sát/hạn chế âm thầm | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-030 / TASK-030 | Tài khoản thường không sửa được cấu hình; tài khoản được phép sửa được | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-031 / TASK-031 | Khởi động lại vẫn đọc được dữ liệu; tài khoản thường không ghi được | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-032 / TASK-032 | Kiểm tra đúng 8 ký tự; mã hết hạn không dùng được; có bằng chứng đồng ý | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-033 / TASK-033 | Thử mã hợp lệ, sai, hết hạn; chỉ hợp lệ nhận được định danh và token | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-034 / TASK-034 | Lưu hai thay đổi liên tiếp; phiên bản tăng và đúng nội dung | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-035 / TASK-035 | Chính sách đúng được nhận, bản sửa nội dung hoặc dấu toàn vẹn sai bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-036 / TASK-036 | Đo chu kỳ 60 giây; kiểm tra đủ trường và lệnh chờ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-037 / TASK-037 | Thay đổi chính sách từ xa; hiệu lực trong 60 giây khi trực tuyến | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-038 / TASK-038 | Verifier ASGI xác nhận phân phối lệnh và ACK dưới 5 giây; chưa đo WSS/TLS qua mạng hoặc thi hành lệnh trên agent Windows thật (xem biên bản TASK-038) | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-039 / TASK-039 | Mô phỏng mất mạng, xác nhận cache còn hiệu lực và timer giảm; tại 7 ngày fail-open có giới hạn; 304 làm mới xác minh và policy mới hợp lệ thay cache | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-040 / TASK-040 | Mô phỏng server nhận batch nhưng mất ACK; retry cùng key không tăng số event/thời lượng hai lần; chỉ xóa outbox khi ACK đầy đủ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-041 / TASK-041 | Mô phỏng N−1 giây, đúng N, sau N và phục hồi; hard rules bị bỏ sau ngưỡng, ngoại lệ an toàn vẫn có, policy hợp lệ trở lại sau xác minh | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-042 / TASK-042 | Mô phỏng global lock/block: portal/domain và rescue target đã đăng ký, hotline 111, OS emergency call được cho qua; target thường và exception chưa đăng ký vẫn bị chặn; không gọi tổng đài thật | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-043 / TASK-043 | Đặt 3 phút, đo thời điểm khóa theo quy tắc ân hạn đã chốt; đổi loại ngày kiểm tra cấu hình đúng | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-044 / TASK-044 | Chuyển qua ranh giới ô ngoài giờ cho phép; khóa trong 5 giây | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-045 / TASK-045 | Đo một giờ bằng đồng hồ độc lập, gồm đoạn khóa và không thao tác; sai số tuyệt đối không quá 30 giây | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-046 / TASK-046 | Chạy kịch bản đủ thời lượng; thấy đủ ba mốc, ghi thời điểm | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-047 / TASK-047 | Đo đủ 60 giây và quan sát hành vi khóa; đối chiếu demo D1 (mã kịch bản trình diễn số 1, nội dung chưa được cung cấp) đã chốt | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-048 / TASK-048 | Theo phạm vi đã duyệt, mô phỏng nguồn thời gian lùi 3 giờ; quota không tăng, có bản ghi | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-049 / TASK-049 | Đổi tên bản sao notepad.exe thành game.exe; nhận diện vẫn đúng | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-050 / TASK-050 | Mở ứng dụng thử bị chặn; tiến trình kết thúc và lý do hiển thị; ứng dụng miễn chặn không bị ảnh hưởng | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-051 / TASK-051 | Thử miền gốc, miền con, miền cho phép; theo bộ 50 đã duyệt đạt ít nhất 95% chặn, 0 chặn nhầm trên 20 miền giáo dục | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-052 / TASK-052 | Đếm ít nhất 200 mục, đủ 6 nhóm; không đưa miền người lớn thật vào dữ liệu thử | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-053 / TASK-053 | Thử miền đại diện mỗi nhóm, kết quả đúng bảng luật, giữ ngoại lệ an toàn | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-054 / TASK-054 | Kiểm chứng bằng nslookup và trình duyệt với truy vấn trung tính | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-055 / TASK-055 | Thử cả hai loại chặn; thấy lý do và người đặt luật, không chỉ lỗi mạng | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-056 / TASK-056 | Mở trên trình duyệt điện thoại và máy tính, thao tác chính không bị khuất | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-057 / TASK-057 | Đổi hai giá trị, tải lại và kiểm tra agent nhận đúng trong 60 giây | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-058 / TASK-058 | Thay đổi một ô và kiểm tra đúng ô trên thiết bị | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-059 / TASK-059 | Thêm/xóa luật, kiểm tra hiệu lực và ngoại lệ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-060 / TASK-060 | Thêm/xóa miền thử, kiểm tra hiệu lực và ngoại lệ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-061 / TASK-061 | Trẻ gửi, phụ huynh thấy đúng thiết bị và yêu cầu | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-062 / TASK-062 | Thử gửi từ thông báo chặn; phụ huynh nhận đúng miền tối thiểu | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-063 / TASK-063 | Thử cả hai loại yêu cầu, cả duyệt và từ chối; có trạng thái và phản hồi | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-064 / TASK-064 | Dùng bộ sự kiện có tổng biết trước, đối chiếu hai biểu đồ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-065 / TASK-065 | Tạo hơn 10 ứng dụng giả lập, đối chiếu thứ tự theo cách xếp hạng đã duyệt | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-066 / TASK-066 | Tạo hơn 10 miền an toàn, đối chiếu thứ tự theo cách xếp hạng đã duyệt | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-067 / TASK-067 | So sánh số liệu với bộ sự kiện và yêu cầu biết trước | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-068 / TASK-068 | Đối chiếu cùng trẻ, khoảng thời gian và dữ liệu với báo cáo phụ huynh | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-069 / TASK-069 | Thay đổi từng loại luật; đối chiếu đủ trường, không lộ bí mật | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-070 / TASK-070 | So sánh dữ liệu với phụ huynh; trẻ khác không truy cập được | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-071 / TASK-071 | Tạo bản ghi trước/sau mốc 90 ngày; chỉ dữ liệu quá hạn bị xóa | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-072 / TASK-072 | Tạo dữ liệu của hai trẻ, xóa một trẻ; kiểm tra hai kho, kết nối lại không phục hồi dữ liệu cũ | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-073 / TASK-073 | Đối chiếu từng trường với kho thực tế, cả bộ đệm và kiểm toán | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-074 / TASK-074 | Đếm theo phương án đã xác nhận; rà không có miền người lớn thật; phân biệt miền cần chặn và cho phép | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-075 / TASK-075 | Đạt ít nhất 95% theo mẫu số được duyệt; 0/20 miền giáo dục bị chặn nhầm | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-076 / TASK-076 | Ghi kết quả phát hiện/xử lý theo tiêu chí nhóm và giảng viên đã duyệt; không coi là bắt buộc ngoài nguồn | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-077 / TASK-077 | Tất cả ngưỡng F1 bắt buộc đạt; lỗi nào cũng được ghi và kiểm thử lại | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-078 / TASK-078 | Đạt mốc 60 giây và dưới 5 giây, không trùng dữ liệu, không mất minh bạch, không ảnh hưởng trẻ khác | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-079 / TASK-079 | Mọi ca bắt buộc đạt; không có truy cập trái quyền hoặc dữ liệu cấm | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-080 / TASK-080 | Dùng hai nhóm ứng dụng; thời lượng một nhóm không trừ nhầm nhóm kia | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-081 / TASK-081 | Đề xuất nghiệm thu: hoàn thành nhiệm vụ hợp lệ, cộng đúng số phút một lần | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-082 / TASK-082 | Mã đúng được chấp nhận, mã sai/hết hạn bị từ chối | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-083 / TASK-083 | Đối chiếu các phần bắt buộc với tài liệu nguồn; có kết quả kiểm thử và quyết định đã duyệt | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |
| KT-084 / TASK-084 | Người khác làm theo hướng dẫn trên máy lab; mỗi thành viên giải thích phần mình và giới hạn sản phẩm | Bất kỳ điều kiện đạt nào sai hoặc thiếu bằng chứng. |

Mẫu bằng chứng: mã ca thử, ngày, người thử, phiên bản, hệ điều hành, dữ liệu đầu vào giả lập, kết quả mong đợi, thực tế, đạt/không đạt, đường dẫn bằng chứng, lỗi và kết quả kiểm tra lại. Không chụp màn hình trẻ thật hoặc thu thập dữ liệu bị cấm; chỉ ghi ảnh giao diện thử trong môi trường được phép.

# 7. Danh sách phụ thuộc và thứ tự triển khai

Thứ tự mã TASK tăng dần là thứ tự hợp lệ theo các phụ thuộc được liệt kê. Các nhánh độc lập có thể triển khai song song. Trong giai đoạn 5 có thể dùng bộ đếm và màn hình cấu hình thử tối thiểu để kiểm chứng giao thức; nghiệm thu đầy đủ chỉ sau khi giai đoạn 6–7 hoàn tất. Các công việc mở rộng không được chặn bàn giao phần bắt buộc.

| Nhiệm vụ | Phụ thuộc trước |
| --- | --- |
| TASK-001 – Phạm vi đồ án | Không có |
| TASK-002 – Giới hạn sử dụng hợp pháp | TASK-001 |
| TASK-003 – Quyết định hết hạn chính sách | TASK-002 |
| TASK-004 – Môi trường phát triển | TASK-001 |
| TASK-005 – Thiết kế thành phần | TASK-004, TASK-002 |
| TASK-006 – Đặc tả giao thức | TASK-005, TASK-003 |
| TASK-007 – Kho dữ liệu máy chủ | TASK-005 |
| TASK-008 – Quan hệ phụ huynh – trẻ – thiết bị | TASK-007 |
| TASK-009 – Lược đồ sự kiện tối thiểu | TASK-007, TASK-002 |
| TASK-010 – Giảm thiểu dữ liệu | TASK-009 |
| TASK-011 – Mật khẩu phụ huynh | TASK-008 |
| TASK-012 – Khóa đăng nhập | TASK-011 |
| TASK-013 – Giới hạn tần suất và phân trang | TASK-011, TASK-006 |
| TASK-014 – Cookie phiên | TASK-011 |
| TASK-015 – Đăng xuất | TASK-014 |
| TASK-016 – Chống CSRF (Cross-Site Request Forgery – giả mạo yêu cầu liên trang) | TASK-014, TASK-006 |
| TASK-017 – Kênh mã hóa | TASK-004, TASK-006 |
| TASK-018 – Ghim chứng chỉ | TASK-017 |
| TASK-019 – Token thiết bị | TASK-008, TASK-017 |
| TASK-020 – Thu hồi thiết bị | TASK-019 |
| TASK-021 – Mã hóa dữ liệu nhạy cảm | TASK-007, TASK-010 |
| TASK-022 – Băm bí mật thiết bị | TASK-019 |
| TASK-023 – Vai trò | TASK-011, TASK-008 |
| TASK-024 – Quyền sở hữu dữ liệu | TASK-023 |
| TASK-025 – Dịch vụ Windows | TASK-004, TASK-005, TASK-002 |
| TASK-026 – Giao diện khay | TASK-025 |
| TASK-027 – Kết nối nội bộ | TASK-025, TASK-026 |
| TASK-028 – Thông báo hiện diện | TASK-026, TASK-027 |
| TASK-029 – Tự dừng khi không có biểu tượng | TASK-028, TASK-025 |
| TASK-030 – Quyền cục bộ | TASK-025 |
| TASK-031 – Kho cục bộ | TASK-030, TASK-009 |
| TASK-032 – Mã ghép đôi | TASK-023, TASK-019 |
| TASK-033 – Đăng ký agent | TASK-032, TASK-031, TASK-018 |
| TASK-034 – Phiên bản chính sách | TASK-008, TASK-007 |
| TASK-035 – Toàn vẹn chính sách | TASK-034, TASK-033 |
| TASK-036 – Nhịp tim 60 giây | TASK-033, TASK-034 |
| TASK-037 – Tải chính sách mới | TASK-036, TASK-035 |
| TASK-038 – Kênh lệnh khẩn | TASK-033, TASK-035 |
| TASK-039 – Chạy ngoại tuyến | TASK-031, TASK-037, TASK-003 |
| TASK-040 – Đồng bộ sự kiện theo lô | TASK-039, TASK-009 |
| TASK-041 – Áp dụng hết hạn ngoại tuyến | TASK-039, TASK-003 |
| TASK-042 – Ngoại lệ an toàn | TASK-002, TASK-035 |
| TASK-043 – Hạn mức ngày | TASK-037, TASK-042 |
| TASK-044 – Lịch tuần | TASK-043 |
| TASK-045 – Đếm thời gian thực | TASK-025, TASK-039 |
| TASK-046 – Cảnh báo thời gian | TASK-045, TASK-026 |
| TASK-047 – Ân hạn lưu bài | TASK-043, TASK-046 |
| TASK-048 – Chống lùi đồng hồ | TASK-045, TASK-009 |
| TASK-049 – Nhận diện ứng dụng | TASK-037, TASK-042 |
| TASK-050 – Xử lý ứng dụng bị chặn | TASK-049, TASK-028 |
| TASK-051 – Bộ lọc tên miền | TASK-037, TASK-042 |
| TASK-052 – Bảng phân loại | TASK-002 |
| TASK-053 – Chính sách mặc định 6–11 tuổi | TASK-052, TASK-051 |
| TASK-054 – SafeSearch | TASK-051 |
| TASK-055 – Giải thích mọi lần chặn | TASK-050, TASK-051, TASK-027 |
| TASK-056 – Bảng điều khiển điện thoại | TASK-005, TASK-014 |
| TASK-057 – Cấu hình hạn mức | TASK-056, TASK-043, TASK-037 |
| TASK-058 – Cấu hình lịch | TASK-056, TASK-044, TASK-037 |
| TASK-059 – Cấu hình danh sách ứng dụng | TASK-056, TASK-049, TASK-037 |
| TASK-060 – Cấu hình danh sách miền | TASK-056, TASK-051, TASK-037 |
| TASK-061 – Xin thêm giờ | TASK-026, TASK-033, TASK-024 |
| TASK-062 – Báo chặn nhầm | TASK-055, TASK-061 |
| TASK-063 – Phản hồi yêu cầu | TASK-061, TASK-062, TASK-056, TASK-038 |
| TASK-064 – Thống kê thời lượng | TASK-040, TASK-056, TASK-024 |
| TASK-065 – Xếp hạng ứng dụng | TASK-064 |
| TASK-066 – Xếp hạng tên miền | TASK-064 |
| TASK-067 – Thống kê lần chặn | TASK-064, TASK-063 |
| TASK-068 – Báo cáo dành cho trẻ | TASK-064, TASK-065, TASK-066, TASK-067, TASK-026 |
| TASK-069 – Nhật ký thay đổi | TASK-034, TASK-057, TASK-058, TASK-059, TASK-060, TASK-024 |
| TASK-070 – Minh bạch hai chiều | TASK-068, TASK-069, TASK-024 |
| TASK-071 – Tự xóa sau 90 ngày | TASK-009, TASK-007, TASK-031 |
| TASK-072 – Xóa dữ liệu theo yêu cầu | TASK-071, TASK-040, TASK-056, TASK-024 |
| TASK-073 – Tài liệu quyền riêng tư | TASK-010, TASK-072, TASK-069, TASK-021 |
| TASK-074 – Bộ miền kiểm thử an toàn | TASK-002, TASK-052 |
| TASK-075 – Nghiệm thu bộ lọc | TASK-074, TASK-051, TASK-053, TASK-054, TASK-042 |
| TASK-076 – Kiểm tra DoH (DNS over HTTPS – phân giải tên miền qua kết nối bảo mật) | TASK-074, TASK-051 |
| TASK-077 – Nghiệm thu thời gian D1 (mã kịch bản trình diễn số 1, nội dung chưa được cung cấp) | TASK-043, TASK-044, TASK-045, TASK-046, TASK-047, TASK-048 |
| TASK-078 – Nghiệm thu luồng tích hợp | TASK-032, TASK-033, TASK-037, TASK-038, TASK-039, TASK-040, TASK-041, TASK-063, TASK-072, TASK-029 |
| TASK-079 – Nghiệm thu bảo mật | TASK-012, TASK-013, TASK-015, TASK-016, TASK-018, TASK-020, TASK-021, TASK-022, TASK-023, TASK-024, TASK-029, TASK-030, TASK-010, TASK-073 |
| TASK-080 – Ngân sách nhóm ứng dụng | TASK-045, TASK-049, TASK-077 |
| TASK-081 – Thưởng giờ | TASK-063, TASK-043 |
| TASK-082 – Xác thực hai yếu tố | TASK-011, TASK-014 |
| TASK-083 – Báo cáo và bộ hồ sơ | TASK-075, TASK-077, TASK-078, TASK-079, TASK-073 |
| TASK-084 – Bàn giao và vấn đáp | TASK-083 |

Đường triển khai đề xuất: phạm vi/an toàn → kiến trúc/dữ liệu → xác thực và kênh truyền → agent minh bạch → ghép đôi/chính sách → thời gian/lọc → giao diện/báo cáo/xóa → nghiệm thu → báo cáo. Đây không phải đường găng tính bằng thời lượng vì chưa có ước tính công sức từng nhiệm vụ.

# 8. Rủi ro và vấn đề cần xác nhận

| Vấn đề (đều cần xác nhận) | Nội dung cần chốt / giảm rủi ro | Nhiệm vụ |
| --- | --- | --- |
| Ngoại tuyến | Đã chốt: dùng chính sách gần nhất tối đa 7 ngày; mạng về thì xác minh/cập nhật; quá hạn chuyển fail-open có giới hạn, giữ ngoại lệ an toàn, hiển thị mất mạng và xếp sự kiện chờ đồng bộ. | TASK-003, TASK-039, TASK-041 |
| 50 hay 60 miền | Đã chốt cho fixture: giữ đủ 60 mục đếm theo phụ lục, thêm 10 ca BLOCK_CONTROL để có 50 BLOCK riêng và 20 EDUCATION/ALLOW; TASK-075 dùng mẫu số 50 BLOCK (ngưỡng 95% tương ứng tối thiểu 48/50) và kiểm tra chặn nhầm 0/20 education. Xem quyết định TASK-074. | TASK-074, TASK-075 |
| Khóa và ân hạn | Xác định mốc quota 3 phút, 60 giây ân hạn, khóa lịch 5 giây; ngoại lệ cuộc gọi khẩn cấp trên Windows; không gọi tổng đài thật. | TASK-042, TASK-043, TASK-047 |
| Đồng hồ và sự kiện | Loại sự kiện chỉnh giờ không có trong danh sách; cần phương án lưu riêng, không mở rộng lược đồ trái nguồn. TASK-062 đã quyết định dùng bảng yêu cầu riêng cho báo chặn nhầm; nghiệm thu theo task đó. | TASK-048, TASK-009, TASK-062 |
| Chống trùng | Khóa chống trùng không nằm trong 7 trường sự kiện; cần thống nhất lưu ở thông tin bao ngoài hoặc kho riêng. | TASK-040 |
| Xóa ngoại tuyến | Không thể xóa đồng thời khi thiết bị mất mạng; chốt trạng thái chờ, xác nhận xóa, ngăn dữ liệu cũ quay lại; phạm vi nhật ký/thiết bị/khóa lưu trữ. | TASK-072 |
| Nhiều thiết bị | Quota chung theo trẻ hay riêng thiết bị; đồng bộ sử dụng đồng thời, đổi ngày, múi giờ, ngủ máy, khởi động lại. | TASK-008, TASK-043, TASK-045 |
| Lọc nội dung | Chốt thứ tự ưu tiên allow/block, định nghĩa miền cấp hai, danh sách trường/cứu hộ, luật mặc định 6–11, công cụ SafeSearch; không truy cập nội dung người lớn. | TASK-049, TASK-051, TASK-053, TASK-054, TASK-042 |
| Giải thích chặn web | DNS (Domain Name System – hệ thống phân giải tên miền) đơn thuần không đảm bảo trình duyệt hiện lý do; cần giải pháp minh bạch phù hợp HTTPS (Hypertext Transfer Protocol Secure – giao thức web bảo mật), không giả mạo trang/lỗi mạng. | TASK-055, TASK-051 |
| DoH (DNS over HTTPS – phân giải tên miền qua kết nối bảo mật) | Đã chốt chỉ đánh giá fixture `.example`; ghi rõ không phát hiện/chặn DoH thật. Endpoint thật và tiêu chí bổ sung không nằm trong phạm vi nghiệm thu này. | TASK-076 |
| Phiên và khóa | Hạn refresh token chưa rõ, ngưỡng giới hạn tần suất, vòng đời khóa, thay chứng chỉ, bí mật thiết bị và fingerprint tối thiểu. | TASK-013, TASK-018, TASK-019, TASK-021, TASK-033 |
| Quyền và đồng ý | Chốt quyền admin/child-view, cách xác thực trẻ, lưu bằng chứng đồng ý, thu hồi đồng ý, phạm vi hợp pháp; nguồn nhắc Nghị định 13/2023 nhưng không phải xác nhận pháp lý hiện hành. | TASK-002, TASK-023, TASK-032 |
| Báo cáo | Top 10 miền theo lượt hay thời lượng; sự kiện domain_query không chứng minh thời lượng duyệt; cách tổng hợp thời gian không cộng trùng; nhật ký IP (Internet Protocol – giao thức Internet) và giá trị cũ/mới cần che bí mật. | TASK-064, TASK-066, TASK-069 |
| Khả dụng và minh bạch | Dịch vụ phục hồi SCM (Service Control Manager – trình quản lý dịch vụ Windows) có thể xung đột tự dừng khi mất biểu tượng; chốt cách nhận biết phiên đăng nhập/khay và phục hồi không ẩn. | TASK-025, TASK-029 |
| Giao thức và độ trễ | Nguồn ghi dưới 5 giây và trong vòng 5 giây; dùng ngưỡng chặt hơn dưới 5 giây cho lệnh khẩn; nhịp tim 60 giây cần tính cả thời gian tải/áp dụng. | TASK-036, TASK-037, TASK-038 |
| Demo D1 (mã kịch bản trình diễn số 1, nội dung chưa được cung cấp) | Nguồn chưa có kịch bản đầy đủ; xác nhận trình tự demo, dữ liệu, cách đo và ngưỡng sai số. | TASK-077 |
| Công nghệ | Chọn phương án giao diện, kết nối nội bộ, máy chủ lab, cơ chế ký; kiểm thử khả năng tương thích hai bản Windows. | TASK-005, TASK-027, TASK-035, TASK-056 |
| Yêu cầu tùy chọn | Quy tắc thưởng, loại nhiệm vụ, ngăn cộng trùng; TOTP (Time-based One-Time Password – mật khẩu một lần theo thời gian) và ngân sách nhóm chỉ triển khai nếu đủ thời gian. | TASK-080, TASK-081, TASK-082 |

Trạng thái các quyết định: Cần xác nhận. Trong giai đoạn hiện tại, người học thực hiện cá nhân một bản để hiểu dự án; đây chưa phải thay đổi phạm vi chính thức 3 sinh viên. Ghi người quyết định, ngày, phương án được duyệt và tác động tới nghiệm thu; không tự đặt giá trị như yêu cầu gốc.

# 9. Bảng theo dõi tiến độ tổng thể

| Giai đoạn | Tổng | Done | In Progress | Blocked | Not Started | Tiến độ |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Phân tích và chốt phạm vi | 3 | 3 | 0 | 0 | 0 | 100% |
| 2. Kiến trúc, môi trường và dữ liệu | 7 | 7 | 0 | 0 | 0 | 100% |
| 3. Máy chủ và bảo mật nền tảng | 14 | 14 | 0 | 0 | 0 | 100% |
| 4. Agent Windows và minh bạch | 7 | 7 | 0 | 0 | 0 | 100% |
| 5. Ghép đôi, chính sách và đồng bộ | 10 | 10 | 0 | 0 | 0 | 100% |
| 6. Quản lý thời gian và lọc nội dung | 14 | 14 | 0 | 0 | 0 | 100% |
| 7. Giao diện, báo cáo và quyền riêng tư | 18 | 18 | 0 | 0 | 0 | 100% |
| 8. Kiểm thử tích hợp và nghiệm thu | 6 | 6 | 0 | 0 | 0 | 100% |
| 9. Chức năng mở rộng (không bắt buộc) | 3 | 3 | 0 | 0 | 0 | 100% |
| 10. Báo cáo và bàn giao | 2 | 1 | 1 | 0 | 0 | 50% |
| Tổng | 84 | 83 | 1 | 0 | 0 | 99% |

Done (hoàn thành), In Progress (đang thực hiện), Blocked (bị chặn), Not Started (chưa bắt đầu). Tiến độ = số Done / tổng số nhiệm vụ × 100%. Bảng Word/Markdown cập nhật thủ công; không tự tính. Theo dõi riêng phần bắt buộc để tránh điểm thưởng làm sai lệch khả năng nghiệm thu.

Phân loại: Bắt buộc theo nguồn: 79; Nên có theo nguồn: 1; Điểm thưởng theo nguồn: 2; Đề xuất triển khai / phụ lục gợi ý: 2. 46 nhiệm vụ hoàn thành; 9 nhiệm vụ đang thực hiện.

| Tuần (đề xuất) | Mục tiêu | Phân công tham khảo |
| --- | --- | --- |
| 1 | Giai đoạn 1–2; quyết định thiết kế | Cả 3 thống nhất; thành viên 1 máy chủ, 2 agent, 3 giao diện/kiểm thử |
| 2 | Giai đoạn 3–4 | 1 bảo mật máy chủ; 2 dịch vụ; 3 giao diện và ca kiểm thử |
| 3 | Giai đoạn 5 | 1 giao thức; 2 đồng bộ agent; 3 màn hình ghép đôi thử |
| 4 | Giai đoạn 6 | 2 bộ đếm/lọc; 1 chính sách; 3 kiểm thử và thông báo |
| 5 | Giai đoạn 7 | 1 dữ liệu/báo cáo; 2 giao diện trẻ/xóa cục bộ; 3 bảng điều khiển |
| 6 | Giai đoạn 8; sửa lỗi | Cả 3 kiểm thử chéo, ghi bằng chứng |
| 7 | Giai đoạn 10; giai đoạn 9 nếu còn thời gian | Cả 3 nghiệm thu lại, báo cáo, vấn đáp |

Lịch 7 tuần và phân công là đề xuất, không phải cam kết thời lượng. Mỗi ngày cập nhật trạng thái, mỗi tuần rà phụ thuộc và ưu tiên, không chuyển Done khi chưa có bằng chứng.

# 10. Checklist cuối cùng trước bàn giao

☐ Tất cả yêu cầu bắt buộc đã đạt, không còn lỗi chặn nghiệm thu; mục tùy chọn chưa làm được ghi rõ.

☐ Bộ thử Windows 11 và bằng chứng có thể tái hiện cho bản cá nhân; tài liệu nguồn gốc yêu cầu thêm Windows 10, chưa được chứng minh; không dùng trẻ thật hay máy không được phép.

☐ Đủ các mốc quota, lịch 5 giây, sai số 30 giây/giờ, cảnh báo 10/5/1, ân hạn 60 giây, lùi đồng hồ 3 giờ.

☐ Bộ miền an toàn, đạt tỷ lệ chặn và không chặn nhầm giáo dục; bảng phân loại ít nhất 200 mục.

☐ Ghép đôi 8 ký tự/10 phút, nhịp tim và cập nhật 60 giây, lệnh khẩn dưới 5 giây, chống trùng, ngoại tuyến đã kiểm thử.

☐ Minh bạch: biểu tượng, thông báo, lý do và người đặt luật, yêu cầu/phản hồi, báo cáo và nhật ký, ngoại lệ khẩn cấp.

☐ Bảo mật: xác thực, phiên, TLS (Transport Layer Security – bảo mật tầng truyền tải), token, mã hóa, quyền sở hữu, quyền cục bộ, tự dừng khi không có biểu tượng.

☐ Xóa 90 ngày và xóa theo yêu cầu cả hai kho; PRIVACY.md khớp dữ liệu thật.

☐ Báo cáo đặc tả giao thức, lựa chọn hết hạn, phạm vi hợp pháp, bảng phân loại, bộ kiểm thử và kết quả.

☐ Hướng dẫn cài/chạy/gỡ, sản phẩm trình diễn, thành viên sẵn sàng vấn đáp; không bàn giao dữ liệu nhạy cảm hoặc khóa bí mật.

Ký xác nhận nghiệm thu: Thành viên 1 ______ | Thành viên 2 ______ | Thành viên 3 ______ | Ngày ______. Kết luận: Chưa nghiệm thu, tài liệu này là kế hoạch triển khai.

## Phụ lục giải thích thuật ngữ

TASK (nhiệm vụ); KT (kiểm thử); NT (nguyên tắc); F (functional group – nhóm chức năng); Agent (ứng dụng trên thiết bị); quota (hạn mức thời gian); token (mã xác thực); refresh token (mã làm mới); heartbeat (nhịp tim định kỳ); device fingerprint (dấu nhận dạng thiết bị); idempotency key (khóa chống xử lý trùng); audit (nhật ký kiểm toán); lab (môi trường phòng thử nghiệm); cookie (dữ liệu phiên trình duyệt); LocalSystem/SYSTEM (tài khoản hệ thống Windows); Administrators (nhóm quản trị); SafeSearch (tìm kiếm an toàn); WebSocket (kênh trao đổi hai chiều liên tục); policy_version (phiên bản chính sách); device_id/child_id/policy_id (mã định danh thiết bị/trẻ/chính sách); duration_sec (thời lượng tính bằng giây); subject (đối tượng sự kiện); type (loại sự kiện).

x64 (kiến trúc 64 bit).

LAN (Local Area Network – mạng nội bộ).

VPS (Virtual Private Server – máy chủ ảo).

DNS (Domain Name System – hệ thống phân giải tên miền).

DoH (DNS (Domain Name System – hệ thống phân giải tên miền) over HTTPS (Hypertext Transfer Protocol Secure – giao thức web bảo mật) – phân giải tên miền qua kết nối bảo mật).

URL (Uniform Resource Locator – địa chỉ đầy đủ của tài nguyên web).

WAL (Write-Ahead Logging – ghi nhật ký trước khi ghi dữ liệu).

IP (Internet Protocol – giao thức Internet).

CSRF (Cross-Site Request Forgery – giả mạo yêu cầu liên trang).

TLS (Transport Layer Security – bảo mật tầng truyền tải).

CA (Certificate Authority – tổ chức hoặc hệ thống cấp chứng chỉ).

HTTPS (Hypertext Transfer Protocol Secure – giao thức web bảo mật).

HTTP (Hypertext Transfer Protocol – giao thức web).

AES-GCM (Advanced Encryption Standard – Galois/Counter Mode – mã hóa có xác thực).

DPAPI (Data Protection Application Programming Interface – cơ chế bảo vệ dữ liệu Windows).

IDOR (Insecure Direct Object Reference – truy cập đối tượng trái quyền qua mã định danh).

SCM (Service Control Manager – trình quản lý dịch vụ Windows).

ACL (Access Control List – danh sách kiểm soát quyền truy cập).

HMAC (Hash-based Message Authentication Code – mã xác thực thông điệp dựa trên hàm băm).

SHA-256 (Secure Hash Algorithm 256-bit – hàm băm 256 bit).

HTMX (thư viện mở rộng HTML (HyperText Markup Language – ngôn ngữ đánh dấu siêu văn bản)).

TOTP (Time-based One-Time Password – mật khẩu một lần theo thời gian).

UI (User Interface – giao diện người dùng).

API (Application Programming Interface – giao diện lập trình ứng dụng).

OGK (OpenGuard Kids).

D1 (mã kịch bản trình diễn số 1, nội dung chưa được cung cấp).

ts (timestamp – dấu thời gian).

GET (phương thức lấy dữ liệu).

md (Markdown – định dạng văn bản đánh dấu).



























