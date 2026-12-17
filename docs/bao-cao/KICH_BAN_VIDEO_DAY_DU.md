# Kịch bản video giới thiệu đầy đủ OpenGuard Kids

Thời lượng dự kiến: **16 phút 50 giây**, gồm 9 phần. Nếu giảng viên giới hạn thời lượng, dùng [bản 9 phút 30](KICH_BAN_VIDEO.md).

Câu chuyện: một gia đình bắt đầu dùng phần mềm, từ lúc đăng ký tài khoản tới lúc xem báo cáo.

- **Trái:** trang phụ huynh trên máy thật. **Phải:** máy ảo của trẻ. Phần 2 chỉ có trang phụ huynh nên quay toàn màn hình.
- **A, B, C** là ba người đọc. Mỗi người nên đọc phần mình sẽ trả lời vấn đáp.
- Đoạn có dấu `>` là lời đọc nguyên văn. Thu lời sau khi quay hình.

## Chuẩn bị

Máy chủ `https://172.30.90.1:8443`, máy ảo `OpenGuardKids-X64-Sach`. Chứng chỉ máy chủ hết hạn lúc **16:57 ngày 22/12/2026**, nên quay xong trước lúc đó.

- [ ] Làm hết mục **1. Chuẩn bị trước ngày quay** trong [bản 9 phút 30](KICH_BAN_VIDEO.md): checkpoint, hai ứng dụng thử, file `bai-tap.exe`, luật ứng dụng, lịch **Cả ngày**.
- [ ] Mở trước trang web và chấp nhận cảnh báo chứng chỉ, để cảnh báo không lọt vào video.
- [ ] Chuẩn bị hai tài khoản phụ huynh giả:

| Tài khoản | Dùng để | Yêu cầu |
| --- | --- | --- |
| **Chính** | Phần 3 đến 8 | Đã có hồ sơ trẻ, đã dùng vài ngày để báo cáo có số liệu |
| **Phụ**, ví dụ `demo.video@example.test` | Phần 2, rồi xóa ở phần 8 | Chưa tồn tại, sẽ tạo ngay khi quay |

- [ ] Điện thoại có ứng dụng xác thực cho tài khoản phụ. Không quay màn hình điện thoại.
- [ ] Quay 1920×1080, trình duyệt phóng 125%, tắt thông báo, tắt tự điền mật khẩu và ẩn thanh dấu trang.

### Thứ tự quay

Thứ tự quay khác thứ tự trong video, để mỗi phần có sẵn trạng thái cần thiết:

1. **Phần 2** (tài khoản phụ).
2. **Phần 8, cảnh 8.4** (gỡ cài đặt và xóa dữ liệu trên máy trẻ), rồi bấm **Gỡ máy** cho máy cũ trên trang phụ huynh.
3. **Phần 3** (cài lại, ghép máy). Sau khi ghép, khởi động lại máy ảo và chỉ đăng nhập tài khoản trẻ.
4. **Phần 4**, **5**, **6**, rồi **8.1**. Phải liền nhau theo đúng thứ tự này.
5. **Phần 7**, khi báo cáo đã có đủ hoạt động.
6. **8.2**, **8.3**, phần **1** và **9**.

Không muốn cài lại thì bỏ 8.4, và ở phần 3 chỉ giới thiệu trang cài, bỏ bước 4–6.

---

## Phần 1 · Mở đầu (0:00–0:45) · A

**Hình:** trang bìa có tên đề tài, trường, môn, giảng viên, thành viên. Sau đó chuyển sang màn hình chia đôi, chỉ chuột vào biểu tượng OpenGuard cạnh đồng hồ máy trẻ.

> Xin chào thầy cô và các bạn. Nhóm em xin giới thiệu OpenGuard Kids, phần mềm giúp gia đình cùng thống nhất cách dùng máy tính cho trẻ từ sáu đến mười một tuổi. Phần mềm có hai phía. Phụ huynh dùng một trang web để đặt luật và xem báo cáo. Trên máy của trẻ có một chương trình áp dụng các luật đó. Trẻ luôn thấy biểu tượng của phần mềm, biết mình có luật gì và vì sao bị chặn. Dữ liệu trong video đều là dữ liệu thử.

