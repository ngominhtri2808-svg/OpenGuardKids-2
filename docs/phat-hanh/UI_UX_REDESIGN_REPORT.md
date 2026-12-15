# Báo cáo nâng cấp UI/UX OpenGuard Kids

Lượt Cyber Security Premium cuối ngày 13/12/2026 có biên bản riêng với phạm vi, kiểm thử và bộ cài x64. [Xem biên bản](../../evidence/cyber-security-ui-20261213.md)

Ngày 13/12/2026. Trạng thái ghi theo bốn mức: PASS, FAIL, NOT RUN, BLOCKED.

## 1. Kết luận

- **Đã xong trong mã nguồn:** toàn bộ trang phụ huynh, trang trẻ em, trang đăng nhập/đăng ký/xác thực hai bước và Tray Windows dùng một hệ giao diện mới.
- **Đã kiểm:** hồi quy 81 PASS, 0 FAIL, 2 NOT RUN trong 83 bài; đi hết luồng phụ huynh trên backend thật với CSDL tạm, 60/60 bước đạt.
- **Đã cài trên VM lab ngày 13/12, lúc 12:43 và 12:51:** Tray mới chạy, giữ ghép đôi (mục 8).
- **Chưa kiểm:** thao tác của phụ huynh trên backend lab 18444, điện thoại thật, trình đọc màn hình, trình duyệt khác Edge.
- **Chưa phát hành:** bộ cài sạch `dist/OpenGuardKids-Agent-Lab-Setup.exe` vẫn là bản cũ. Chỉ gói cập nhật VM đã làm lại.

API, CSDL, xác thực, phân quyền, chính sách và IPC không bị sửa. Không thêm dependency, không đổi framework.

## 2. Trước khi sửa

Dự án dùng FastAPI, Jinja2, CSS và JavaScript thuần; Tray dùng Tkinter và pywin32. Các vấn đề tìm thấy:

| Nhóm | Vấn đề |
| --- | --- |
| Kiểu dáng | Mỗi template có khối `<style>` riêng, cộng `app.css` và `family.css` ghi đè nhau bằng 77 lần `!important`. Nhiều gradient, nền mờ, emoji thay biểu tượng. |
| Chế độ tối | JavaScript quét và đổi màu từng phần tử. |
| Cấu trúc | Menu của dashboard là bản sao riêng; mã gọi API, đầu trang, hình minh hoạ lặp ở nhiều trang. |
| Thao tác | Dùng hộp `confirm`/`prompt` của trình duyệt. Chỉ dashboard có nút đăng xuất. |
| Nút sai hoặc giả | "Ghi nhớ đăng nhập" không có tác dụng. "Quên mật khẩu?" dẫn tới ghi chú HTTPS không liên quan. Trang demo có nút không làm gì. |
| Lỗi hiển thị | `/auth/totp` trên backend thật in nguyên thẻ Jinja ra màn hình. |
| Tray | Dùng biểu tượng mặc định của Windows, mờ khi màn hình phóng 125–200%, cửa sổ nhập mã có kích thước cố định. |

## 3. Định hướng mới

- **Phụ huynh:** nền trung tính, một màu chính xanh ngọc. Màu đỏ, vàng, xanh lá chỉ dùng cho trạng thái. Việc cần xử lý nằm trên cùng.
- **Trẻ em:** bộ màu xanh dương riêng, chữ lớn hơn, câu ngắn. Trang giải thích lý do và cách hỏi lại, không dùng giọng trách phạt.
- **Một nguồn duy nhất:** 105 biến màu, chữ, khoảng cách, bo góc nằm ở `static/css/tokens.css`. Không còn khối `<style>` trong template.
- **Phông chữ:** phông hệ thống Windows, không tải từ ngoài.

## 4. Màn hình đã nâng cấp

| Khu vực | Màn hình |
| --- | --- |
| Tài khoản | Đăng nhập, đăng ký, xác thực hai bước |
| Phụ huynh | Tổng quan, hạn mức, lịch tuần, ứng dụng, trang web, yêu cầu, báo chặn nhầm, nhiệm vụ thưởng, thời lượng, ứng dụng dùng nhiều, trang web mở nhiều, lần chặn, nhật ký |
| Trẻ em | Báo cáo của em, luật đã thay đổi |
| Tray Windows | Cửa sổ chính (thời gian còn lại, xin thêm 15 phút, báo chặn nhầm), cửa sổ lý do bị chặn, báo cáo của em, hộp nhập mã tắt, biểu tượng khay |
| Demo | Trang mục lục, trang hạn mức demo |

