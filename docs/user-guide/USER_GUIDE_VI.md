# Hướng dẫn sử dụng OpenGuard Kids

Cập nhật 14/12/2026. OpenGuard Kids giúp gia đình thống nhất giờ dùng máy Windows, giới hạn một số ứng dụng và tên miền, xem hoạt động tổng hợp và trao đổi khi trẻ cần thêm giờ. Bản hiện có dành cho thử nghiệm có quản lý. Hãy đọc [hướng dẫn cài](INSTALLATION_GUIDE_VI.md) để chọn đúng bộ cài trước khi dùng.

## Ai dùng phần nào?

| Thành phần | Ai dùng và để làm gì |
| --- | --- |
| Dashboard phụ huynh | Phụ huynh mở trong trình duyệt để tạo hồ sơ, ghép máy, lưu quy tắc, nhận yêu cầu và xem báo cáo. |
| Backend và cơ sở dữ liệu | Người vận hành chạy máy chủ. Máy chủ xác thực tài khoản và thiết bị, lưu hồ sơ và báo cáo trong SQLite, phát quy tắc đã ký và nhận tín hiệu từ máy trẻ. |
| Child Agent | Phần mềm cài trên máy trẻ, gồm Windows Service và Tray, tức biểu tượng và cửa sổ OpenGuard cạnh đồng hồ Windows. |
| Service và bộ xử lý quy tắc | Chạy nền. Kiểm tra quy tắc đã nhận, theo dõi hạn mức, áp lịch, xử lý ứng dụng và lọc DNS IPv4 theo cấu hình. |
| Tray | Trẻ xem giờ, thông báo và báo cáo của mình, xin thêm giờ hoặc báo trang web bị chặn nhầm. |

```mermaid
flowchart LR
    P["Phụ huynh · Dashboard"] <-->|"HTTPS · quy tắc và báo cáo"| B["Backend"]
    B <-->|"Hồ sơ, quy tắc, sự kiện"| D[("SQLite máy chủ")]
    B <-->|"HTTPS và WebSocket bảo mật · quy tắc, tín hiệu, yêu cầu và phản hồi"| S["Máy trẻ · Windows Service và bộ xử lý quy tắc"]
    S <-->|"Quy tắc đã xác minh và sự kiện chờ"| L[("Kho cục bộ")]
    S <-->|"Kênh nội bộ trên máy · trạng thái và yêu cầu"| T["Tray · giao diện của trẻ"]
    S --> W["Windows · ứng dụng và DNS IPv4"]
```

## Đăng ký và đăng nhập

1. Mở trang **Tạo tài khoản phụ huynh** tại `/auth/register` trên địa chỉ HTTPS do người vận hành cấp. Điền email và mật khẩu từ 10 ký tự, nhập lại mật khẩu, rồi bấm **Tạo tài khoản**. Dùng email thử như `parent.guide@example.test` trong lab và tự đặt mật khẩu.
2. Nếu máy chủ đã bật gửi thư, mở email OpenGuard Kids, theo liên kết rồi nhập mật khẩu bạn muốn sử dụng hai lần. Liên kết dùng một lần trong 30 phút. Nếu chưa nhận được thư, trên trang đăng nhập bấm **Xác minh email** để yêu cầu lại. Tài khoản có từ trước cần nhập thêm mật khẩu hiện tại để xác minh lần đầu. Lab chưa cấu hình thư vẫn dùng luồng đăng ký và đăng nhập cũ.
3. Mở **Đăng nhập phụ huynh** tại `/auth/login`. Điền email và mật khẩu. Nếu đã bật xác thực hai bước, điền thêm mã sáu số mới từ ứng dụng xác thực. Bấm **Đăng nhập** để mở **Tổng quan gia đình**. Nếu quên mật khẩu, bấm **Quên mật khẩu? → Yêu cầu đặt lại mật khẩu qua email**. Mở thư gửi tới email đã xác minh, nhập mật khẩu mới hai lần và đăng nhập lại. Các phiên cũ bị thu hồi. TOTP vẫn được yêu cầu nếu đã bật.
4. Muốn bật xác thực hai bước, vào **Bảo mật tài khoản**. Nhập mật khẩu hiện tại, bấm **Tạo khoá cài đặt**, nhập khóa vào ứng dụng xác thực trên điện thoại rồi nhập mã sáu số và bấm **Xác nhận và bật**. Lưu 10 mã khôi phục ở nơi an toàn trước khi bấm **Tôi đã lưu mã, đăng nhập lại**. Mỗi mã dùng một lần. Nếu đã bật TOTP từ trước, mở **Mã khôi phục → Tạo bộ mã mới**, nhập mật khẩu và mã sáu số hiện tại để tạo bộ mã. Tạo bộ mới làm mất hiệu lực bộ cũ.
5. Khi không lấy được mã sáu số, nhập email và mật khẩu rồi bấm **Dùng mã khôi phục** và nhập một mã chưa dùng. Nếu mất hẳn thiết bị xác thực, chọn thêm **Tôi mất thiết bị xác thực và muốn tắt cấu hình cũ**. Sau khi đăng nhập, làm theo bước 4 để bật lại trên thiết bị mới. Thao tác này thu hồi các phiên và mã cũ. Đặt lại mật khẩu qua email vẫn giữ TOTP.