## Phần 2 · Tài khoản phụ huynh (0:45–2:50) · A

### 2.1 Đăng ký (0:45–1:15)

1. Mở `https://172.30.90.1:8443/auth/login`, lướt qua trang **Đăng nhập phụ huynh**, bấm **Đăng ký**.
2. Nhập email phụ, mật khẩu từ 10 ký tự, nhập lại mật khẩu.
3. Bấm **Tạo tài khoản**.

> Đầu tiên là trang đăng ký. Phụ huynh chỉ cần email và mật khẩu từ mười ký tự trở lên. Phần mềm không lưu mật khẩu gốc, chỉ lưu bản băm bằng thuật toán Argon2id. Vì vậy người quản lý máy chủ cũng không đọc được mật khẩu của phụ huynh.

### 2.2 Đăng nhập (1:15–1:50)

1. Nhập đúng email, **sai mật khẩu một lần**: trang báo "Email hoặc mật khẩu không đúng."
2. Nhập đúng, bấm **Đăng nhập**, vào **Tổng quan gia đình**.
3. Quay thêm đoạn rê chuột vào **Quên mật khẩu?**, không cần gửi.

> Đây là trang đăng nhập. Nếu nhập sai, trang chỉ báo email hoặc mật khẩu không đúng, không tiết lộ email đó có tồn tại hay không. Sai năm lần thì tài khoản bị khóa mười lăm phút. Nếu quên mật khẩu, phụ huynh có thể yêu cầu đặt lại qua email, khi máy chủ đã bật chức năng gửi thư.

### 2.3 Xác thực hai bước (1:50–2:25)

1. Menu → **Bảo mật tài khoản**. Nhập mật khẩu, bấm **Tạo khoá cài đặt**.
2. **Che khóa khi dựng phim.** Nhập khóa vào điện thoại, nhập mã 6 số, bấm **Xác nhận và bật**.
3. **Che mã khôi phục.** Lưu mã, bấm **Tôi đã lưu mã, đăng nhập lại**.
4. Đăng nhập lại với **Mã xác thực hai bước**.

> Để an toàn hơn, phụ huynh có thể bật xác thực hai bước. Từ lúc này, mỗi lần đăng nhập cần thêm mã sáu số trên điện thoại. Phần mềm cũng cấp các mã khôi phục dùng một lần, phòng khi mất điện thoại. Nhóm em đã che khóa và mã trong video.

### 2.4 Hồ sơ phụ huynh (2:25–2:50)

1. Mở **Hồ sơ phụ huynh**. Nhập **Tên hiển thị**, và "Mẹ" ở **Trẻ gọi bạn là gì?**
2. Chỉ vào **Xem trước trên Tray**, bấm **Lưu hồ sơ**.
3. Bật rồi tắt **Giao diện tối** trong menu.

> Trong hồ sơ, phụ huynh chọn cách con gọi mình, ví dụ mẹ hoặc bố. Cách gọi này sẽ xuất hiện trên máy của trẻ để lời nhắn gần gũi hơn. Trang web cũng có giao diện tối.

## Phần 3 · Bắt đầu sử dụng (2:50–4:50) · A

### 3.1 Trang tổng quan và hồ sơ trẻ (2:50–3:30)

1. Vẫn ở tài khoản phụ: **Tạo hồ sơ trẻ đầu tiên** → nhập **Tên của trẻ** (tên giả) → **Tạo hồ sơ**.
2. Cắt cảnh, chuyển sang **tài khoản chính** đã có dữ liệu. Chữ trên màn hình: "Chuyển sang tài khoản thử đã có dữ liệu".
3. Lướt trang tổng quan: thẻ của trẻ, **Chờ bạn duyệt**, **Xu hướng sử dụng 7 ngày**, **Hoạt động chặn**, menu bên trái.

> Sau khi đăng nhập, phụ huynh tạo hồ sơ cho con. Một phụ huynh có thể có nhiều con, mỗi con có thể dùng nhiều máy, và mỗi hồ sơ có luật riêng. Nhóm em chuyển sang tài khoản đã có dữ liệu. Trang tổng quan cho thấy hôm nay con đã dùng bao lâu, còn bao nhiêu phút, máy có đang kết nối hay không và có yêu cầu nào đang chờ duyệt.

