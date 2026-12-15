# Tạm ngừng, ngắt ghép và gỡ OpenGuard Kids

Hãy chọn đúng mục đích. Thoát Tray tạm ngừng bảo vệ trên máy đó. **Gỡ máy** thu hồi liên kết trên máy chủ. Gỡ cài đặt bỏ thành phần chạy trên Windows. **Xoá toàn bộ dữ liệu** xử lý cả hồ sơ và báo cáo của trẻ, không thể hoàn tác.

## A. Tạm ngừng và bật lại

1. Để tạm dừng hạn mức ngày và lịch tuần, vào thẻ của trẻ trên **Tổng quan gia đình → Tạm dừng hạn mức và lịch**. Chọn 5, 15 hoặc 30 phút, nhập mật khẩu và mã TOTP nếu đã bật, rồi bấm **Tạm dừng**. Kiểm tra đồng hồ đếm ngược trên Tray của bản Agent hỗ trợ. Luật chặn riêng, SafeSearch, giới hạn theo nhóm và lệnh **Khoá ngay** vẫn hoạt động. Thời gian sử dụng vẫn được ghi nhận.
2. Khi hết hạn, Agent tự áp dụng lại hạn mức và lịch, kể cả khi đang ngoại tuyến nếu còn chính sách đã xác minh. Có thể bấm **Áp dụng lại ngay** trên Dashboard. Nếu máy trẻ đang mất mạng, thao tác này có hiệu lực khi máy nhận được chính sách mới hoặc khi hết thời hạn cũ, tùy điều kiện nào đến trước. Nếu đã dùng lệnh khóa trò chơi thủ công, nút **Mở khoá** xử lý riêng lệnh đó.
3. Để dừng cục bộ, bấm phải biểu tượng cạnh đồng hồ, chọn **Tắt OpenGuard**. Nếu phụ huynh đã đặt **Mã thoát** trên Dashboard, cần nhập mã 4–8 chữ số. Mã đã đồng bộ dùng được khi mất mạng. Sai năm lần thì chờ khoảng năm phút. Nếu quên mã, phụ huynh đổi mã trên Dashboard và chờ máy nhận.
4. Sau khi Tray thoát, service tự dừng khi mất tín hiệu Tray. Trong thời gian dừng, hạn mức, lịch, chặn ứng dụng và lọc web ngừng thực thi trên máy đó. Service có cơ chế trả DNS cũ. Kiểm tra trên đúng máy trước khi coi là đã dừng.
5. Để bật lại sau khi đã thoát Tray, khởi động lại VM và đăng nhập đúng tài khoản trẻ. Kiểm tra biểu tượng, chính sách và trạng thái **Vừa liên lạc**. Quản trị viên lab có thể mở lại Tray và khởi động service theo [sổ tay VM](../../LAB_WINDOWS_VM.md). Nút đóng cửa sổ Tray chỉ ẩn cửa sổ.

## B. Ngắt ghép một máy hoặc xóa dữ liệu của trẻ

