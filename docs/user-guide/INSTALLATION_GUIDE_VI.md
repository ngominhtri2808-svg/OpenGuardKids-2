# Cài đặt OpenGuard Kids

Cập nhật 14/12/2026. Dành cho phụ huynh có môi trường thử nghiệm do người quản lý máy chủ chuẩn bị. Nếu đây là lần đầu bạn tiếp cận dự án và chưa có địa chỉ máy chủ, dừng ở bước A1. Dự án chưa cung cấp dịch vụ công cộng hoặc trình cài máy chủ cho gia đình.

## 1. Chọn đúng bộ cài

| Bản | Lấy ở đâu | Đã biết về tương thích |
| --- | --- | --- |
| Lab tải từ Dashboard | Trang **Cài lên máy của …** đưa bạn tới `/install`. Tệp tải là `OpenGuardKids-Setup.zip`, chứa EXE lab và hai tệp tin cậy công khai. | Chỉ dành cho VM Hyper-V. Cài sạch và ghép có bằng chứng trên Windows 11 x64 VM với bộ cài lab. Cài từ chính trang tải chưa có biên bản VM. |
| x64 Alpha độc lập | Điều phối viên thử nghiệm cung cấp EXE và mã băm từ [gói Alpha đã kiểm tra](../../dist/release-x64/SHA256SUMS.txt). Tên tệp `OpenGuardKids-Agent-Lab-x64-Setup.exe`. | Bộ cài kiểm Intel/AMD x64 và Windows build từ 19045. Đã kiểm tra đóng gói và nạp runtime. Cài sạch, ghép, khởi động lại và gỡ bản này trên VM còn BLOCKED. |
| x64 Alpha Cyber UI | Điều phối viên thử nghiệm cung cấp EXE cùng tên từ [gói Cyber UI](../../dist/cyber-ui-release/SHA256SUMS.txt). | Đã build và kiểm tra nhanh EXE/ZIP. Nâng cấp Tray Cyber UI trong VM dùng các gói lab riêng. Chưa có bằng chứng cài sạch bản Cyber UI x64. |

Windows 10 22H2 x64 build 19045 qua điều kiện phiên bản của Alpha, nhưng **chưa kiểm thử thực tế**. Windows 11 x64 đã thử trên VM, gồm môi trường build 26300, và chưa có ma trận đầy đủ cho các bản Windows 11 hoặc máy vật lý. Windows 32-bit và ARM64 ngoài phạm vi gói Alpha. Windows 10 Home/Pro 22H2 kết thúc hỗ trợ tiêu chuẩn của Microsoft vào 14/10/2025. [Ma trận dự án](../phat-hanh/WINDOWS_TEST_MATRIX.md) · [Kiểm tra môi trường VM](../../evidence/TASK-004-environment.md) · [Microsoft Lifecycle](https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro)

## 2. Chuẩn bị