Dashboard chỉ hiện dữ liệu backend có thật: kết nối, thời gian hôm nay, thời gian còn lại, yêu cầu chờ, thiết bị, khoá trò chơi, mã thoát.

## 5. Thành phần mới

- `templates/_parent_base.html`: khung chung của trang phụ huynh.
- `templates/_ui.html`: biểu tượng, trạng thái trống, số bản cài đặt, tab báo cáo.
- `static/js/ui.js`: gọi API kèm CSRF, dịch lỗi sang câu dễ hiểu, hộp xác nhận, thông báo nổi, chế độ tối, báo chưa lưu.
- `static/js/shell.js`: menu trượt trên điện thoại, thu gọn menu, đổi hồ sơ trẻ, đăng xuất, báo mất mạng.
- `static/js/dashboard.js`: thao tác trên trang tổng quan.
- `static/icons.svg`, `favicon.svg`, `family-art.svg`, `app/openguard.ico`.

Xoá hồ sơ phải gõ `XOA`. Từ chối yêu cầu phải xác nhận, và ô được chọn sẵn là "Huỷ".

## 6. Tệp đã thay đổi

- **Sửa:** mọi tệp trong `templates/`, `static/js/notify.js`, `app/tray_agent.py` (chỉ phần hiển thị), `app/dashboard_demo.py` (thêm đăng xuất cho bản demo), `scripts/build_agent_package.py` (thêm biểu tượng vào gói), `README.md`, `PRIVACY.md`, `PROGRESS.md`.
- **Sửa bài kiểm thử:** `verify_parent_navigation.py`, `verify_domain_visits.py`, `verify_task080_portal_reload.py`. Chỉ đổi tên tệp, tên class và chuỗi nguồn được tìm; điều kiện "script không gọi `fetch`" đổi thành "chỉ `OGK.api` được gửi", vì phần gọi API đã gom về một chỗ. Có thêm bài so menu của trang xác thực hai bước với menu chung.
- **Thêm:** `static/css/tokens.css`, `parent.css`, `child.css` và các tệp ở mục 5.
- **Xoá sau khi xác nhận không còn nơi dùng:** `static/css/app.css`, `family.css`, `static/js/family.js`, `child-switch.js`.
- **Sửa hiển thị Tray sau khi thử trên VM:** `app/tray_agent.py`, `scripts/install_agent.ps1`, `scripts/uninstall_agent.ps1`, `scripts/verify_task026_tray_ui.py`.
- **Bản trước khi sửa:** `.backup/ui-redesign-before-20261213/` và `.backup/tray-fixes-before-20261213/`.

Chạy hồi quy cũng ghi lại hai tệp kết quả `evidence/TASK-075-domain-results.json` và `evidence/TASK-079-security-verification.json`.

## 7. Kết quả kiểm thử

| Hạng mục | Kết quả |
| --- | --- |
| Hồi quy `scripts/verify_*.py` | 81 PASS, 0 FAIL, 2 NOT RUN. Lượt đầu 78 PASS; `domain_visits` và `task080_portal_reload` trượt, sau khi sửa thì chạy lại riêng đạt. `078_https_link` chạy sau với backend lab, đạt. |
| Backend thật, CSDL tạm, loopback | PASS 60/60: đăng ký, sai mật khẩu, đăng nhập, tạo hồ sơ, duyệt và từ chối, đổi tên máy, mã thoát, lưu rồi tải lại hạn mức/lịch/trang web/ứng dụng, khoá trò chơi, xác thực hai bước, chế độ trẻ xem, đăng xuất, chặn trang khi đã đăng xuất. |
| Tương tác trên bản demo | PASS 43/43: hộp thoại, phím Esc và mũi tên, kéo tô lịch, menu trượt, mất mạng, dữ liệu nhập sai, chế độ tối. |
| Bố cục 21 đường dẫn × 8 chiều rộng | PASS ở 1280, 1366, 1920, 2560, 1024, 768, 390, 360: không tràn ngang, không lỗi console, đủ nhãn, đủ tương phản, nút đủ lớn trên điện thoại. Chế độ tối đo ở 1366 và 390. |
| Tray, dữ liệu giả, phóng 100% và 150% | PASS trên máy phát triển: không cắt chữ. |
| Đóng gói ZIP và EXE vào thư mục tạm | PASS. Chưa chạy bộ cài. |

