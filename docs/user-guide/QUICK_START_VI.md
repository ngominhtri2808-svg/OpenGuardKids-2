# Bắt đầu nhanh với OpenGuard Kids

Dành cho Windows 11 x64 trong VM thử nghiệm đã chuẩn bị, có người vận hành cung cấp Backend HTTPS. Chỉ dùng tên, email, ứng dụng và dữ liệu tổng hợp.

1. **Trên máy phụ huynh**, mở địa chỉ HTTPS đã nhận. [Tạo tài khoản và đăng nhập](USER_GUIDE_VI.md#đăng-ký-và-đăng-nhập). Bạn sẽ thấy **Tổng quan gia đình**.
2. **Tạo hồ sơ trẻ**, đặt [hạn mức và lịch](USER_GUIDE_VI.md#làm-việc-trên-dashboard), rồi bấm **Cài lên máy của …** ở đúng thẻ của trẻ.
3. **Trên máy trẻ**, mở địa chỉ tải trên trang, giải nén đủ ba tệp và chạy EXE lab. Chọn đúng tài khoản Windows chuẩn, so mã chứng chỉ và nhập mã ghép một lần khi được hỏi. [Các bước cài đầy đủ](INSTALLATION_GUIDE_VI.md#b-cài-agent-trên-máy-trẻ-từ-trang-tải-lab)
4. **Khởi động lại VM** rồi đăng nhập tài khoản trẻ. Mở OpenGuard cạnh đồng hồ. Trên Dashboard, tải lại trang. Tìm máy mới, **Vừa liên lạc**, phiên bản quy tắc và thời gian còn lại tương ứng trên Tray.
5. **Thử một thay đổi**. Tăng hạn mức vài phút, lưu và đợi Tray cập nhật. Từ Tray bấm **Xin thêm 15 phút**, sau đó xử lý ở **Chờ bạn duyệt**. Xác nhận kết quả trên cả hai máy rồi trả lại cấu hình thử.
6. **Hoàn tất kiểm tra**, điền checklist dưới đây. Muốn kết thúc thử nghiệm, thực hiện [gỡ và kiểm tra DNS](UNINSTALL_GUIDE_VI.md).

## Checklist sau khi cài

Ghi ngày giờ, bản Windows, tên và SHA-256 của EXE, môi trường, kết quả quan sát và tệp log đã loại thông tin nhạy cảm. Chỉ đánh dấu khi chính lượt này có bằng chứng cho dòng tương ứng. Lịch sử thử bên phải giúp đối chiếu, còn cột kiểm tra bắt đầu để trống cho mỗi lượt mới.

| Kiểm tra | Thao tác và dấu hiệu đạt | Bằng chứng hiện có |
| --- | --- | --- |
| ☐ Cài thành công trên Windows | EXE báo thành công, xác nhận đúng gói và Windows đã ghi. | PASS cài sạch gói lab hash `25ED1481…22BD` trên Windows 11 VM theo [tiến độ](../../PROGRESS.md). Alpha cài sạch BLOCKED. Windows 10 NOT RUN. |
| ☐ Mở giao diện phụ huynh | Mở HTTPS và thấy biểu mẫu đăng nhập đúng môi trường. | PASS Backend thử nghiệm qua HTTPS và trang trên dữ liệu tổng hợp. |
| ☐ Đăng nhập | Dùng tài khoản tổng hợp và vào **Tổng quan gia đình**. | PASS với Backend và SQLite tạm. Xem [bằng chứng xác thực](../../evidence/parent-auth-http-integration.md). |
| ☐ Cài giao diện trẻ | Tray mở dưới tài khoản Windows chuẩn, dịch vụ cài được. | PASS bản lab và các lượt nâng cấp [Tray](../../evidence/cyber-security-ui-20261213.md). |
| ☐ Ghép thiết bị | Nhập mã một lần và thấy máy xuất hiện ở đúng hồ sơ. | PASS Windows 11 VM bản lab, INT-01. |
| ☐ Dashboard nhận diện máy | Tải lại và thấy thời điểm liên lạc, trạng thái và máy đúng hồ sơ. | PASS heartbeat và policy trên VM bản lab. |
| ☐ Thiết lập chính sách | Sửa hạn mức và lịch thử, lưu, thấy phiên bản tăng. | PASS Backend trong các ca hạn mức, lịch và INT-02. |
| ☐ Máy trẻ nhận chính sách | Tray đổi giờ hoặc tình trạng tương ứng, Dashboard thấy phiên bản đúng. | PASS INT-02, một lượt VM quan sát trong tối đa 11,21 giây. |
| ☐ Giới hạn thời gian | Dùng quota thử ngắn, quan sát cảnh báo, ân hạn và kết quả sau ngưỡng đối với trò chơi đã khai báo. | PASS đếm giờ Windows 11 và đóng trò chơi sau ân hạn trong bản lab. [Nghiệm thu thời gian](../../evidence/TASK-077-time-demo-acceptance.md) |
| ☐ Quản lý ứng dụng | Mở trò chơi thử và ứng dụng học tập thử. Chỉ ứng dụng thuộc phạm vi chặn bị đóng. | PASS với hai ứng dụng thử. [Biên bản chặn ứng dụng](../../evidence/TASK-050-blocked-application-verification.md) |
| ☐ Quản lý website | Trong VM, thử một miền bị chặn và một miền lành tính được phép với DNS IPv4 đang lọc. | PASS resolver Windows, Edge và [SafeSearch](../../evidence/TASK-054-safe-search-verification.md) ở bản lab. |
| ☐ Báo cáo cập nhật | Tạo hoạt động thử, đóng ứng dụng và chờ đồng bộ, so dữ liệu báo cáo đúng hồ sơ. | PASS các ca được ghi về ứng dụng, tên miền và lần chặn. Chưa nghiệm thu toàn bộ trên gói Alpha. [Báo cáo tên miền](../../evidence/TASK-066-top-domains.md) |
| ☐ Khởi động lại | Khởi động lại VM, đăng nhập trẻ, xem service, Tray và chính sách. | PASS bản lab, gồm trạng thái được kiểm sau restart. Alpha NOT RUN. |
| ☐ Mất kết nối và nối lại | Chỉ ngắt đường mạng của VM được phép, kiểm luật đã lưu, rồi nối lại và xác nhận bản mới, báo cáo. | PASS INT-04 Windows 11 VM bản lab. Hết hạn bảy ngày kiểm ở lớp logic. |
| ☐ Gỡ hoàn toàn theo phạm vi đã chọn | Kiểm service, tác vụ, lối tắt, DNS và thư mục chương trình, rồi ghi rõ dữ liệu chủ định giữ hay đã xử lý. | PASS gỡ thành phần lab và có bằng chứng trả DNS trong các ca riêng. Gỡ toàn bộ độc lập end-to-end và x64 Alpha còn chờ. |

Các ca INT thuộc [biên bản tích hợp TASK-078](../../evidence/TASK-078-integration-acceptance.md). Kết quả x64 Alpha xem [ma trận Windows](../phat-hanh/WINDOWS_TEST_MATRIX.md). Ca bàn giao độc lập dùng [phiếu TASK-084](../../evidence/TASK-084-independent-run.md).