### 3.2 Cài phần mềm và ghép máy (3:30–4:50)

1. Trái: bấm **Thêm máy**, lướt trang **Cài lên máy của …**.
2. Không bấm tải từ trang này: trang của máy chủ thử phát bộ cài cũ.
3. Phải: đăng nhập tài khoản quản trị, mở thư mục `C:\Users\Public\Desktop\OpenGuardKids`, chạy `OpenGuardKids-Setup-MOI-4.exe`.
4. Chọn tài khoản Windows của trẻ. So **Mã chứng chỉ** với trang bên trái, giống hệt thì gõ `c`. Nhập địa chỉ `https://172.30.90.1:8443`. Ở câu hỏi lọc web nhấn Enter.
5. Trái: bấm **Tạo mã ghép**. Phải: nhập mã (mã không hiện khi gõ). **Che mã khi dựng.**
6. Khởi động lại máy ảo, **chỉ** đăng nhập tài khoản trẻ. Trái: máy mới hiện **Vừa liên lạc**. Cắt đoạn chờ.
7. Phải: bấm biểu tượng OpenGuard, lướt bốn tab **Hôm nay**, **Em đã dùng**, **Bố mẹ**, **Ý kiến**. Tên tab "Bố mẹ" có thể đổi theo cách gọi đã đặt.

> Để áp dụng luật, phụ huynh cài chương trình lên máy của con. Trang này hướng dẫn từng bước. Bộ cài cho phụ huynh so mã chứng chỉ, để chắc chắn đang kết nối đúng máy chủ.
>
> Tiếp theo, phụ huynh tạo mã ghép. Mã có tám ký tự, chỉ dùng một lần và hết hạn sau mười phút. Nhập mã cũng là lúc phụ huynh xác nhận đồng ý cài phần mềm cho con.
>
> Sau khi khởi động lại, máy mới xuất hiện trên trang phụ huynh. Trên máy của trẻ, phần mềm tự chạy và hiện biểu tượng cạnh đồng hồ. Cửa sổ của trẻ có các mục thời gian hôm nay, hoạt động đã dùng, nhờ bố mẹ giúp và gửi ý kiến.

## Phần 4 · Quản lý thời gian (4:50–7:20) · B

**Trước khi quay:** hạn mức cần đặt = **số phút đã dùng hôm nay + 12**. Điền đúng ô **Ngày thường** hoặc **Cuối tuần**.

### 4.1 Đặt hạn mức và lịch (4:50–5:40)

1. Phải: mở `game-lab.exe` và `study-lab.exe`, để cả hai cùng thấy.
2. Trái: **Hạn mức** → nhập số phút → **Lưu hạn mức**. Ô khóa màn hình Windows để **không chọn**.
3. Phải: số phút còn lại đổi trong 60 giây.
4. Trái: **Lịch tuần**, mở **Mẫu có sẵn**, bấm **Sau giờ học** để xem lưới giờ. **Không lưu**, rời trang.

> Ở trang hạn mức, phụ huynh đặt số phút riêng cho ngày thường và cuối tuần. Nhóm em đặt một mức vừa đủ để sắp hết giờ. Sau khi lưu, máy của trẻ nhận luật mới trong vòng sáu mươi giây.
>
> Ngoài số phút, phụ huynh có thể đặt lịch tuần, chọn từng khung ba mươi phút được phép dùng trò chơi. Có sẵn một số mẫu, ví dụ chỉ cho dùng sau giờ học.

### 4.2 Cảnh báo và hết giờ (5:40–7:20)

1. Phải: quay liên tục khoảng 13 phút, thỉnh thoảng di chuột vì bỏ máy quá 5 phút thì không tính giờ.
2. Giữ các đoạn: báo còn **10**, **5**, **1 phút**; đếm ngược 60 giây; trò chơi đóng. Chữ ở mỗi chỗ cắt: "Đã cắt thời gian chờ".
3. `study-lab` vẫn mở. Mở lại `game-lab.exe`: bị đóng, có lý do.

