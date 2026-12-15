# Nâng cấp và nghiệm thu bản tích hợp trên Windows 11 VM

## Trước khi chạy

1. Mở đúng VM **OpenGuardKids-Lab**. Backend VM tại `https://172.30.80.1:18444` đã nạp mã mới và trả HTTPS 200 ở trang `/health`. Lượt cập nhật đã tạo checkpoint VM và sao lưu SQLite. Giữ các bản sao đến khi hoàn tất nghiệm thu.
2. Chỉ dùng hồ sơ, ứng dụng và dữ liệu tổng hợp. Giữ tùy chọn **Khóa màn hình Windows** tắt trong lượt nghiệm thu chính để giữ đường học tập và cứu hộ. Ca khóa màn hình thực hiện riêng theo [TASK-047](../../decisions/TASK-047-save-grace.md).
3. Bộ cài nâng cấp đã chép vào `C:\Users\Public\Documents\OpenGuardKids-LabSetup\integrated-20261214\OpenGuardKids-Prepared-VM-Setup.exe` trong VM. So SHA-256 với `A0332DB1E72278EC3EB7F4E38595ABD392D00959E4B5E2CC498F9358A25EAF08` theo [cách kiểm mã băm](INSTALLATION_GUIDE_VI.md#cách-đối-chiếu-mã-băm-của-bộ-cài).

## Cập nhật Agent đã ghép

1. Trong VM, lưu việc đang làm. Dùng phiên Administrator để **dừng OpenGuard Kids Learning Service** trong **Services**, rồi mở EXE đã kiểm mã băm. Gói này dùng để nâng cấp Agent đã ghép với Backend 18444. Nếu báo lệch thông tin ghép hoặc chứng chỉ, dừng và ghi nguyên văn lỗi.
2. Khi trình cài báo thành công, đăng nhập tài khoản Windows chuẩn của trẻ và mở Tray. Khởi động lại service trong **Services** từ phiên Administrator nếu cần. Có thể khởi động lại VM rồi đăng nhập tài khoản trẻ để kiểm tra cả luồng tự chạy.
3. Trên Dashboard của Backend 18444, kiểm tra **máy cũ vẫn hiện trong đúng hồ sơ**, có lần liên lạc mới và Tray hiển thị chính sách. Nếu cần quay lui, dùng checkpoint đã tạo theo [sổ tay VM](../../LAB_WINDOWS_VM.md), có lưu ý việc khôi phục sẽ bỏ thay đổi sau checkpoint.

## Kiểm thử theo thứ tự

| Ca thử | Thao tác | Dấu hiệu đạt |
| --- | --- | --- |
| Tạm dừng | Đặt hạn mức ngắn hoặc lịch ngoài giờ cho trò chơi thử. Chọn **Tạm dừng hạn mức và lịch → 5 phút**, xác thực lại, rồi xem Tray. Thử một lượt hết hạn khi VM mất kết nối và một lượt **Áp dụng lại ngay** khi đang kết nối. | Tray đếm ngược. Hết hạn, máy tự áp dụng lại giới hạn với chính sách hợp lệ đã lưu. Lệnh áp dụng lại sớm có hiệu lực sau khi được đồng bộ. |
| SHA-256 theo nhóm | Trong **Ứng dụng**, đăng ký dấu vân tay của tệp tổng hợp vào mục nhóm phù hợp. Bật **Lọc theo nhóm**. Đổi tên bản sao của tệp rồi mở trong tài khoản thử. | Agent vẫn nhận cùng nhóm. Tệp bị giới hạn theo luật nhóm, và lượt được phép được tính vào đúng ngân sách. |
| Duyệt trang | Bật **Chặn trang chưa phân loại, chờ phụ huynh duyệt**. Thử hai tên miền tổng hợp đã chuẩn bị. Từ Tray gửi hai yêu cầu. Trên Dashboard cho phép một trang, từ chối trang còn lại. | Cả hai bị chặn trước duyệt. Sau đồng bộ, chỉ tên miền được duyệt qua được bộ lọc. Kiểm tra song song một ngoại lệ trường học tổng hợp. |
| Xóa dữ liệu | Dùng tài khoản thử riêng với thiết bị thử đã ghép. Ngắt kết nối VM, xóa tài khoản thử từ **Hồ sơ phụ huynh**, sau đó nối lại đúng VM. | Tài khoản thử mất quyền đăng nhập, Dashboard báo máy đang chờ lúc xóa, Agent nhận phiếu và dọn dữ liệu cục bộ khi kết nối lại. Tài khoản khác vẫn đăng nhập được. |
| Phân quyền quản trị | Người vận hành cấp quyền cho một tài khoản thử đã bật TOTP theo [README](../../README.md#quản-trị-nền-tảng). Mở `/admin` bằng tài khoản đó rồi bằng tài khoản phụ huynh thử thông thường. | Quản trị viên thấy số liệu tổng hợp. Phụ huynh thường bị từ chối. |

Ghi thời gian, phiên bản Windows, mã băm EXE và kết quả từng bước dưới dạng văn bản. Chỉ ghi PASS sau khi quan sát được dấu hiệu tương ứng. Tài khoản thật và hồ sơ đang dùng được giữ ngoài ca xóa.

## Còn phải cập nhật

- **Agent trong VM** cần chạy EXE bằng Administrator. Gói đã chép nhưng chưa cài.
- **Trang tải và gói bàn giao** cần đóng lại từ bản đã nghiệm thu. EXE nâng cấp chuẩn bị riêng cho VM chỉ dùng cho lượt kiểm thử này. Lượt cài sạch, gỡ độc lập và Windows 10 vẫn theo [TASK-084](../../evidence/TASK-084-independent-run.md) và [ma trận Windows](../phat-hanh/WINDOWS_TEST_MATRIX.md).
- **Backend Gmail và Backend TOTP riêng** dùng lượt thử khác. Các phần đó cần nghiệm thu chung với bản mới nếu quyết định dùng chúng làm môi trường bàn giao.
- **Tài liệu và checklist** cần ghi phiên bản cùng kết quả VM thật cho từng ca mới. Luồng khóa Windows và khả năng tiếp cận NT6 trong lúc màn hình khóa được đánh giá riêng.