| Việc thường được gọi là kích hoạt | Trạng thái |
| --- | --- |
| Xác minh tài khoản qua email | Có với Backend đã cấu hình gửi thư. TOTP là lớp xác thực bổ sung. |
| Kích hoạt bản quyền | Chưa có cơ chế cấp, nhập hoặc xác minh bản quyền. |
| Đăng ký thiết bị | Agent tạo bản ghi máy và nhận thông tin xác thực thiết bị từ Backend khi ghép thành công. |
| Ghép nối thiết bị | Phụ huynh tạo mã dùng một lần cho đúng hồ sơ sau khi xác nhận đồng ý. Bộ cài trên máy trẻ dùng mã trong 10 phút. |

## Làm việc trên Dashboard

Trên máy tính, bắt đầu ở **Tổng quan gia đình** và tìm thẻ đúng tên trẻ. Trên màn hình nhỏ, dùng menu hoặc thanh điều hướng bên dưới. Mở **Tất cả cài đặt và báo cáo** để thấy các trang của hồ sơ. Sau mỗi lần lưu quy tắc, đọc thông báo trên trang rồi đối chiếu mục **Thiết bị**. Bản lưu trên máy chủ có thể xuất hiện trước khi máy trẻ áp dụng.

| Chức năng | Thao tác theo thứ tự | Kết quả và cách đọc |
| --- | --- | --- |
| Tạo và xem hồ sơ | 1. Chọn **Tạo hồ sơ trẻ đầu tiên** hoặc **Thêm hồ sơ trẻ**. 2. Điền **Tên của trẻ**. 3. Bấm **Tạo hồ sơ**. | Một thẻ mới có lịch, hạn mức và báo cáo riêng. Chọn đúng thẻ trước khi đổi quy tắc. |
| Xóa hồ sơ | 1. Mở **Quản lý hồ sơ**. 2. Bấm **Xoá toàn bộ dữ liệu**. 3. Chỉ khi đã quyết định xóa, gõ `XOA` và bấm **Xoá vĩnh viễn**. | Quy tắc, thiết bị và báo cáo của trẻ được xử lý xóa. Máy mất mạng có thể còn dữ liệu chờ xác nhận. Xem [quy trình xóa và gỡ](UNINSTALL_GUIDE_VI.md). |
| Thêm và quản lý máy | 1. Bấm **Cài lên máy của …** hoặc **Chỉ tạo mã ghép** nếu đã chuẩn bị bộ cài. 2. Xác nhận đồng ý và ghép trên máy trẻ. 3. Ở **Thiết bị**, dùng **Đổi tên → Lưu** để gắn tên dễ nhận ra. | Máy mới xuất hiện ở đúng hồ sơ. **Gỡ máy** thu hồi kết nối máy đó, giữ báo cáo cũ. |
| Hạn mức ngày | 1. Bấm **Hạn mức**. 2. Điền số phút cho ngày thường và cuối tuần, hoặc bấm mức có sẵn. 3. Bấm **Lưu hạn mức**. | Trang báo phiên bản mới. Khi thiết bị nhận bản đó, Tray tính lại giờ còn lại. Dùng giá trị thử phù hợp, tránh hạn chế nhầm giờ học. |
| Lịch dùng máy | 1. Mở **Lịch tuần**. 2. Chọn ngày, giờ **Từ** và **Đến**, rồi bấm **Chỉ cho dùng giờ này**, **Cho thêm giờ này** hoặc **Khoá giờ này**. Có thể chọn mẫu **Sau giờ học** hoặc **Chỉnh từng ô 30 phút**. 3. Bấm **Lưu lịch tuần**. | Lịch đã lưu hiển thị các ô được dùng. Ngoài giờ cho phép, trò chơi thuộc quy tắc có thể bị chặn dù còn phút. |
| Tạm dừng có thời hạn | 1. Mở **Tạm dừng hạn mức và lịch**. 2. Chọn 5, 15 hoặc 30 phút và xác thực lại. 3. Khi Tray hiện đồng hồ tạm dừng, máy trẻ đã áp dụng. Dùng **Áp dụng lại ngay** để kết thúc sớm. | Hết thời hạn, hạn mức và lịch tự áp dụng lại tại máy. Luật chặn riêng, giới hạn nhóm và **Khoá ngay** vẫn áp dụng. Cần bản Agent hỗ trợ. [Chi tiết](UNINSTALL_GUIDE_VI.md#a-tạm-ngừng-và-bật-lại) |
| Ứng dụng | 1. Vào **Ứng dụng → Thêm luật** để đặt luật riêng. 2. Để gắn một phiên bản với nhóm danh mục, vào **Nhận diện ứng dụng theo nhóm bằng SHA-256**, chọn tên trong danh mục và chọn tệp `.exe` đúng phiên bản. 3. Bấm **Lưu danh sách**. Vào **Trang web** để bật **Lọc theo nhóm** nếu gia đình muốn dùng quy tắc danh mục. | Agent hỗ trợ nhận diện được tệp đã đăng ký kể cả khi đổi tên. Luật riêng đã gắn với cùng dấu vân tay được ưu tiên. Tệp cập nhật cần đăng ký dấu vân tay mới. Các mục chưa có dấu vân tay vẫn có thể được nhận theo tên tệp. |
| Trang web | 1. Mở **Trang web**. 2. Nhập tên miền, ví dụ `example.net`, chọn **Chặn** hoặc **Cho phép**, rồi **Lưu danh sách**. 3. Nếu dùng lọc theo nhóm hoặc ngoại lệ trường học và cứu hộ, chỉnh và lưu trong khối tương ứng. | Chỉ kiểm tra khi lọc web đang bật: chỉ tài khoản của trẻ đăng nhập, không còn tài khoản khác chạy nền (Switch user). Nếu tắt, trang tổng quan và Tray sẽ cảnh báo. Trang đã mở trước khi bị chặn có thể còn hiện từ bản trình duyệt đã lưu; nhấn Ctrl + F5 để thử lại. Xem [kiểm tra lọc web](TROUBLESHOOTING_VI.md). |
| Trang chưa phân loại | 1. Trong **Trang web**, bật **Chặn trang chưa phân loại, chờ phụ huynh duyệt** rồi lưu. 2. Nếu cần mở một trang bị chặn, trẻ bấm **Nhờ bố mẹ duyệt** trong Tray và gửi tên miền. 3. Phụ huynh vào **Yêu cầu của trẻ → Xin mở trang / Báo chặn nhầm**, chọn **Cho phép** hoặc **Từ chối**. | **Cho phép** thêm tên miền vào danh sách cho phép của hồ sơ. Máy trẻ nhận luật mới khi đồng bộ. **Từ chối** giữ trang bị chặn. Ngoại lệ trường học và cứu hộ vẫn được ưu tiên. Khi mất kết nối, Agent còn chính sách hợp lệ vẫn chặn, trẻ cần kết nối lại để gửi yêu cầu. |
| Hoạt động và báo cáo | 1. Xem xu hướng bảy ngày trong **Tổng quan gia đình**. 2. Mở **Báo cáo** hoặc chọn **Thời lượng theo ngày**, **Ứng dụng dùng nhiều**, **Trang web mở nhiều**, **Lần chặn và xin giờ**. 3. Kiểm tra hồ sơ, khoảng thời gian hiển thị và lần liên lạc gần nhất. | Thời lượng tổng hợp dựa trên dữ liệu đã đồng bộ. Tên miền có thể đến từ kết nối nền của Windows hoặc ứng dụng. Một báo cáo trống có thể do chưa có dữ liệu. |
| Thông báo | 1. Trong menu, chọn **Báo khi có yêu cầu mới**. 2. Chọn **Cho phép** trong trình duyệt và giữ trang đang đăng nhập mở. 3. Bấm thông báo hoặc biểu tượng chuông để xem **Chờ bạn duyệt**. | Trình duyệt kiểm tra khoảng mỗi phút, phiên đầu lấy số mốc. Thông báo chỉ hiện số yêu cầu mới. Có thể bấm lại để tắt. |
| Duyệt thêm giờ | 1. Vào **Chờ bạn duyệt** hoặc **Yêu cầu của trẻ → Xin thêm giờ**. 2. Xem đúng tên và yêu cầu. 3. Bấm **Duyệt** hoặc **Từ chối**. | Yêu cầu đổi trạng thái. Khi máy trẻ nhận quyết định duyệt, giờ còn lại tăng theo số phút yêu cầu. Dùng Tray để kiểm tra phản hồi. |
| Báo chặn nhầm và nhiệm vụ | 1. Mở **Yêu cầu của trẻ** và chọn loại phù hợp. 2. Xem và xử lý báo chặn nhầm. Có lựa chọn thêm miền vào danh sách cho phép khi phù hợp. 3. Ở **Nhiệm vụ và thưởng giờ**, nhập tên và số phút từ 1 đến 120, bấm **Giao nhiệm vụ**. Khi trẻ báo xong, chọn **Duyệt thưởng** hoặc **Từ chối**. | Xem lại trạng thái của từng yêu cầu. Thưởng được cộng một lần sau khi Agent nhận phê duyệt. |
| Kiểm tra bảo vệ | 1. Xem đầu trang **Tổng quan gia đình**. 2. Ở thẻ trẻ, xem **Vừa liên lạc**, **Chờ liên lạc**, **Mất liên lạc**, **Dịch vụ báo lỗi** hoặc **Đã thu hồi**. 3. So phiên bản quy tắc trên máy và máy chủ. | Một lần liên lạc gần đây cho biết Agent đã báo về. Để kiểm chứng giới hạn cụ thể, làm một ca thử trên máy trẻ. |
| Khóa trò chơi theo yêu cầu | 1. Xác nhận đã có ứng dụng đúng nhóm **Trò chơi** và Agent tương thích. 2. Bấm **Khoá ngay**. 3. Chờ trạng thái **máy của trẻ đã áp dụng**. Bấm **Mở khoá** để quay về hạn mức và lịch. | Chỉ tác động đến phạm vi trò chơi theo quy tắc. Các gói hiện có mã xử lý lệnh. Đã xác minh thực thi trên VM với dữ liệu thử, còn luồng bấm từ phiên Dashboard thật đến đúng máy và lượt độc lập trên gói tải cần nghiệm thu. Trạng thái **không áp dụng được** cần người vận hành kiểm tra Agent. |
| Tài khoản và thiết lập | 1. Bấm biểu tượng tài khoản, mở **Hồ sơ phụ huynh**. 2. Điền **Tên hiển thị** và **Trẻ gọi bạn là gì?**, bấm **Lưu hồ sơ**. 3. Dùng **Bảo mật tài khoản**, **Giao diện tối** hoặc **Đăng xuất** trong menu. | Trang hồ sơ đã qua kiểm thử Backend. Cách gọi được chuyển qua Agent tương thích. Chưa có bằng chứng nghiệm thu với bản Agent đang ghép sau cập nhật này. |

**Nhật ký thay đổi** cho biết quy tắc nào được đổi. Trong **Quản lý hồ sơ**, phụ huynh có thể mở **Xem báo cáo dành cho trẻ** hoặc bấm **Chuyển máy này cho trẻ xem**. Khi chuyển, phiên phụ huynh trên trình duyệt đó kết thúc và phiên chỉ xem của trẻ có hiệu lực tối đa 30 phút. Muốn quản lý tiếp, thoát chế độ trẻ rồi đăng nhập lại. Phiên chỉ xem trên web và Tray trên máy trẻ là hai lối riêng.

## Trẻ sử dụng trên Windows

1. Đăng nhập tài khoản Windows của em. Tìm OpenGuard Kids cạnh đồng hồ. Nếu bị ẩn, bấm mũi tên **Hiện biểu tượng ẩn**. Bấm biểu tượng hoặc bấm phải rồi chọn **Mở trạng thái**. Ở gói x64 Alpha có lối tắt Start nếu đã cài thành công.
2. Mở **Trang chính** để xem hạn mức còn lại và tình trạng bảo vệ. Các bản Tray cũ có thể để hết nội dung trong một cửa sổ. Trẻ dùng tài khoản Windows đã chọn khi ghép, không cần email hay mật khẩu OpenGuard riêng.
3. Mở **Thông báo** hoặc bấm **Xem thông báo** để xem cảnh báo và phản hồi. Khi dùng hết hạn mức, ứng dụng cảnh báo trước ở các mốc 10, 5 và 1 phút nếu bộ đếm đi qua các mốc đó. Khi thấy đếm ngược lưu bài, lưu việc đang làm. Sau 60 giây ân hạn của quota, hệ thống có thể đóng trò chơi theo chính sách. Màn hình Windows và đường học tập, cứu hộ vẫn có thể dùng theo quy tắc.
4. Vào **Yêu cầu** hoặc **Nhờ bố mẹ giúp**, bấm **Xin thêm 15 phút** một lần. Kiểm tra dòng trạng thái và chờ bố mẹ duyệt. Nếu một trang cần thiết bị chặn, bấm **Nhờ bố mẹ xem lại một trang web**, nhập tên miền rồi bấm **Gửi cho bố mẹ**. Nếu ứng dụng bị đóng, đọc lý do trong thông báo và nhờ bố mẹ xem lại quy tắc ứng dụng.
5. Ở **Trang chính**, bấm **Nhiệm vụ và giờ thưởng** để xem và báo đã làm xong. Khi kết nối máy chủ, bấm **Xem em đã dùng gì hôm nay** để xem báo cáo. Muốn xem lịch và danh sách quy tắc chi tiết, nhờ bố mẹ mở **Chuyển máy này cho trẻ xem** trên Dashboard. Hộp báo bị chặn cũng cho biết lý do của lần chặn đó.

Ba gói hiện có trong thư mục phát hành dùng Tray một cửa sổ. Trong các gói này, bấm trực tiếp **Xin thêm 15 phút**, **Trang web bị chặn nhầm?**, **Em làm xong nhiệm vụ** hoặc **Hôm nay em dùng gì?**. Giao diện nhiều tab trong các bước trên đã được thử qua gói nâng cấp VM riêng. Bằng chứng quan sát VM được lưu bằng văn bản theo quy định lab. [Giao diện Tray hiện tại](../../app/tray_agent.py) · [Biên bản giao diện](../../evidence/cyber-security-ui-20261213.md) · [Biên bản khóa trò chơi](../../evidence/manual-lock-ui-vm.md)

## Từ quy tắc của phụ huynh đến báo cáo

1. Phụ huynh lưu trên Dashboard. Backend kiểm tra phiên, quyền sở hữu và yêu cầu thay đổi. Nội dung được ghi thành phiên bản chính sách có chữ ký và thời hạn.
2. Agent tải qua HTTPS, kiểm tra chứng chỉ cùng mã định danh chứng chỉ đã ghép và chữ ký của quy tắc. Phiên bản hợp lệ được lưu trong SQLite cục bộ. WebSocket bảo mật nhận một số lệnh từ máy chủ. Heartbeat gửi phiên bản, trạng thái và số liệu cần thiết để Dashboard cập nhật ở lần đọc tiếp theo.
3. Windows Service chạy tự động dưới tài khoản hệ thống. Scheduled Task mở Tray ở lúc tài khoản trẻ đăng nhập. Hai thành phần dùng kênh IPC HTTP nội bộ, chỉ lắng nghe trên `127.0.0.1:45731` theo mặc định, có mã truy cập và quyền tệp. Tray gửi mẫu nhàn rỗi, khóa màn hình và ứng dụng có tiêu điểm. Service kiểm tra tiến trình thuộc tài khoản trẻ. Khi trẻ đã đăng nhập mà Tray biến mất, cơ chế giám sát có thể dừng bảo vệ để tránh chạy ẩn.
4. Bộ xử lý ở máy trẻ dùng giới hạn ngày, lịch, trạng thái sử dụng và ngoại lệ để quyết định. Một số trò chơi theo quy tắc có thể bị đóng hoặc ngăn tiếp tục. Lọc web dựa trên tên miền qua proxy DNS IPv4 cục bộ khi đủ điều kiện. Khóa ứng dụng là chế độ mặc định. Nếu phụ huynh bật **Khóa màn hình Windows** trong **Hạn mức mỗi ngày** và máy trẻ chạy Agent hỗ trợ, Tray yêu cầu Windows khóa phiên trẻ sau khi hết hạn mức và 60 giây lưu bài. Windows mở lại phiên bằng thông tin đăng nhập Windows. Khi đang ở màn hình khóa, trẻ cần mở phiên mới dùng được cổng trường hoặc đường cứu hộ trên desktop. Chế độ khóa màn hình đang chờ nghiệm thu trên VM. [Phạm vi khóa](../../decisions/TASK-047-save-grace.md)
5. Agent đưa bản ghi tối thiểu vào hàng đợi, gửi theo lô và giữ dấu đã gửi để tránh đếm lặp khi thử lại. Báo cáo theo hồ sơ cập nhật từ các bản ghi máy chủ đã nhận. Đăng nhập phụ huynh dùng mật khẩu băm Argon2id, cookie phiên và bảo vệ yêu cầu thay đổi. Thiết bị dùng thông tin xác thực riêng, lưu cục bộ có DPAPI và quyền truy cập Windows.

### Khi mất mạng và khi khởi động lại

1. Khi máy trẻ không đến được Backend, Agent dùng chính sách đã xác minh còn hiệu lực. Chế độ này kéo dài tối đa bảy ngày kể từ lần xác minh thành công, hoặc ngắn hơn nếu chính sách hết hạn. Khi vượt giới hạn, Agent dừng áp dụng cứng và giữ tư thế an toàn. Nếu chưa từng nhận bản hợp lệ, chưa có quy tắc đã xác minh để thực thi.
2. Trạng thái Dashboard có thể cũ. Sự kiện và yêu cầu thêm giờ có thể chờ gửi. Báo chặn nhầm, gửi hoàn thành nhiệm vụ và xem báo cáo qua Tray có thể báo lỗi vì cần Backend tại thời điểm thao tác. Khi có mạng lại, theo dõi lần liên lạc mới, phiên bản chính sách và phản hồi. Lệnh trực tiếp có thể đã hết hạn.
3. Sau khi khởi động lại Windows, service tự chạy, Tray tự mở khi đăng nhập đúng tài khoản trên bản cài hỗ trợ. Agent đọc lại trạng thái đã lưu. Kiểm tra biểu tượng, trạng thái và phiên bản chính sách trước khi dùng tiếp. Trước khi trẻ đăng nhập, service chờ.

OpenGuard Kids có thể lưu tổng thời gian, tên ứng dụng, tên miền đăng ký, lần chặn và yêu cầu. Ứng dụng không thu phím gõ, nội dung tin nhắn, URL đầy đủ hoặc ảnh màn hình người dùng. Sự kiện thuộc diện dọn sau 90 ngày. Hồ sơ, thông tin thiết bị, bản sao lưu và nhật ký hệ thống có quy tắc riêng. [Chi tiết dữ liệu và quyền riêng tư](../../PRIVACY.md)

## Trạng thái bàn giao và việc còn lại

| Trạng thái | Phạm vi |
| --- | --- |
| **Đã hoàn thành trong phạm vi kiểm thử** | Cài và ghép gói lab trên Windows 11 VM, heartbeat, nhận quy tắc, quota, chặn ứng dụng thử và DNS IPv4, SafeSearch, xử lý yêu cầu, mất kết nối và kết nối lại theo các ca đã ghi. Xác thực, TOTP và một số trang đã chạy với Backend và SQLite tạm. [Biên bản lab](../../evidence/TASK-084-handoff.md) · [Checklist có bằng chứng theo từng bước](QUICK_START_VI.md#checklist-sau-khi-cài) |
| **Đang phát triển và nghiệm thu** | Bộ cài standalone x64 Alpha và các cập nhật giao diện mới. Trang hồ sơ phụ huynh và một số cập nhật Tray đã qua thử nghiệm riêng. Cần đóng gói phiên bản đồng bộ, xác minh tính năng trên cùng một gói và hoàn tất bàn giao. [Tiến độ](../../PROGRESS.md) |
| **Chưa triển khai** | Cấp phép bản quyền, tạm ngừng toàn bộ bảo vệ từ Dashboard theo thời lượng và thông báo đẩy khi đã đóng trang. Trình duyệt ngoài Edge, Chrome, Brave và Firefox, VPN và proxy vẫn có thể đi vòng qua lọc web. |
| **Mới thêm, chưa thử trên Windows thật** | Lọc qua DNS IPv6, tắt DNS bảo mật trong trình duyệt và cảnh báo khi lọc web đang tắt. |
| **Chưa kiểm chứng** | Cài sạch, ghép, chạy lại, cập nhật và gỡ của x64 Alpha trong VM, Windows 10 và máy vật lý. Còn chờ lượt cài từ trang tải trên máy trẻ, đo trên điện thoại vật lý và ca cài–dùng–gỡ độc lập TASK-084. [Ma trận x64](../phat-hanh/WINDOWS_TEST_MATRIX.md) · [Phiếu nghiệm thu độc lập](../../evidence/TASK-084-independent-run.md) |

Trước khi mở cho gia đình tự cài, dự án còn cần kênh tải và Backend HTTPS vận hành ổn định, ký bộ cài, đo yêu cầu tài nguyên, xác nhận Windows được hỗ trợ theo từng phiên bản, rồi chạy cài sạch và gỡ độc lập với bộ cài được công bố. Ảnh hướng dẫn thực tế còn thiếu. Các buổi thử hiện tại giữ bằng chứng văn bản và không lưu ảnh quan sát VM.

Đọc thêm [bắt đầu nhanh và kiểm tra sau khi cài](QUICK_START_VI.md), [xử lý sự cố](TROUBLESHOOTING_VI.md), [gỡ cài đặt](UNINSTALL_GUIDE_VI.md) và [câu hỏi thường gặp](FAQ_VI.md).