> Phần mềm chỉ tính lúc trẻ thật sự dùng máy. Khi khóa màn hình hoặc bỏ máy quá năm phút, thời gian không bị trừ.
>
> Trẻ không bị ngắt đột ngột. Phần mềm báo trước khi còn mười phút, năm phút và một phút.
>
> Khi hết giờ, em có thêm sáu mươi giây để lưu bài. Đồng hồ đếm ngược hiện rõ trên màn hình.
>
> Hết sáu mươi giây, trò chơi được đóng. Ứng dụng học tập vẫn dùng bình thường. Nếu em mở lại trò chơi, phần mềm cho biết hôm nay đã hết hạn mức, chứ không chặn trong im lặng.

## Phần 5 · Trẻ và bố mẹ trao đổi (7:20–9:50) · B

Quay ngay sau phần 4, khi trò chơi đang bị chặn vì hết giờ.

### 5.1 Xin thêm giờ (7:20–8:05)

1. Phải: tab **Hôm nay** → **Xin thêm 15 phút** → chọn một câu viết sẵn → gửi.
2. Trái: tải lại **Tổng quan gia đình** → **Chờ bạn duyệt** → **Duyệt**.
3. Phải: thời gian tăng 15 phút, mở lại được `game-lab.exe`.

> Trẻ cũng có tiếng nói. Khi cần, em bấm xin thêm mười lăm phút và có thể kèm lý do. Yêu cầu xuất hiện trên trang của phụ huynh. Phụ huynh duyệt hoặc từ chối, và em luôn nhận được câu trả lời. Ở đây yêu cầu được duyệt, thời gian tăng lên và trò chơi mở lại được.

### 5.2 Nhiệm vụ thưởng giờ (8:05–8:45)

1. Trái: **Cài đặt khác** → **Nhiệm vụ và thưởng** → tên "Dọn bàn học", **5** phút → **Giao nhiệm vụ**.
2. Phải: ở nhiệm vụ vừa giao bấm **Báo đã làm xong**.
3. Trái: tải lại trang → **Duyệt thưởng**. Phải: thời gian tăng thêm 5 phút.

> Phụ huynh có thể khuyến khích con bằng nhiệm vụ. Ví dụ, dọn bàn học được thưởng năm phút. Khi làm xong, trẻ báo lại trên máy. Giờ thưởng chỉ được cộng sau khi phụ huynh duyệt, và mỗi nhiệm vụ chỉ được cộng một lần.

### 5.3 Gửi ý kiến (8:45–9:15)

1. Phải: tab **Ý kiến** → chủ đề **Giờ chơi** → viết một câu → gửi.
2. Trái: ở thẻ của trẻ bấm **Ý kiến** → **Trả lời con** → viết câu trả lời → **Gửi cho con**.
3. Phải: câu trả lời hiện ra.

> Nếu chưa đồng ý với một luật, trẻ có thể gửi ý kiến, mỗi ngày tối đa ba lần. Bố mẹ đọc và trả lời ngay trên trang này. Gửi ý kiến không tự làm thay đổi luật, nhưng giúp cả nhà trao đổi với nhau.

### 5.4 Khóa trò chơi từ xa (9:15–9:50)

1. Mở sẵn `game-lab.exe`. **Quay liền mạch, không cắt.**
2. Trái: bấm **Khoá trò chơi**. Phải: trò chơi đóng, OpenGuard báo bố mẹ đã khóa.
3. Trái: bấm **Mở khoá trò chơi**.

> Khi cần con dừng ngay, phụ huynh bấm khóa trò chơi. Lệnh đi qua kết nối WebSocket. Đề bài yêu cầu dưới năm giây, nên đoạn này được quay liền mạch. Ứng dụng học tập vẫn dùng được, và phụ huynh có thể mở khóa bất cứ lúc nào.

## Phần 6 · Ứng dụng và trang web (9:50–12:40) · C

### 6.1 Chặn ứng dụng (9:50–10:50)