1. **Xem loại máy.** Mở **Settings → System → About**, xem **System type**, phiên bản và OS build. Windows 11 yêu cầu CPU tương thích có từ 2 nhân, 1 GHz, RAM 4 GB và thiết bị lưu trữ từ 64 GB, cùng các điều kiện khác của Microsoft. Đây là sàn của Windows. OpenGuard Kids chưa đo cấu hình CPU, RAM hoặc dung lượng trống tối thiểu riêng. EXE Alpha khoảng 35 MB và cần thêm chỗ cho giải nén, runtime, dữ liệu cục bộ và cập nhật. [Yêu cầu Windows 11 của Microsoft](https://support.microsoft.com/en-gb/windows/experience/compatibility/windows-11-system-requirements) · [Số đo gói Alpha](../../evidence/windows-x64-release-20261213.md)
2. **Chuẩn bị hai tài khoản Windows.** Người lớn giữ quyền Administrator để xác nhận hộp thoại UAC. Trẻ dùng một tài khoản **Standard** riêng. Hãy nói trước với trẻ về biểu tượng, giới hạn và báo cáo. Với thử nghiệm lab, người quản lý chuẩn bị VM và checkpoint.
3. **Chuẩn bị mạng.** Máy phụ huynh và máy trẻ đều phải tới được địa chỉ HTTPS của Backend để tạo tài khoản, ghép và đồng bộ. Mạng nội bộ đủ nếu cả hai máy tới được máy chủ. Tải Python và thư viện cho bản lab thường cần Internet hoặc nguồn cài do quản trị viên chuẩn bị. Lọc web còn cần DNS mạng phù hợp. Nếu máy trẻ mất đường tới Backend sau khi ghép, xem [chế độ mất kết nối](USER_GUIDE_VI.md#khi-mất-mạng-và-khi-khởi-động-lại).
4. **Chuẩn bị phần mềm.** Phụ huynh dùng trình duyệt có JavaScript, ví dụ Edge hoặc Chrome. Gói lab cần CPython Windows x64 **3.11 trở lên**, có Tcl/Tk (Tkinter) và pip, cài **cho mọi người dùng** trong Program Files. Gói Alpha mang sẵn CPython, Tcl/Tk, thư viện Windows và VC runtime riêng. Cả hai dùng thành phần PowerShell và Windows có sẵn theo bộ cài.
5. **Xác nhận ai chạy máy chủ.** Khi có Backend do người vận hành cung cấp, gia đình chỉ cần địa chỉ HTTPS, hướng dẫn tin cậy chứng chỉ và bộ cài tương ứng. Nếu chưa có, người vận hành phải cấu hình CPython Windows, thư viện từ `requirements.txt`, HTTPS, các khóa bền vững, đường mạng và sao lưu trước khi cấp địa chỉ. Backend khởi tạo cơ sở dữ liệu SQLite dạng tệp. Gia đình không phải cài máy chủ cơ sở dữ liệu riêng trên máy phụ huynh hoặc máy trẻ. [Chạy từ mã nguồn](../../README.md#cài-đặt-trên-windows-powershell) · [Chuẩn bị Backend HTTPS cho VM](../../LAB_WINDOWS_VM.md)

## A. Mở giao diện phụ huynh

| Bước | Thao tác và mục đích | Kết quả cần thấy | Nếu gặp lỗi |
| --- | --- | --- | --- |
| A1. Nhận địa chỉ | Hỏi người vận hành địa chỉ HTTPS của môi trường thử và cách xác minh chứng chỉ. | Có một địa chỉ đã xác minh cho cả hai máy. | Chưa có địa chỉ thì chưa thể tạo hồ sơ thật hoặc ghép máy. |
| A2. Mở trang | Trong Edge hoặc Chrome, nhập địa chỉ đã nhận, kèm `/auth/login` nếu chưa có liên kết đăng nhập. | Trang **Đăng nhập phụ huynh** có ô Email, Mật khẩu và mã xác thực hai bước. | Nếu có cảnh báo chứng chỉ, dừng và nhờ người vận hành xác minh hoặc cấu hình chứng chỉ tin cậy. |
| A3. Đăng nhập lần đầu | Chọn **Đăng ký** hoặc mở `/auth/register` trên cùng máy chủ. Làm theo [đăng ký và đăng nhập](USER_GUIDE_VI.md#đăng-ký-và-đăng-nhập). | Mở **Tổng quan gia đình** rồi tạo được hồ sơ trẻ. | Kiểm tra JavaScript, địa chỉ, email và mật khẩu. Sau khi tạo xong, đăng nhập bằng cùng email. |

Phần phụ huynh là trang web. Quyền Administrator, thư mục đích, trình cài EXE và gói phụ thuộc chỉ áp dụng khi triển khai Backend hoặc cài Agent trên máy trẻ. Có thể đánh dấu trang Dashboard trong trình duyệt.

## B. Cài Agent trên máy trẻ từ trang tải lab

| Bước | Thao tác và mục đích | Kết quả cần thấy | Nếu gặp lỗi |
| --- | --- | --- | --- |
| B1. Mở đúng hồ sơ | Trên máy phụ huynh, mở **Tổng quan gia đình**, chọn thẻ của trẻ, bấm **Cài lên máy của …**. Giữ trang này mở để lấy địa chỉ, mã chứng chỉ và mã ghép. | Trang hiện các bước và địa chỉ tải. | **Máy chủ chưa sẵn sàng để cài** nghĩa là người vận hành cần kiểm tra EXE, chứng chỉ và khóa chính sách. |
| B2. Tải và giải nén | Trên máy trẻ thử nghiệm, mở địa chỉ `/install` từ B1. Bấm **Tải OpenGuardKids-Setup.zip**, bấm phải tệp tải về rồi chọn **Extract All** hoặc **Giải nén tất cả**. Giữ EXE lab, `policy-trust.json` và `server-cert.pem` trong cùng thư mục. | Có đủ ba tệp cùng chỗ. Trang tải công khai không đòi phiên phụ huynh. | Nếu tệp tải thiếu, nhờ người vận hành cấp lại đúng bộ ba và mã băm qua kênh tin cậy. |
| B3. Chạy và cấp quyền | Mở `OpenGuardKids-Agent-Lab-Setup.exe` từ thư mục đã giải nén. Xác nhận UAC bằng quyền quản trị lab sau khi kiểm tra nguồn tệp và mã băm trên trang của phụ huynh. | Bộ cài tiếng Việt hỏi **Tài khoản Windows của trẻ**. | Gói lab chưa ký số. Nếu Windows chặn hoặc hash không khớp, dừng và liên hệ người quản lý lab. |
| B4. Chọn tài khoản và kiểm chứng chỉ | Nhập tên tài khoản Windows chuẩn của trẻ. Bộ cài tự tìm Python, tệp khóa chính sách và chứng chỉ, hoặc hỏi đường dẫn. So từng nhóm ký tự **Mã chứng chỉ** với nguồn tin cậy ở B1. Chỉ gõ **c** khi trùng hệt. Nhập địa chỉ HTTPS gốc ở câu hỏi máy chủ. | Bộ cài chấp nhận tài khoản, chứng chỉ và địa chỉ. | Nếu mã khác, chọn **k** và đóng bộ cài. Nếu thiếu Python, kiểm tra bản x64 có Tkinter và đã cài cho mọi người dùng. |
| B5. Chọn lọc web và cài | Ở câu hỏi DNS, nhấn Enter để chọn tự động theo cấu hình lab, hoặc nhập `off` nếu người quản lý hướng dẫn tắt lọc web. Ở **Bắt đầu cài?**, xem lại thông tin rồi gõ **c**. | Bộ cài chuẩn bị Agent, service và Tray trong `%ProgramFiles%\OpenGuardKids`, giữ dữ liệu ứng dụng tại `%ProgramData%\OpenGuardKids`. Trình cài dùng thư mục cố định. | Nếu thiếu quyền, mạng hoặc thư viện, ghi lại thông báo cuối và tên gói. Tránh chuyển sang gói khác giữa lần cài. |
| B6. Ghép thiết bị | Khi bộ cài hỏi, trên máy phụ huynh bấm **Tạo mã ghép**, đọc phần đồng ý và xác nhận. Nhập mã vào bộ cài trong 10 phút. Mã nhập kín. | Bộ cài hoàn tất ghép và Dashboard có máy mới ở đúng hồ sơ. | Tạo mã mới nếu sai, đã dùng hoặc hết hạn. Kiểm tra hai thiết bị dùng cùng địa chỉ Backend. |
| B7. Mở lần đầu và xác nhận | Khởi động lại VM rồi đăng nhập đúng tài khoản trẻ. Nhìn cạnh đồng hồ hoặc mở mũi tên biểu tượng ẩn. Bấm biểu tượng OpenGuard Kids để mở Tray. Mở Dashboard trên máy phụ huynh và tải lại. | Tray hiện trạng thái và thời gian nếu đã có chính sách. Dashboard chuyển từ **Chờ liên lạc** sang **Vừa liên lạc** khi có tín hiệu. | Kiểm tra đúng tài khoản, dịch vụ, phiên bản chính sách và kết nối. Xem [xử lý sự cố](TROUBLESHOOTING_VI.md). |

## C. Cài x64 Alpha trong VM sạch

**Trạng thái** — Quy trình dưới đây đi theo bộ cài trong mã. Lượt nghiệm thu cài sạch x64 Alpha cần VM sạch và một phiên Administrator. Chỉ sử dụng trong môi trường thử được cấp.

1. **Nhận đúng gói.** Đặt EXE Alpha cạnh `policy-trust.json` và `server-cert.pem` do người vận hành cấp cho đúng Backend. Đối chiếu mã băm và phiên bản qua nguồn tin cậy trước khi mở. Nếu VM còn bản lab, dùng checkpoint sạch hoặc để quản trị viên xử lý bản cũ theo sổ tay. Bộ cài báo nếu thấy thư mục, service hoặc tác vụ cũ.
2. **Mở EXE.** Xác nhận UAC bằng tài khoản quản trị. Chọn tài khoản Windows chuẩn của trẻ, đường dẫn tệp tin cậy nếu được hỏi và địa chỉ HTTPS gốc. Đối chiếu mã chứng chỉ chính xác. Bộ cài kiểm tra HTTPS trước khi ghi cấu hình. Nếu mã sai, hủy và kiểm tra lại nguồn.
3. **Chọn lọc web.** Nhấn Enter để chọn DNS tự động, hoặc gõ `off`. Bản này chỉ bật lọc IPv4 khi trẻ là phiên Windows duy nhất. Xác nhận **Bắt đầu cài?**, chọn có tạo lối tắt Desktop nếu trình cài hỏi, rồi dùng mã ghép một lần ở B6. Thư mục cài cố định. Windows sẽ có mục **OpenGuard Kids x64 (Alpha)** nếu cài thành công.
4. **Kiểm tra.** Đăng nhập tài khoản trẻ, tìm **OpenGuard Kids** trong Start hoặc ở khay hệ thống và đối chiếu Dashboard như B7. Dùng [checklist](QUICK_START_VI.md#checklist-sau-khi-cài). Nếu cài lỗi, ghi nhận thông báo và chuyển người quản lý lab kiểm tra trước khi thử lại.

Các mốc nhìn trên màn hình lấy từ giao diện và mã bộ cài hiện có. Quy định lab yêu cầu bằng chứng quan sát dạng văn bản. [Trang cài](../../templates/parent_install.html) · [Biên bản lab](../../evidence/TASK-084-handoff.md) · [Biên bản Alpha x64](../../evidence/windows-x64-release-20261213.md)

Nếu cài lại Alpha sau khi đã gỡ, kho ProgramData giữ lại có thể làm bộ cài từ chối cài sạch. Nhờ người vận hành lưu trữ bản cũ có kiểm soát hoặc dùng checkpoint sạch. Nếu bản Alpha tương ứng vẫn đang cài, trình cài có lựa chọn cập nhật hoặc sửa và giữ ghép đôi. [Dữ liệu còn lại sau khi gỡ](UNINSTALL_GUIDE_VI.md#d-kiểm-tra-và-dọn-phần-còn-lại)

## Cách đối chiếu mã băm của bộ cài

1. Hỏi người vận hành mã SHA-256 của **đúng tên gói và bản cài**. Mã này dùng để xác nhận tệp tải về trùng từng byte với tệp đã kiểm tra. Mã chứng chỉ của Backend là một giá trị khác.
2. Mở thư mục đã giải nén trong File Explorer. Bấm thanh địa chỉ, gõ `powershell` rồi nhấn Enter để mở PowerShell tại thư mục đó. Lệnh dưới đây chỉ đọc tệp để tính mã băm. Với Alpha, thay tên tệp trong dấu nháy bằng tên EXE Alpha trong bảng ở đầu trang.

   ```powershell
   Get-FileHash -Algorithm SHA256 -LiteralPath '.\OpenGuardKids-Agent-Lab-Setup.exe'
   ```

3. So toàn bộ cột **Hash** với mã đã nhận. Chữ hoa/thường có thể khác. Nếu một ký tự khác, dừng trước khi chạy bộ cài và yêu cầu kiểm tra lại.