1. **Giữ báo cáo, ngắt một máy.** Đăng nhập Dashboard, chọn đúng hồ sơ, tại **Thiết bị** bấm **Gỡ máy** bên cạnh đúng tên và xác nhận. Backend thu hồi quyền truy cập của máy và đóng các lệnh còn chờ. Báo cáo cũ của hồ sơ vẫn giữ. Mục máy thu hồi có thể còn hiển thị **Đã thu hồi**. Quy trình này không xóa bộ cài hoặc toàn bộ dữ liệu cục bộ. Máy ngoại tuyến chưa nhận biết ngay thay đổi.
2. **Xóa toàn bộ hồ sơ.** Nếu muốn xóa quy tắc, thiết bị và báo cáo của trẻ, ở **Quản lý hồ sơ** chọn **Xoá toàn bộ dữ liệu**, kiểm tra lại tên, gõ `XOA` rồi xác nhận **Xoá vĩnh viễn**. Nên thực hiện trong lúc Agent còn kết nối và trước khi gỡ local. Không cần chọn **Gỡ máy** trước khi yêu cầu xóa toàn bộ.
3. **Kiểm tra xác nhận xóa.** Nếu thiết bị mất kết nối, Backend xử lý phần máy chủ và đợi thiết bị xác nhận phần cục bộ. Giữ máy kết nối cho đến khi xác nhận nếu muốn dùng luồng xóa này. Nếu máy không thể kết nối lại, chuyển quản trị viên xử lý kho dữ liệu trên đúng máy. Sao lưu ngoài ứng dụng và log hệ thống có vòng đời riêng. [Chính sách xóa](../../PRIVACY.md#xóa-dữ-liệu)

### Xóa tài khoản phụ huynh và tất cả hồ sơ

1. Mở biểu tượng tài khoản trên Dashboard, vào **Hồ sơ phụ huynh → Xem cách xóa tài khoản**. Giữ các máy trẻ kết nối nếu bạn muốn chúng tự nhận yêu cầu xóa dữ liệu cục bộ.
2. Nhập mật khẩu hiện tại và mã TOTP đang hiện trên điện thoại nếu đã bật xác thực hai bước. Bấm **Xóa vĩnh viễn tài khoản**, đọc lại phạm vi và gõ `XOA TAI KHOAN` để xác nhận.
3. Trang báo tài khoản đã xóa trên máy chủ và số máy còn chờ. Tất cả phiên của tài khoản hết hiệu lực. Báo cáo, hồ sơ trẻ, quy tắc và thông tin đăng nhập bị xóa trên máy chủ. Máy mất kết nối sẽ nhận lệnh khi nối lại và còn thông tin ghép cần thiết. Nếu máy không thể kết nối lại, cần dọn dữ liệu trên đúng máy theo các bước dưới.

**Không thể hoàn tác.** Quy trình này xóa dữ liệu trong hệ thống đang hoạt động. Nó không tự gỡ Agent khỏi Windows hay xóa các bản sao lưu và nhật ký do người vận hành giữ bên ngoài ứng dụng.

## C. Gỡ trên máy trẻ

### Gói x64 Alpha độc lập

1. Ghi lại tên máy, gói đã cài và cấu hình DNS trước thử nghiệm nếu có. Chọn cách xử lý dữ liệu ở mục B. Thoát Tray và đăng nhập Windows bằng tài khoản có quyền quản trị.
2. Trên Windows 11 mở **Settings → Apps → Installed apps**. Trên Windows 10, đường dẫn là **Settings → Apps → Apps & features**. Tìm **OpenGuard Kids x64 (Alpha)**, chọn **Uninstall** và xác nhận UAC.
3. Trình gỡ được thiết kế để dừng service, khôi phục DNS, xóa tác vụ Tray, lối tắt và tệp chương trình. Nếu có lỗi, cửa sổ giữ nguyên để bạn ghi lại thông báo. Đã thử gỡ và cài lại trên VM Windows sạch ngày 16/12/2026.
4. Khi được hỏi **Xóa luôn dữ liệu OpenGuard trên máy này?**, gõ `c` để xóa hoặc `k` để giữ. Xóa thì không khôi phục được, và lần cài sau cần mã ghép mới. Giữ thì lần cài sau có thể dùng tiếp ghép đôi cũ. Cả hai cách đều không xóa tài khoản phụ huynh hay báo cáo trên máy chủ. Nếu không dùng máy này nữa, bấm **Gỡ máy** trên trang phụ huynh.

**Cài lại:** chạy bộ cài như bình thường. Nếu còn dữ liệu cũ, bộ cài hỏi **Dùng tiếp dữ liệu cũ?** Gõ `c` để dùng tiếp, không cần mã ghép. Gõ `k` nếu bạn đã bấm **Gỡ máy**, rồi xác nhận xóa dữ liệu cũ và nhập mã ghép mới.

### Gói lab Hyper-V

1. Thoát Tray bằng **Tắt OpenGuard**. Trên đúng VM, mở **Windows PowerShell → Run as administrator**.
2. Chạy dòng sau để gọi trình gỡ đã cài. Nó dừng service, trả DNS, gỡ service và tác vụ Tray. Các tệp cài và kho dữ liệu được giữ để kiểm tra.

   ```powershell
   & "$env:ProgramFiles\OpenGuardKids\uninstall_agent.ps1"
   ```

3. Chờ thông báo cuối. Nếu lỗi về quyền, kiểm tra cửa sổ Administrator và đúng VM. Nếu lỗi khôi phục DNS, giữ tệp sao lưu DNS và để quản trị viên theo [quy trình khôi phục VM](../../LAB_WINDOWS_VM.md). Không xóa service, tệp sao lưu hoặc chỉnh DNS bằng giá trị đoán.

## D. Kiểm tra và dọn phần còn lại

| Mục | Cách kiểm tra và xử lý |
| --- | --- |
| Service | Mở **Services** trong Start. Sau khi gỡ, không còn **OpenGuard Kids Learning Service**. Tên kỹ thuật là `OpenGuardKidsLearningService`. |
| DNS IPv4 và IPv6 | So cấu hình adapter của VM với trạng thái trước khi cài, gồm tự động hoặc địa chỉ tĩnh. Kiểm tra truy cập một trang lành tính. Nếu chưa khớp hoặc còn `dns-ipv4-backup.json`, dừng dọn và liên hệ quản trị viên. |
| Scheduled Tasks và Startup | Trong **Task Scheduler**, kiểm tra tác vụ **OpenGuard Kids Tray** đã mất. Nếu từng đăng ký Tray thủ công bằng tùy chọn `--enable-startup`, gỡ mục đó bằng `--disable-startup` trong **đúng tài khoản đã đăng ký** khi còn tệp chương trình. Người vận hành kiểm tra mục Run của chính người dùng nếu để sót. |
| Registry thuộc ứng dụng | Trình gỡ xử lý mục `HKLM\SOFTWARE\Classes\AppUserModelId\OpenGuardKids.Tray`. Alpha xử lý thêm `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OpenGuardKids`. Khóa Run thủ công nằm ở `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` với giá trị `OpenGuardKidsTray`. Người dùng phổ thông chỉ cần xác nhận trong danh sách ứng dụng và Startup. Nếu còn mục, nhờ quản trị viên xử lý riêng. |
| Lối tắt và thư mục chương trình | Alpha gỡ lối tắt OpenGuard Kids đã tạo và `%ProgramFiles%\OpenGuardKids`. Gói lab giữ thư mục. Khi đã xác nhận service, DNS và Startup, quản trị viên có thể lưu trữ hoặc xóa riêng thư mục này và lối tắt do lab tạo. |
| Cấu hình và dữ liệu máy trẻ | `%ProgramData%\OpenGuardKids` có cấu hình ghép mã hóa, tệp tin cậy và kho SQLite cho quota, chính sách và sự kiện chờ. Xóa làm mất khả năng dùng lại trạng thái và có thể mất dữ liệu chưa gửi. Sau khi hoàn tất ghép/xóa dữ liệu đã chọn, quản trị viên quyết định lưu trữ an toàn hoặc xóa riêng thư mục ứng dụng. |
| Phụ thuộc | Runtime riêng của Alpha nằm trong thư mục cài. Gói lab có môi trường Python riêng trong thư mục cài nhưng dùng CPython đã cài cho mọi người dùng. Giữ CPython và thành phần Windows dùng chung nếu ứng dụng khác cần. |
| Báo cáo, tài khoản, bản sao lưu | Xử lý trên Backend theo mục B. Muốn xóa toàn bộ tài khoản, dùng **Xóa tài khoản và dữ liệu** trên trang hồ sơ phụ huynh. Người quản lý máy chủ xử lý log và bản sao lưu theo phạm vi cho phép. |

**Trước khi xóa tệp**, xác định chính xác đó là thư mục riêng của dự án và hỏi người sở hữu dữ liệu cần lưu gì. Không xóa thư mục Windows, cả khóa Run, dữ liệu trình duyệt của trang khác hay toàn bộ cơ sở dữ liệu máy chủ dùng chung.

## E. Ngừng dùng trên máy phụ huynh

1. Nếu muốn ngắt máy trẻ, xử lý ở Dashboard trước khi đăng xuất. Bấm **Đăng xuất** trong menu.
2. Xóa dấu trang hoặc lối tắt OpenGuard Kids mà bạn tự tạo. Dashboard chạy trong trình duyệt.
3. Nếu dùng máy chung, mở phần dữ liệu trang web trong trình duyệt và xóa **chỉ dữ liệu của đúng địa chỉ OpenGuard Kids**. Nếu trình duyệt từng lưu thông tin đăng nhập, kiểm tra riêng mục mật khẩu đã lưu. Việc này xóa trạng thái trình duyệt. Xử lý hồ sơ và báo cáo trên máy chủ theo mục B.

[Mã trình gỡ](../../scripts/uninstall_agent.ps1) · [Cài và gỡ Alpha](../trien-khai/INSTALLATION_GUIDE.md) · [Biên bản lab](../../evidence/TASK-084-handoff.md)