1. Trái: **Ứng dụng**, chỉ vào **Thời lượng theo nhóm mỗi ngày** và **Dấu vân tay (SHA-256)**.
2. Luật `game-lab` đổi sang **Chặn** → **Lưu danh sách**. Chờ máy trẻ nhận luật.
3. Phải: mở `game-lab.exe`: bị đóng, có cửa sổ giải thích. Bấm **Em đã hiểu**.
4. Phải: mở `bai-tap.exe`: cũng bị đóng.

> Ở trang ứng dụng, phụ huynh cho phép hoặc chặn từng ứng dụng. Có thể đặt thời lượng riêng cho nhóm học tập và nhóm trò chơi. Khi trẻ mở ứng dụng bị chặn, phần mềm đóng nó, rồi cho biết lý do và ai đặt luật.
>
> Nếu đổi tên file thì sao? Đây là bản sao của trò chơi, đã đổi tên thành bài tập. Phần mềm so dấu vân tay SHA hai năm sáu của nội dung file, nên vẫn nhận ra và chặn lại.

### 6.2 Chặn trang web (10:50–11:30)

1. Trái: **Trang web** → `example.net` → **Chặn** → **Lưu danh sách**. Chờ máy trẻ nhận luật.
2. Phải: mở cửa sổ InPrivate **mới**, vào `http://example.net`: bị chặn, có lý do. Vào `https://example.com`: mở được.

> Với trang web, phần mềm có bộ lọc DNS chạy ngay trên máy của trẻ. Nhóm em dùng trang thử nghiệm example chấm net. Khi chặn một tên miền, các tên miền con cũng bị chặn. Trang khác vẫn mở bình thường.

### 6.3 Lọc theo nhóm và tìm kiếm an toàn (11:30–12:10)

1. Trái: bật **Lọc theo nhóm**, đặt **Không phù hợp lứa tuổi** là **Chặn** → **Lưu nhóm và trang luôn mở**. Để tắt ô chặn trang chưa phân loại.
2. Trái: ở **Thử một trang web**, thử `age-blocked-01.example` (bị chặn), rồi `wikipedia.org` (cho phép).
3. Trái: chỉ vào **Trang luôn mở được**.
4. Phải: Command Prompt, chạy `nslookup www.google.com`, chỉ dòng `forcesafesearch.google.com`.

> Phụ huynh không cần nhập từng trang. Phần mềm có danh mục hai trăm bốn mươi mục, chia thành sáu nhóm nội dung. Có thể thử một trang mà không cần mở nó. Trang của trường học và trang cứu hộ do gia đình khai báo luôn mở được.
>
> Google cũng được chuyển sang chế độ tìm kiếm an toàn, như kết quả nslookup trên màn hình.

### 6.4 Báo chặn nhầm (12:10–12:40)

1. Phải: mở lại `http://example.net`. Cửa sổ giải thích có thể chỉ hiện lại sau khoảng 1 phút. Bấm **Báo chặn nhầm** → gửi.
2. Trái: **Yêu cầu của trẻ** → **Xin mở trang / Báo chặn nhầm** → **Từ chối**.
3. Phải: tab **Bố mẹ** có câu trả lời.

> Bộ lọc có thể chặn nhầm. Khi đó, trẻ gửi báo cáo để bố mẹ xem lại. Nếu bố mẹ cho phép, trang được thêm vào danh sách luôn mở. Nếu từ chối, em cũng thấy câu trả lời.

## Phần 7 · Báo cáo và minh bạch (12:40–14:10) · A

1. Trái: **Báo cáo**: biểu đồ **Theo ngày** và **Theo tuần** (20 giây).
2. Trái: **Ứng dụng dùng nhiều**, **Trang web mở nhiều**, **Lần chặn và xin giờ** (20 giây).
3. Trái: **Cài đặt khác** → **Xem báo cáo dành cho trẻ** (15 giây). Phải: tab **Em đã dùng**, mở **Bố mẹ đã đổi gì**.
4. Trái: **Nhật ký thay đổi** → **Xem trước và sau** (20 giây).
5. Thu hẹp cửa sổ trình duyệt để thấy giao diện cỡ điện thoại (15 giây).

