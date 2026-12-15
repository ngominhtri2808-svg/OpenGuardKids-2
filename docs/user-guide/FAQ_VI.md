# Câu hỏi thường gặp về OpenGuard Kids

## Tôi tải ứng dụng phụ huynh ở đâu?

Mở địa chỉ HTTPS người vận hành cung cấp trong Edge hoặc Chrome. Phụ huynh dùng trình duyệt. Tệp EXE là Agent cài cho máy Windows của trẻ. [Chọn đúng bộ cài](INSTALLATION_GUIDE_VI.md#1-chọn-đúng-bộ-cài)

## Tôi có thể dùng trên Windows 10 hay máy tính gia đình ngay chưa?

Chưa đủ bằng chứng để dùng như bản phát hành cho gia đình. Gói lab chỉ chạy trong Hyper-V và có bằng chứng trên Windows 11 x64 VM. Bản x64 Alpha có sàn Windows 10 22H2 build 19045, nhưng chưa được nghiệm thu cài sạch, dùng và gỡ trên Windows 10, Windows 11 bản Alpha hoặc máy vật lý. [Ma trận Windows](../phat-hanh/WINDOWS_TEST_MATRIX.md)

## Tôi có cần Internet hoặc cài cơ sở dữ liệu không?

Cần đường mạng tới Backend HTTPS khi đăng ký, ghép và đồng bộ. Mạng nội bộ có thể đáp ứng điều đó. Backend dùng tệp SQLite do người vận hành quản lý. Gói lab có thể cần tải Python và thư viện. Tính năng xem web cần kết nối và DNS mạng phù hợp. [Chuẩn bị trước khi cài](INSTALLATION_GUIDE_VI.md#2-chuẩn-bị)

## Có cần kích hoạt tài khoản, bản quyền hoặc tài khoản trẻ không?

Nếu Backend đã cấu hình gửi thư, phụ huynh mới xác minh email trước khi đăng nhập. Dự án chưa có bản quyền cần kích hoạt. Mã ghép đăng ký một máy với hồ sơ trẻ trong 10 phút và dùng một lần. Trẻ mở Tray từ tài khoản Windows đã ghép. Mã thoát là mã riêng do phụ huynh đặt để xác nhận việc tắt Tray.

## Tôi quên mật khẩu, mất điện thoại TOTP hoặc quên mã thoát thì sao?

Bấm **Quên mật khẩu? → Yêu cầu đặt lại mật khẩu qua email**. Tài khoản cần email đã xác minh và máy chủ cần gửi được thư. Nếu mất ứng dụng TOTP, chọn **Dùng mã khôi phục** trên trang đăng nhập và nhập mật khẩu cùng một mã chưa dùng. Có thể chọn thêm tắt cấu hình TOTP cũ để thiết lập lại trên điện thoại mới. Nếu đã mất cả thiết bị lẫn tất cả mã khôi phục, hãy liên hệ người vận hành. Mã thoát của Tray có thể đổi ở thẻ của trẻ trên Dashboard. Máy cần liên lạc lại để nhận mã mới.

## Hết giờ có khóa cả máy không?

Phạm vi hiện tại là giới hạn trò chơi và nội dung theo chính sách. Khi quota ngày hết và hiện đếm ngược lưu bài, trẻ có 60 giây để lưu trước khi ứng dụng thuộc diện chặn có thể bị đóng. Trẻ vẫn có thể xem Tray và dùng ứng dụng học tập hay đường cứu hộ theo chính sách. [Phạm vi đã chốt](../../decisions/TASK-047-save-grace.md)

## Vì sao Dashboard báo máy đang online mà một trò chơi vẫn mở?

Trạng thái liên lạc và kết quả áp dụng là hai thông tin riêng. Kiểm tra ứng dụng đã khai báo đúng nhóm, tên tệp hoặc dấu vân tay, phiên bản chính sách và có thông báo **máy của trẻ đã áp dụng** khi khóa thủ công. Một số gói chưa được thử trọn luồng. [Kiểm tra giới hạn và đồng bộ](TROUBLESHOOTING_VI.md)

## Vì sao có tên miền mà trẻ nói chưa từng mở?

Báo cáo lấy tên miền đăng ký từ DNS đi qua bộ lọc. Trình duyệt, ứng dụng và Windows có thể tự liên lạc nền. Dữ liệu giúp nhận biết xu hướng, cùng với thông tin về ứng dụng và thời lượng. [Bằng chứng báo cáo miền](../../evidence/TASK-066-top-domains.md)

## Tôi có nhận được email, thông báo điện thoại hoặc thông báo lúc đóng trang không?

Thông báo cho phụ huynh hiện dựa vào trình duyệt có hỗ trợ, quyền thông báo và một trang Dashboard còn mở. Khi tắt trình duyệt, cần mở Dashboard để xem yêu cầu. Chưa có ứng dụng điện thoại, thông báo đẩy ở nền hoặc email thông báo. Hệ thống đã có bố cục web cho màn hình nhỏ, còn kiểm thử điện thoại vật lý.

## Nếu mất mạng, trẻ còn dùng máy và xin thêm giờ được không?

Máy đã ghép có thể dùng quy tắc đã xác minh trong thời hạn cho phép. Yêu cầu thêm giờ có thể xếp hàng. Trẻ chờ máy kết nối lại để nhận phản hồi. Khi chính sách hết hạn hoặc quá bảy ngày chưa xác minh được, chế độ offline dừng áp dụng cứng. [Chi tiết mất kết nối](USER_GUIDE_VI.md#khi-mất-mạng-và-khi-khởi-động-lại)

## Tôi gỡ máy thì báo cáo cũ có mất không?

**Gỡ máy** ngắt quyền gửi và nhận dữ liệu của đúng máy đã chọn. Báo cáo cũ của hồ sơ vẫn còn. **Xoá toàn bộ dữ liệu** xóa hồ sơ và yêu cầu thiết bị dọn phần lưu cục bộ. Nếu máy mất mạng, quá trình đó chờ thiết bị kết nối. [Chọn cách ngắt và gỡ](UNINSTALL_GUIDE_VI.md)

## Tôi nên bắt đầu ở đâu?

Nếu đã có lab HTTPS và tài khoản thử, mở [Bắt đầu nhanh](QUICK_START_VI.md). Nếu đang chuẩn bị máy hoặc chọn bản, mở [Hướng dẫn cài đặt](INSTALLATION_GUIDE_VI.md).