NOT RUN trong hồi quy: `031_service_store`, `032_http_csrf`.

Dự án không có TypeScript, linter hay bước build frontend, nên không có kết quả cho các mục đó.

## 8. Kiểm trên VM lab

Cài hai lượt. Gói đang chạy trong VM là lượt 2.

| Lượt | Gói trong `dist/vm-acceptance-20261211-002500/` | SHA-256 | Checkpoint trước khi cài |
| --- | --- | --- | --- |
| 1, 12:43 | `ui-redesign/` | `28D91C50EBE26159B17F47F16B410A5DE5FFCDB58C4CA02B2F58C48920C78FFB` | `Before ui-redesign upgrade 2026-12-13` |
| 2, 12:51 | `ui-tray-fixes/` | `A54A0E1871BD8E9E70E3E3CD0968D1520C0E04277AEA8E9C5F0CE9FD67431E02` | `Before ui-tray-fixes upgrade 2026-12-13` |

Kết quả lượt 1:

| Bước | Kết quả |
| --- | --- |
| Cài cập nhật | PASS: mã thoát 0, giữ ghép đôi, service chạy, DNS lọc web `127.0.0.1` |
| Kết nối lại backend 18444 | PASS: WebSocket, heartbeat, chính sách v11 |
| Biểu tượng khay và cửa sổ chính | PASS |
| Báo cáo của em, ô báo chặn nhầm, hộp nhập mã tắt | PASS khi mở xem; không gửi dữ liệu, không nhập mã |
| Mở `game-lab` khi đang khoá trò chơi | PASS: trò chơi bị đóng, có cửa sổ lý do và thông báo Windows |
| Đồng hồ đếm giờ, gửi xin thêm giờ, khởi động lại VM với bản mới | NOT RUN |

Lượt 1 lộ ba lỗi hiển thị. Đã sửa và kiểm lại ở lượt 2:

| Lỗi | Cách sửa | Kết quả trên VM |
| --- | --- | --- |
| Thanh tác vụ hiện biểu tượng Python | Tray khai báo danh tính ứng dụng `OpenGuardKids.Tray` | PASS |
| Thông báo Windows ghi nguồn `NotifyIconGeneratedAumid_…` | Bộ cài đăng ký tên và biểu tượng trong `HKLM\SOFTWARE\Classes\AppUserModelId`; trình gỡ xoá mục này | PASS: hiện "OpenGuard Kids" kèm biểu tượng |
| Cửa sổ "Báo cáo của em" bị thanh tác vụ che | Chiều cao giới hạn theo màn hình | PASS |

Lượt 2 cũng giữ ghép đôi, service chạy, DNS `127.0.0.1`, agent kết nối lại backend và chặn `game-lab`. Gỡ cài đặt trên VM với bản này: NOT RUN.

Chưa kiểm chứng:

- Phụ huynh đăng nhập và thao tác trên backend lab 18444 với giao diện mới. Mới kiểm trang đăng nhập và kết nối của agent.
- Điện thoại thật, Chrome, Firefox, Safari.
- Trình đọc màn hình. Mới kiểm nhãn, thứ tự phím và tương phản.
- Kéo cửa sổ Tray giữa hai màn hình có mức phóng khác nhau. Tray lấy mức phóng của màn hình chính.

## 9. Chức năng chưa có ở backend

Giao diện không dựng nút giả cho các mục này:

- Khôi phục mật khẩu. "Quên mật khẩu?" nằm dưới ô mật khẩu và hướng dẫn nhờ người cài máy chủ đặt lại (`python -m app.parent_account_admin --reset-password`, xem `README.md`).
- Mã khôi phục cho xác thực hai bước. Trang có cảnh báo trước khi bật.
- Đổi mật khẩu, xoá tài khoản phụ huynh, đổi tên hồ sơ trẻ.
- Trung tâm thông báo và "hoạt động gần đây" trên dashboard. Phụ huynh xem ở trang Yêu cầu, Lần chặn và Nhật ký.

Không phát hiện lỗi backend mới trong phạm vi đã kiểm.

## 10. Việc tiếp theo

1. Làm lại bộ cài sạch rồi cập nhật phiếu TASK-084.
2. Thử trên một điện thoại Android và một iPhone.
3. Làm mã khôi phục xác thực hai bước trước khi cho người dùng ngoài lab.
