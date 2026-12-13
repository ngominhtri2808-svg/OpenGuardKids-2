# Bàn giao OpenGuard Kids trên Windows 11 lab

> Bộ cài đóng gói lại tối 12/12/2026. Bản cùng mã đã nâng cấp và chạy trên VM ([kết quả](assignment-gaps-20261212.md)); bộ cài sạch đã được người phát triển cài thử trên VM ngày 13/12/2026 (PASS). TASK-084 vẫn cần một người độc lập chạy.

Bản lab Windows 11 x64, cập nhật 13/12/2026. **Người chạy độc lập dùng [phiếu chạy và mẫu biên bản](TASK-084-independent-run.md)** — có đủ thông số, lệnh và bảng điền kết quả. Gói nâng cấp mới nhất cho VM đã ghép lượt 18444: `dist/vm-acceptance-20261211-002500/ui-tray-fixes/OpenGuardKids-Prepared-VM-Setup.exe`, SHA-256 `A54A0E1871BD8E9E70E3E3CD0968D1520C0E04277AEA8E9C5F0CE9FD67431E02`; gồm chặn mọi ứng dụng của trẻ, lọc theo nhóm, cửa sổ giải thích, DNS lọc web tự bật, báo cáo tên miền từ agent, thưởng giờ trong service, nút báo hoàn thành nhiệm vụ, proxy DNS trả địa chỉ SafeSearch và chuyển TCP→UDP cho resolver chỉ có UDP, Tray một phiên, Tray hiện kết quả duyệt/từ chối nhiệm vụ, giao diện Tray mới. Gói chưa ký số, đã qua `verify_prepared_setup.py`; **đã cài trong VM** ngày 13/12/2026 lúc 12:51, exit 0, giữ ghép đôi. Bộ cài sạch chung: `dist/OpenGuardKids-Agent-Lab-Setup.exe`, SHA-256 `25ED1481E3F3CD45A1BEBFBDE63CC57E054AEB44CAA88D32B2159498D94022BD` (ZIP `010EE79DE086E5AD2A35E837307BBD1EA53BD24E9204325431EC431F6BD30FF5`). [Tiến độ](../PROGRESS.md)

## Cài, sử dụng và gỡ

1. Chuẩn bị VM có checkpoint và môi trường Python Windows x64 với Tkinter. Khởi động backend HTTPS bằng script của lượt lab với đúng bộ khóa và SQLite. Giữ khóa máy chủ, mã ghép đôi và mật khẩu ngoài gói bàn giao. [Khởi động backend](../LAB_WINDOWS_VM.md)
2. Mở trang đăng ký của backend qua HTTPS và tạo tài khoản phụ huynh dành riêng cho lab. Tạo hồ sơ trẻ bằng dữ liệu tổng hợp. Đối với cài sạch, đặt quota, xác nhận đồng ý ghép và nhập mã một lần vào bộ cài trong guest. Với VM đã ghép, dùng gói cập nhật cùng máy chủ và tài khoản lab. [Cài mới và ghép đôi](../README.md#cài-và-chạy-bản-tích-hợp-trong-lab)
3. Mở tray trong phiên người dùng chuẩn. Trong PowerShell Administrator của guest, khởi động `OpenGuardKidsLearningService`. Đối chiếu đồng hồ tray, policy version và thiết bị trên dashboard. Thử **Xin thêm 15 phút** rồi duyệt ở dashboard, hoặc gửi miền thử `review.example` và duyệt báo cáo. Với thưởng giờ: tạo nhiệm vụ 15 phút ở trang **Nhiệm vụ và thưởng giờ**, bấm **Con đã làm xong nhiệm vụ** trên Tray, duyệt, rồi xác nhận thời gian còn lại tăng 15 phút đúng một lần. Ghi phiên bản gói, mốc giờ, kết quả và người kiểm tra. [Ca tích hợp](TASK-078-integration-acceptance.md)
DNS lọc web tự bật khi trẻ đăng nhập và Tray hoạt động, tự trả DNS cũ khi dừng service hoặc gỡ; không cần chạy `lab_dns.ps1` bằng tay. Kiểm bằng `nslookup blocked-demo.example` sau khi phụ huynh thêm miền này vào danh sách chặn. [DNS và SafeSearch](TASK-054-safe-search-verification.md)
4. Khi gỡ, thoát tray và dùng `uninstall_agent.ps1` theo README trong VM. Nếu đã áp DNS thử, kiểm tra DNS IPv4 trở về cấu hình cũ. Gỡ service giữ lại dữ liệu làm bằng chứng. Thử chức năng xóa bằng một hồ sơ tổng hợp riêng khi Agent có thể kết nối lại. [Gỡ và khôi phục DNS](../LAB_WINDOWS_VM.md)

## Kịch bản trình bày cá nhân

- Mở dashboard và tray để chỉ ra dữ liệu đang hiển thị và dấu hiệu thiết bị đã ghép đôi.
- Đổi quota hoặc duyệt một yêu cầu thử. Giải thích việc cache policy có chữ ký, ACK và khóa chống cấp trùng khi lệnh được gửi lại.
- Dùng biên bản để trình bày kết quả kết nối lại, báo chặn nhầm và service tự dừng. Phân biệt phép đo trên VM với mô phỏng D1 và DNS.
- Nêu dữ liệu hệ thống lưu, ai có thể xem, giới hạn 90 ngày và trạng thái chờ xóa khi thiết bị offline. Trình bày D1 đã được ký theo runbook (khóa ứng dụng theo policy, không khóa toàn phiên Windows). Kết quả VM 11–12/12: DNS hệ thống và SafeSearch trên trình duyệt, thưởng giờ một lần, watchdog SCM 31,6 giây. INT-06 xóa dữ liệu trên VM PASS. Thực thi luật khi offline (INT-04) PASS. TASK-078 Done (12/12/2026). Mục còn mở: Windows 10 (ngoài cổng Done bản cá nhân).

## Xác nhận bàn giao

Đã xác minh mã băm bộ cài và các liên kết nội bộ. Sau khi khởi động lại backend bằng khóa lab đã có, health, đăng nhập và đăng ký trả HTTP 200. Tài khoản tổng hợp hiện có đăng nhập thành công và dashboard hiển thị hồ sơ Windows acceptance.

Người chạy độc lập ghi máy thử, phiên bản hệ điều hành, mã băm bộ cài, giờ và kết quả từng bước. Cần thực hiện cài sạch, chạy dashboard và tray, sau đó gỡ service trong VM lab. Lượt chạy độc lập và xác nhận bàn giao còn chờ: người chạy điền biên bản trong [TASK-084-independent-run.md](TASK-084-independent-run.md), chủ dự án ký xác nhận. [Báo cáo kỹ thuật](TASK-083-project-report.md) · [Checklist](../Checklist_OpenGuard_Kids.md)