> Sau một thời gian sử dụng, phụ huynh xem được thời lượng theo ngày và theo tuần, những ứng dụng và trang web dùng nhiều nhất, số lần bị chặn và các yêu cầu của con.
>
> Trẻ cũng xem được những số liệu này, trình bày bằng câu chữ đơn giản. Em còn biết bố mẹ vừa đổi luật gì, trước đó là bao nhiêu.
>
> Mọi thay đổi đều nằm trong nhật ký, gồm người đổi, thời điểm, địa chỉ IP, giá trị trước và sau.
>
> Phần mềm chỉ lưu tên ứng dụng, tên miền và thời lượng. Phần mềm không đọc tin nhắn, không ghi phím gõ, không chụp màn hình và không lưu địa chỉ trang đầy đủ.
>
> Khi thu hẹp cửa sổ, giao diện tự sắp xếp lại cho màn hình cỡ điện thoại.

## Phần 8 · An toàn và dữ liệu (14:10–16:15) · C

### 8.1 Khi mất mạng (14:10–14:55)

Quay ngay sau phần 6, khi `game-lab` còn bị chặn. Trên máy thật mở PowerShell quyền quản trị, chạy hai lệnh trong **cùng một cửa sổ**, ngoài khung hình.

1. Ngắt đường từ máy ảo tới máy chủ:

```powershell
$card = Get-VMNetworkAdapter -VMName "OpenGuardKids-X64-Sach" | Where-Object SwitchName -eq "OpenGuardKids-Demo"; $card | Disconnect-VMNetworkAdapter
```

2. Phải: mở `game-lab.exe`: vẫn bị chặn.
3. Nối lại:

```powershell
$card | Connect-VMNetworkAdapter -SwitchName "OpenGuardKids-Demo"
```

4. Trái: máy trở lại **Vừa liên lạc**, lần chặn vừa rồi có trong **Lần chặn và xin giờ**.

> Khi mất kết nối với máy chủ, máy của trẻ vẫn áp dụng luật đã lưu. Sự kiện được giữ lại và gửi lên khi có mạng, không bị đếm hai lần. Nếu mất kết nối quá bảy ngày, phần mềm ngừng các luật chặn này. Nhóm em chọn cách đó để trẻ không bị chặn mãi chỉ vì lỗi mạng.

### 8.2 Kiểm thử tự động (14:55–15:25)

Trên máy thật, mở PowerShell tại `G:\open`, chạy từng lệnh. Chữ trên màn hình: **"Kiểm thử mô phỏng, không đổi đồng hồ Windows"**.

```powershell
.\.venv\Scripts\python.exe scripts\verify_task012_lockout.py
```

```powershell
.\.venv\Scripts\python.exe scripts\verify_task035_policy_integrity.py
```

```powershell
.\.venv\Scripts\python.exe scripts\verify_task048_clock_rollback.py
```

> Nhóm em cũng viết các bài kiểm thử tự động. Bài thứ nhất kiểm tra việc khóa tài khoản sau năm lần sai. Bài thứ hai kiểm tra luật bị sửa đổi sẽ bị từ chối. Bài thứ ba mô phỏng lùi đồng hồ ba giờ, và trẻ không được thêm thời gian.

### 8.3 Quyền với dữ liệu (15:25–15:50)

Dùng **tài khoản phụ**, kiểm tra kỹ email trước khi bấm. Thao tác này không hoàn tác được.

1. **Hồ sơ phụ huynh** → **Xem cách xóa tài khoản**. Nhập mật khẩu và mã 6 số, bấm **Xóa vĩnh viễn tài khoản**, gõ `XOA TAI KHOAN`.
2. Trang báo **Đã xóa tài khoản trên máy chủ**.

> Dữ liệu hoạt động được giữ tối đa chín mươi ngày. Phụ huynh có thể xóa toàn bộ dữ liệu của con, hoặc xóa cả tài khoản như trên màn hình. Phần mềm yêu cầu xác nhận lại để tránh bấm nhầm.

### 8.4 Gỡ cài đặt (15:50–16:15)

1. Phải: tài khoản quản trị → **Settings → Apps → Installed apps** → **OpenGuard Kids x64 (Alpha)** → **Uninstall**.
2. Khi được hỏi xóa dữ liệu, gõ `c`. Chờ dòng báo đã gỡ.

