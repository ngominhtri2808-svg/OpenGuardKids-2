# Cài OpenGuard Kids x64 Alpha

Bộ cài dành cho người chạy nghiệm thu có quyền quản trị trên Windows x64 được cấp phép. Dùng VM sạch để chạy bản độc lập. Nếu VM đã ghép đôi bằng bộ cài cũ, quy trình nâng cấp cũ ở [sổ tay VM](../../LAB_WINDOWS_VM.md).

1. Tạo checkpoint và chọn tài khoản Windows chuẩn cho trẻ thử nghiệm. Giữ UAC, Firewall và Defender theo cấu hình hiện hành.
2. Khởi động backend HTTPS của lab. Đăng ký bằng địa chỉ tổng hợp như `parent.release@example.test` với mật khẩu do người thử đặt. Tạo hồ sơ trẻ tổng hợp, đồng ý ghép đôi và tạo mã mới trên dashboard.
3. Đặt EXE từ `dist/release-x64` cạnh `policy-trust.json` và `server-cert.pem` công khai của backend. Đối chiếu [SHA-256](../../dist/release-x64/SHA256SUMS.txt) từ kênh tin cậy. Nếu Windows chặn bản chưa ký, ghi nhận hành vi và dùng quy trình cho phép riêng của lab.
4. Mở EXE, xác nhận UAC và chọn tài khoản Windows chuẩn. Đối chiếu mã chứng chỉ trên trang cài của phụ huynh. Chọn địa chỉ HTTPS gốc, chế độ DNS và lối tắt Desktop nếu cần. Bộ cài kiểm CA, tên máy chủ và mã chứng chỉ trước khi ghi cấu hình. Nhập mã ghép đôi khi được hỏi.
5. Đăng nhập tài khoản trẻ. Kiểm tra tray, hạn mức và thời gian đồng bộ trên dashboard. Dùng dữ liệu tổng hợp để thử khóa/mở khóa, chặn ứng dụng và lọc DNS.

## Khôi phục và gỡ

Phụ huynh đăng nhập dashboard để chọn **Mở khoá** hoặc sửa quy tắc. Khi mất mạng, lệnh dashboard đợi tới lần nối lại. Quản trị viên máy thử có thể dừng service nếu cần khôi phục truy cập ngay. Khi có thể, xử lý việc gỡ liên kết hoặc xóa theo yêu cầu trên dashboard trước khi gỡ cục bộ.

Gỡ **OpenGuard Kids x64 (Alpha)** trong danh sách ứng dụng Windows. UAC xác thực quản trị viên. Trình gỡ dừng service, xác nhận đã trả DNS, gỡ tác vụ tray và lối tắt rồi xóa tệp chương trình. Dữ liệu còn trong `%ProgramData%\OpenGuardKids`. Lượt cài sạch dùng checkpoint sạch hoặc bản lưu trữ dữ liệu do quản trị viên xử lý. Chạy lại bộ cài trên một bản x64 độc lập còn được đăng ký để cập nhật hoặc sửa runtime.