> Phần mềm không ẩn mình và không chống gỡ. Phụ huynh dùng tài khoản quản trị để gỡ như một ứng dụng bình thường. Trình gỡ trả lại cấu hình DNS ban đầu và hỏi có xóa dữ liệu trên máy hay không.

## Phần 9 · Kết thúc (16:15–16:50) · A

**Hình:** trang tổng quan, rồi trang kết có tên nhóm và lời cảm ơn.

> Như vậy, OpenGuard Kids giúp phụ huynh đặt luật, còn trẻ hiểu luật và được lên tiếng. Phiên bản hiện tại đã được thử trên Windows 11 trong máy ảo. Phần mềm chưa được kiểm chứng trên Windows 10, và bộ cài chưa có chữ ký số. Đây là những việc nhóm em sẽ tiếp tục hoàn thiện. Xin cảm ơn thầy cô và các bạn đã theo dõi.

---

## Bảng kiểm khi tập

| Cảnh | Phải thấy được | Đạt |
| --- | --- | --- |
| 2.1–2.2 | Đăng ký được, báo lỗi khi sai mật khẩu, đăng nhập được | ☐ |
| 2.3 | Đăng nhập lại cần mã 6 số | ☐ |
| 3.2 | Máy mới báo **Vừa liên lạc** | ☐ |
| 4.2 | Đủ báo 10, 5, 1 phút; 60 giây lưu bài; trò chơi đóng, học tập còn mở | ☐ |
| 5.1–5.2 | Tăng đúng 15 phút, rồi đúng 5 phút | ☐ |
| 5.3 | Câu trả lời của bố mẹ hiện trên máy trẻ | ☐ |
| 5.4 | Trò chơi đóng trong 5 giây | ☐ |
| 6.1 | `game-lab.exe` và `bai-tap.exe` đều bị đóng, có lý do | ☐ |
| 6.2–6.3 | `example.net` bị chặn, `example.com` mở được, có `forcesafesearch` | ☐ |
| 7 | Các báo cáo có số liệu, nhật ký có thay đổi vừa làm | ☐ |
| 8.1 | Mất mạng vẫn chặn, nối lại thì có lần chặn trong báo cáo | ☐ |
| 8.2 | Cả ba bài kết thúc bằng `PASS` | ☐ |
| 8.4 | Gỡ xong, vẫn vào mạng được | ☐ |

Cảnh nào không đạt thì sửa, hoặc bỏ cảnh cùng lời đọc của cảnh đó. Không dựng hình để giả kết quả.

**Không quay:** khóa màn hình Windows khi hết giờ và Windows 10, vì chưa có bằng chứng kiểm thử.

## Dựng phim và đăng YouTube

1. Đầu mỗi phần chèn tiêu đề khoảng 2 giây. Thêm phụ đề tiếng Việt.
2. Làm mờ mật khẩu, mã ghép, khóa xác thực, mã khôi phục và email thật. Xem lại toàn bộ video một lượt chỉ để tìm các thông tin này.
3. Đăng ở chế độ **Không công khai (Unlisted)**. Không chọn **Riêng tư**, vì giảng viên sẽ không mở được.
4. Mở link trong cửa sổ ẩn danh, rồi mới nộp.

Tiêu đề: **OpenGuard Kids – Giới thiệu phần mềm quản lý thời gian dùng máy tính của trẻ | Nhóm [...]**

Mô tả, sửa các mốc theo video đã dựng:

```text
Video giới thiệu đồ án OpenGuard Kids. Toàn bộ dữ liệu trong video là dữ liệu thử.
Nhóm: [...]   Môn học: [...]   Giảng viên: [...]
0:00 Mở đầu
0:45 Đăng ký, đăng nhập, xác thực hai bước
2:50 Tạo hồ sơ, cài đặt và ghép máy
4:50 Hạn mức và lịch tuần
7:20 Xin thêm giờ, nhiệm vụ, ý kiến, khóa từ xa
9:50 Chặn ứng dụng và trang web
12:40 Báo cáo và minh bạch
14:10 Mất mạng, kiểm thử, xóa dữ liệu, gỡ cài đặt
16:15 Kết thúc
```
