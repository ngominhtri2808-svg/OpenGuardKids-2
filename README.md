# OpenGuard Kids — bản học cá nhân

Bản lab có backend FastAPI, dashboard phụ huynh và Windows Service dùng chung dữ liệu với tray. Xem [PROGRESS.md](PROGRESS.md) để biết kết quả kiểm thử và các bước nghiệm thu đang mở.

Bản **x64 Alpha** có bộ cài độc lập và runtime đi kèm trong `dist/release-x64`. Bản này dùng backend HTTPS riêng. Xem [cách cài](docs/trien-khai/INSTALLATION_GUIDE.md), [cách build và ký](docs/trien-khai/BUILD_GUIDE.md) và [ma trận nghiệm thu](docs/phat-hanh/WINDOWS_TEST_MATRIX.md). Lượt ghép đôi đang chạy trong VM tiếp tục dùng quy trình cập nhật lab cũ.

> **Trạng thái ngày 12/12/2026:** 83/84 TASK Done; chỉ còn TASK-084 (một người khác chạy cài sạch theo [hướng dẫn bàn giao](evidence/TASK-084-handoff.md)). Windows Service + Tray thực thi quota, lịch, khóa ứng dụng theo policy, lọc DNS/SafeSearch và thưởng giờ trên VM Windows 11, kể cả khi mất kết nối máy chủ. Bộ cài sạch: `dist/OpenGuardKids-Agent-Lab-Setup.exe` (SHA-256 ghi trong `evidence/TASK-084-independent-run.md`). Hồi quy mã cuối: 80 PASS, 0 FAIL, 2 NOT RUN (`031_service_store`, `032_http_csrf`) trong 82 bài. Các mục theo TASK bên dưới là nhật ký phát triển; câu “còn In Progress/chưa nối” trong đó phản ánh thời điểm viết — trạng thái hiện hành nằm ở [Checklist](Checklist_OpenGuard_Kids.md) và [PROGRESS.md](PROGRESS.md).

Phạm vi hoàn thiện bản cá nhân hiện tại là Windows 11 x64. Tài liệu nguồn yêu cầu thêm Windows 10 x64, nhưng chủ dự án đã loại hệ điều hành đó khỏi cổng hoàn thành bản cá nhân ngày 08/12/2026. Dự án chưa có bằng chứng tương thích Windows 10.

> **Giao diện (13/12/2026):** màu, cỡ chữ, khoảng cách và chế độ tối nằm ở `static/css/tokens.css`; thành phần chung và bố cục phụ huynh ở `static/css/parent.css`; trang trẻ em ở `static/css/child.css`. Template không có khối `<style>` riêng. Macro biểu tượng và trạng thái trống ở `templates/_ui.html`, biểu tượng ở `static/icons.svg`. Xem thử bằng bản demo `app.dashboard_demo` (`/parent-preview`, `/login-preview`, `/register-preview`, `/quota-preview`…). Khi sửa CSS/JS, tăng tham số `?v=` trong link để trình duyệt tải bản mới. Báo cáo đầy đủ: `docs/phat-hanh/UI_UX_REDESIGN_REPORT.md`.
>
> **Môi trường và chữ "lab":** đặt biến `OGK_ENVIRONMENT=production` cho backend để ẩn nhãn "Môi trường lab" và các ghi chú lab ở trang đăng ký. Không đặt, hoặc đặt giá trị khác, thì giữ chữ lab (mặc định an toàn vì sản phẩm mới nghiệm thu trong lab). Từ 15/12/2026, biến này còn tắt trang tài liệu API và bắt buộc HTTPS; chạy máy chủ thật bằng `scripts/run_production.py` theo [INTERNET.md](docs/trien-khai/INTERNET.md). Trang Jinja dùng `{% if ogk_is_lab() %}`; trang trả nguyên tệp dùng `<!--ogk:lab-->…<!--ogk:else-->…<!--/ogk:lab-->` (xem `app/deployment.py`).
>
> **Thông báo yêu cầu mới (tuỳ chọn):** nút "Báo khi có yêu cầu mới" trong menu trái. Chỉ bật khi phụ huynh bấm và trình duyệt cho phép; khi trang phụ huynh đang mở, `static/js/notify.js` hỏi `/parent/pending-summary` mỗi phút. API chỉ trả số đếm, không có tên con hay trang web, và không gia hạn phiên đăng nhập.
>
> **Điều hướng phụ huynh:** mọi trang phụ huynh kế thừa `templates/_parent_base.html` (đặt `nav_active`; trang của một trẻ cần `child_id`, `child_name`), gồm menu trái `_parent_sidebar.html` và thanh dưới trên điện thoại `_parent_tabbar.html`. `parent_login.html`, `parent_register.html` và `parent_totp.html` được trả nguyên tệp, không qua Jinja: khi sửa menu chung phải chép lại vào `parent_totp.html`, `scripts/verify_parent_navigation.py` sẽ báo nếu lệch. `static/js/ui.js` lo chế độ tối (`ogk-theme`), gọi API kèm CSRF, hộp xác nhận và thông báo nổi; `shell.js` lo menu trượt trên màn hình hẹp, đổi trẻ và đăng xuất. Từ 1025px, menu trái là cột biểu tượng, tự mở khi rê chuột hoặc dùng phím Tab (chỉ bằng CSS trong `parent.css`).

## Sơ đồ thư mục

| Thư mục hoặc file | Nội dung |
| --- | --- |
| `tai-lieu-goc/` | Đề bài, phạm vi, quy tắc an toàn, checklist bản Word, danh mục phân loại 240 mục |
| `Checklist_OpenGuard_Kids.md`, `PROGRESS.md` | Checklist 84 TASK và tiến độ |
| `PRIVACY.md`, `LAB_WINDOWS_VM.md` | Quyền riêng tư và hướng dẫn máy ảo |
| `decisions/`, `evidence/` | Quyết định thiết kế và biên bản kiểm thử, tên file theo số TASK |
| `app/`, `templates/`, `static/`, `catalogs/` | Mã nguồn, giao diện và danh mục |
| `scripts/` | Script chạy, đóng gói, cài đặt và kiểm thử; xem `scripts/README.md` |
| `docs/user-guide/` | Hướng dẫn cho người dùng |
| `docs/trien-khai/` | Cách build, cài và chạy máy chủ |
| `docs/phat-hanh/` | Ghi chú phát hành, ma trận kiểm thử, báo cáo bảo mật, giao diện và tương thích |
| `design/` | Trang xem thử giao diện, do bản demo phục vụ |
| `dist/` | Bộ cài đã đóng gói; log hồi quy cũ ở `dist/regression-logs/` |
| `_cho-xoa/` | File thừa chờ chủ dự án duyệt xóa |
| `data/`, `.local-certs/`, `.venv/` | Dữ liệu, khoá và môi trường Python của máy này; không chia sẻ |

## Yêu cầu

- CPython 3.11 trở lên trên Windows (bản cài từ python.org hoặc Microsoft Store). Tránh Python MSYS2/MinGW cho virtualenv này vì một số phụ thuộc cần wheel ABI Windows chuẩn.
- Chạy agent trong VM Hyper-V được cấp phép, dưới tài khoản Windows chuẩn đã chỉ định.

## Cài và chạy bản tích hợp trong lab

1. Trên máy chủ lab, cài phụ thuộc bằng lệnh trong mục dưới. Nạp khóa dữ liệu, khóa thiết bị và khóa ký chính sách bằng các script `scripts/initialize_parent_lab_secret.ps1`, `scripts/initialize_device_token_key.ps1` và `scripts/initialize_policy_signing_key.ps1`. Giữ cùng bộ khóa giữa các lần mở cơ sở dữ liệu đó. Tạo chứng chỉ HTTPS cho IP lab theo TASK-017/078. Khởi động backend với `scripts/start_lab_backend.ps1 -Certificate <PEM> -PrivateKey <KEY> -ListenAddress <IP-lab>`. Dùng cơ sở dữ liệu thử riêng qua `-DatabasePath` khi chạy nghiệm thu.
2. Mở `/auth/register` qua HTTPS và tạo tài khoản thử, ví dụ `parent.lab@example.test`, với mật khẩu riêng từ 10 ký tự do người thử chọn. Đăng nhập, tạo hồ sơ trẻ tổng hợp, lưu quota hoặc lịch, xác nhận đồng ý ghép đôi và tạo mã mới. Xuất khóa công khai bằng `scripts/export_policy_trust.py`, lấy SHA-256 chứng chỉ bằng `scripts/certificate_pin.py`, rồi chuyển khóa công khai và CA/chứng chỉ lab sang VM.
   Từ 13/12/2026, phụ huynh không cần chuyển file bằng tay: ở thẻ của trẻ bấm **Cài lên máy của …** (`/parent/children/<id>/install`) để xem từng bước, mã chứng chỉ và tạo mã ghép. Trên máy của trẻ mở `/install`, không cần đăng nhập, để tải `OpenGuardKids-Setup.zip` gồm bộ cài, `policy-trust.json` và `server-cert.pem`. Máy chủ lấy bộ cài từ `dist/`. Trang chỉ hoạt động khi backend chạy qua `scripts/run_https.py`. Bộ cài vẫn chỉ chạy trong VM Hyper-V. Kiểm bằng `scripts/verify_install_guide.py`.
3. Trong VM có checkpoint và CPython x64 + Tkinter đã cài cho mọi người dùng trong `Program Files`, đặt `policy-trust.json` và `server-cert.pem` cạnh `dist/OpenGuardKids-Agent-Lab-Setup.exe` rồi chạy EXE từ PowerShell Administrator. Bộ cài hỏi bằng tiếng Việt, tự tìm Python và hai file đó, hiện mã chứng chỉ để đối chiếu, kiểm tra kết nối máy chủ và cho nhập lại khi sai. EXE là bộ cài lab chưa ký số. Phương án ZIP chạy `scripts/install_agent.ps1` với `-ChildAccount`, `-ServerOrigin`, `-CertificatePin`, `-PolicyTrustFile` và `-PythonExecutable`. Dùng `-ServerCaFile` khi CA lab chưa có trong kho tin cậy. Nhập mã ghép tại prompt. Để tạo lại EXE và ZIP, chạy `python scripts/build_agent_package.py --exe` trên Windows x64.
4. Trong phiên Windows chuẩn đã chọn, mở tray bằng `& "$env:ProgramFiles\OpenGuardKids\.venv\Scripts\pythonw.exe" "$env:ProgramFiles\OpenGuardKids\app\tray_agent.py"`. Từ PowerShell Administrator của VM, chạy `Start-Service OpenGuardKidsLearningService`. Xác nhận icon và số phiên bản chính sách trên service. Có thể đăng ký tray khi đăng nhập bằng `--enable-startup` trong đúng tài khoản chuẩn. Từ bản 12/12/2026, bộ cài đặt service tự khởi động cùng Windows và tạo tác vụ `OpenGuard Kids Tray` mở tray khi tài khoản trẻ đăng nhập, nên không cần chạy lại hai lệnh này sau khi khởi động lại máy. Trước khi trẻ đăng nhập, service chỉ chờ, không tính giờ hay chặn. Khi trẻ đã đăng nhập mà không có tray, service vẫn tự dừng (90 giây lúc đầu, 30 giây khi mất tray). Phụ huynh có thể đặt **mã thoát** 4–8 chữ số ở thẻ của trẻ trên dashboard; khi đó "Tắt OpenGuard" trên tray phải có mã, kể cả khi mất mạng. Sai 5 lần thì phải chờ 5 phút. Quên mã thì đặt mã mới trên dashboard. Để bật proxy DNS cho máy đã ghép đôi, chạy `python -m app.windows_service set-dns-upstream <IPv4>` (hoặc `off`) bằng Administrator rồi khởi động lại service.
5. Khi muốn gỡ service, chạy `& "$env:ProgramFiles\OpenGuardKids\uninstall_agent.ps1"` từ PowerShell Administrator trong VM. Chạy tray với `--disable-startup` ở tài khoản đã đăng ký nếu cần gỡ tự khởi động. Dữ liệu phục vụ nghiệm thu được giữ sau gỡ service. Để thử xóa theo yêu cầu, dùng hồ sơ tổng hợp riêng và thực hiện từ dashboard khi agent còn kết nối được.

Proxy DNS UDP/TCP trên `127.0.0.1:53` tự bật sau khi cài. Khi trẻ đăng nhập và biểu tượng khay hoạt động, service chuyển DNS IPv4 của Windows sang proxy và dùng DNS của mạng hiện tại làm upstream. Service trả DNS cũ khi trẻ đăng xuất, khi dừng và khi gỡ. Quản trị viên tắt bằng `python -m app.windows_service set-dns-upstream off`. Script `lab_dns.ps1` sao lưu, đổi và khôi phục cấu hình, chỉ chạy trong VM lab. DNS IPv6 và DNS mã hóa của trình duyệt chưa được lọc. App Controller xét mọi ứng dụng chạy dưới tài khoản trẻ đã chọn, khớp theo SHA-256 hoặc theo tên file khi luật không có SHA-256. Thành phần giao diện Windows và chính agent không bao giờ bị đóng. Lọc theo nhóm 6–11 tuổi, ngân sách nhóm và trang luôn mở được mô tả trong [biên bản bổ sung](evidence/assignment-gaps-20261212.md); các phần này có trong mã nhưng chưa có trong bộ cài hiện tại. Xem thêm [runbook VM](LAB_WINDOWS_VM.md).

Tray hiện hiển thị hạn mức, ân hạn và trạng thái kết nối, đồng thời gửi yêu cầu thêm giờ và báo chặn nhầm qua service. Theo quyết định đã duyệt ở TASK-077, bản này khóa ứng dụng theo policy thay vì khóa toàn phiên Windows. Phụ huynh có thể bấm **Khoá ngay** trên thẻ hồ sơ trẻ ở `/parent/dashboard` để đóng và chặn nhóm Trò chơi ngay (ứng dụng học tập và đường cứu hộ vẫn dùng được), bấm **Mở khoá** để trả về hạn mức/lịch; kiểm tra bằng `scripts/verify_manual_lock.py`. Phần còn lại của README ghi các phép thử thành phần từ những mốc trước.

Sau khi hết ân hạn hoặc ngoài ô lịch cho phép, service áp hạn mức với ứng dụng được phụ huynh xếp nhóm trò chơi và với các nhóm đặt “Theo hạn mức và lịch”. Khi phụ huynh duyệt thêm 15 phút, agent tính lại hạn mức trên cùng bộ đếm ngày. Thời lượng có tiêu điểm của mọi ứng dụng trong tài khoản trẻ đi vào biểu đồ ngày/tuần và báo cáo ứng dụng sau khi đồng bộ. Có thể chạy `scripts/verify_task077_managed.py` để mô phỏng D1 và `scripts/verify_task078_loopback.py` để chạy ma trận tích hợp trên HTTPS/WSS loopback dùng dữ liệu tạm.

## Cài đặt trên Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Kiểm tra interpreter trước khi cài: `python -c "import sys, sysconfig; print(sys.executable); print(sysconfig.get_platform())"`. Nếu đường dẫn nằm dưới `C:\msys64` hoặc platform có `mingw`, hãy chọn CPython Windows chuẩn rồi tạo lại `.venv`.

Nếu PowerShell chặn kích hoạt môi trường, có thể gọi trực tiếp `.\.venv\Scripts\python.exe` và `.\.venv\Scripts\uvicorn.exe`.

## Chạy máy chủ

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/health` để xem trạng thái API, hoặc `http://127.0.0.1:8000/docs` để xem tài liệu tương tác tự tạo bởi FastAPI. Máy chủ chỉ lắng nghe trên máy cục bộ.

## Đăng ký và đăng nhập phụ huynh cục bộ (lab)

Route đăng nhập dùng Argon2id, khóa tài khoản sau 5 lần sai trong 15 phút, phiên server-side 12 giờ, cookie HttpOnly/SameSite=Lax, token CSRF và giới hạn IP của `/auth`. Đã có đăng ký phụ huynh tại `/auth/register`; email được mã hóa, mật khẩu băm Argon2id, đăng ký có CSRF và giới hạn 5 lần/phút theo IP. Đăng ký không tự đăng nhập; sau khi tạo tài khoản, vào `/auth/login`. Tên/email không được in ra log bởi luồng đăng ký.

### Quản trị nền tảng

Người vận hành cấu hình `OGK_PLATFORM_ADMIN_IDS` bằng các ID tài khoản phân cách bằng dấu phẩy. Lấy ID của tài khoản được chọn từ phản hồi `/auth/session` khi tài khoản đó đã đăng nhập. Bật xác thực hai bước cho tài khoản, khởi động lại Backend sau khi đổi cấu hình, rồi truy cập `/admin`. Trang quản trị hiển thị số liệu tổng hợp về tài khoản và thiết bị. Tài khoản phụ huynh vẫn dùng Dashboard riêng theo quyền sở hữu. Gỡ ID khỏi cấu hình và khởi động lại Backend để thu hồi quyền quản trị.

### Gửi thư xác minh và đặt lại mật khẩu

Thiết lập các biến môi trường dưới tài khoản chạy Backend rồi khởi động lại tiến trình.

| Biến | Giá trị |
| --- | --- |
| `OGK_MAIL_ORIGIN` | Địa chỉ HTTPS chính thức của Dashboard, gồm cổng nếu cần, ví dụ `https://guard.example.org`. |
| `OGK_SMTP_HOST`, `OGK_SMTP_PORT` | Máy chủ SMTP dùng TLS ngay khi kết nối, cổng mặc định 465. |
| `OGK_SMTP_FROM` | Địa chỉ gửi mà nhà cung cấp SMTP cho phép. |
| `OGK_SMTP_USERNAME`, `OGK_SMTP_PASSWORD` | Tên đăng nhập và mật khẩu SMTP nếu máy chủ yêu cầu xác thực. Giữ mật khẩu trong cấu hình riêng của Backend. |

Đăng ký mới khi đã cấu hình thư cần xác minh trước khi đăng nhập. Tài khoản trước đây vẫn đăng nhập được và cần mật khẩu hiện tại để xác minh lần đầu. Chỉ email đã xác minh nhận liên kết đặt lại mật khẩu. Liên kết dùng một lần, hết hạn sau 30 phút. Đặt lại thu hồi phiên cũ và giữ TOTP. Nếu thiếu cấu hình thư, chế độ lab giữ đăng ký trực tiếp, còn chế độ production từ chối đăng ký mới.

### Chuẩn bị khóa dữ liệu

HTTP chỉ được chấp nhận trên loopback. Trước khi đăng ký tài khoản đầu tiên, mở PowerShell thường tại thư mục dự án và nạp khóa dữ liệu. Lệnh giữ khóa bền ở biến môi trường User và không in khóa.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "G:\open\scripts\initialize_parent_lab_secret.ps1"
```

Sau khi lệnh báo hoàn tất, mở một cửa sổ PowerShell thường mới để nạp biến môi trường User vừa tạo; không cần Administrator.

Mở `http://127.0.0.1:8000/auth/register` trên chính máy đang chạy API, tạo tài khoản rồi đăng nhập tại `http://127.0.0.1:8000/auth/login`. Trong dashboard `/parent/dashboard`, chọn **Thêm hồ sơ trẻ**, nhập tên hiển thị và tạo. Tên được mã hóa trước khi lưu, hồ sơ thuộc tài khoản đang đăng nhập và hành động được ghi trong audit log. Tạo xong, dashboard tự tải lại; sau đó có thể tạo mã ghép thiết bị lab cho hồ sơ đó.

Quản trị viên có thể tạo tài khoản hoặc đặt lại mật khẩu bằng CLI nếu cần (mật khẩu nhập kín, tối thiểu 10 ký tự):

```powershell
.\.venv\Scripts\python.exe -m app.parent_account_admin
```

Đổi mật khẩu tài khoản đã có (mật khẩu mới tối thiểu 10 ký tự); lệnh này thu hồi mọi phiên đang mở:

```powershell
.\.venv\Scripts\python.exe -m app.parent_account_admin --reset-password
```

Trong cùng cửa sổ PowerShell để dùng đúng khóa và database, chạy API chỉ trên loopback:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/auth/login` trên chính máy tính để thử đăng nhập/đăng xuất. HTTP chỉ được chấp nhận từ loopback. Không bind API xác thực ra Wi-Fi bằng HTTP; đăng nhập từ điện thoại cần triển khai HTTPS và cấu hình chứng chỉ tin cậy trước. Trang đăng nhập hiện xác minh phiên, chưa nối dashboard hoặc thao tác policy.

## Kiểm tra môi trường

```powershell
.\.venv\Scripts\python.exe .\scripts\check_environment.py
```

Chạy lệnh này trên máy lab Windows 11 để ghi lại phiên bản hệ điều hành, Python, SQLite và trạng thái các thư viện. Nếu sau này kiểm tương thích Windows 10, chạy lại và lưu bằng chứng riêng.

## Xác minh SQLite/WAL cho TASK-007

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task007_wal.py
```

Script tạo database giả lập tạm thời, kiểm tra WAL/khóa ngoại và tình huống reader giữ snapshot trong lúc writer commit. File thử được xóa tự động; script không mở database ứng dụng.

## Kiểm tra quan hệ sở hữu cho TASK-008

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task008_ownership.py
```

Script dùng hai phụ huynh giả lập, ba trẻ và năm thiết bị; kiểm tra truy vấn theo chủ sở hữu và từ chối child ID thuộc phụ huynh khác. Database tạm được xóa tự động.

## Kiểm tra lược đồ sự kiện cho TASK-009

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task009_event_schema.py
```

Script kiểm tra payload đúng bảy trường và các trường hợp phải từ chối như URL đầy đủ, trường thừa, loại sự kiện lạ và duration không hợp lệ.

## Kiểm tra giảm thiểu dữ liệu cho TASK-010

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task010_minimization.py
```

Script rà schema, cột event trong database, route đang mở và imports trong `app/`; các trường URL đầy đủ, tiêu đề cửa sổ, phím gõ và ảnh chụp không được phép.

## Kiểm tra mật khẩu cho TASK-011

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task011_passwords.py
```

Script chỉ dùng chuỗi giả và database tạm; kiểm tra mức tối thiểu 10 ký tự, Argon2id và việc chỉ lưu hash.

## Kiểm tra khóa đăng nhập cho TASK-012

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task012_lockout.py
```

Script dùng thời gian giả lập để kiểm tra ngưỡng 5 lần sai và thời hạn 15 phút mà không phải chờ thực tế.

## Kiểm tra rate limit/phân trang cho TASK-013

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task013_rate_pagination.py
```

Script gửi request ASGI giả với IP tổng hợp và truy vấn năm hàng giả qua nhiều trang.

## Kiểm tra cookie phiên cho TASK-014

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task014_session_cookie.py
```

Script xác nhận cờ cookie, hạn 12 giờ và token chỉ được lưu dạng hash trong DB tạm.

## Kiểm tra đăng xuất cho TASK-015

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task015_logout.py
```

Script xác nhận cookie bị xóa, phiên bị thu hồi phía máy chủ và token cũ không còn hiệu lực.

## Kiểm tra CSRF cho TASK-016

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task016_csrf.py
```

Script gửi ASGI request giả đến route ghi, kiểm tra token CSRF thiếu/sai/đúng và phiên không hợp lệ.

## Chạy HTTPS/TLS cho TASK-017

Tạo certificate tự ký trong thư mục local riêng (không commit private key):

```powershell
New-Item -ItemType Directory -Force .local-certs | Out-Null
openssl req -x509 -newkey rsa:2048 -nodes -keyout .local-certs/server-key.pem -out .local-certs/server-cert.pem -days 30 -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

Khởi chạy HTTPS; host mặc định chỉ là loopback:

```powershell
.\.venv\Scripts\python.exe .\scripts\run_https.py --cert .local-certs\server-cert.pem --key .local-certs\server-key.pem
```

Mở `https://localhost:8443/health`. Certificate tự ký sẽ hiện cảnh báo tin cậy ở trình duyệt. Kiểm chứng protocol TLS:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task017_tls.py
```

## Ghim certificate phía client cho TASK-018

In pin SHA-256 hex từ certificate PEM:

```powershell
.\.venv\Scripts\python.exe .\scripts\certificate_pin.py .local-certs\server-cert.pem
```

Client cần giữ CA/hostname verification và truyền pin cấu hình vào `connect_pinned`; thay certificate phải cập nhật pin qua kênh đáng tin. Chạy kiểm chứng:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task018_certificate_pin.py
```

Script thử certificate/pin khớp, pin sai và certificate thay thế; certificate và trust store tự xóa.

## Kiểm tra token thiết bị cho TASK-019

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task019_device_tokens.py
```

Script xác nhận device binding, hạn access token 15 phút, refresh-token rotation/replay rejection và việc DB chỉ lưu hash.

## Kiểm tra thu hồi thiết bị cho TASK-020

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task020_device_revocation.py
```

Script thu hồi device tổng hợp, sau đó xác nhận cả access token còn hạn và refresh token cũ đều bị từ chối.

## Mã hóa dữ liệu cho TASK-021

Cài phụ thuộc đã khai báo bằng `python -m pip install -r requirements.txt`. Khi chạy app cần nạp một key 32 byte từ secret store vào `OPENGUARD_DATA_KEY_B64` và đặt nhãn `OPENGUARD_DATA_KEY_ID`; không tạo key mới mỗi lần khởi động vì sẽ không giải mã được dữ liệu cũ. Ví dụ tạo key một lần cho phiên PowerShell lab:

```powershell
$env:OPENGUARD_DATA_KEY_B64 = py -c "import base64,secrets; print(base64.b64encode(secrets.token_bytes(32)).decode())"
$env:OPENGUARD_DATA_KEY_ID = "lab-key-v1"
```

Giữ key an toàn và nạp lại đúng key đó khi mở terminal mới. Mã hóa/giải mã được cung cấp bởi `app/security/data_cipher.py`; chạy kiểm chứng:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task021_encryption.py
```

Script dùng key tổng hợp trong bộ nhớ và DB tạm, rà plaintext, round-trip và phát hiện sửa ciphertext.

## Kiểm tra bí mật thiết bị cho TASK-022

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task022_device_secret.py
```

Script sinh secret giả chỉ trong lần chạy, xác nhận DB giữ hash và thử xác minh secret đúng/sai; không in secret ra console.

## Kiểm tra vai trò và quyền cho TASK-023

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task023_authorization.py
```

Script rà ma trận parent/child-view/admin, giới hạn child-view vào báo cáo của chính mình và yêu cầu grant riêng cho admin xem audit.

## Kiểm tra quyền sở hữu dữ liệu cho TASK-024

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task024_ownership_queries.py
```

Script tạo hai gia đình giả và thử các truy vấn child/device/policy/event/command/audit/pairing/idempotency, gồm cả ID chéo và liên kết child/device sai.

## Windows Service cho TASK-025

Service hiển thị trong Services/Event Log. Ở TASK-025 nó chỉ là khung; bản tích hợp hiện nay tính giờ, chặn theo chính sách và ghi sự kiện tối thiểu nêu trong `PRIVACY.md`. Phần theo dõi vòng đời chỉ dùng thư viện chuẩn Python, tránh extension native trong tiến trình LocalSystem. Trên máy lab do bạn kiểm soát, mở PowerShell **Run as Administrator** để cài (LocalSystem, Automatic startup):

Trước khi cài LocalSystem, kiểm tra `Get-Content .\.venv\pyvenv.cfg`: Python base phải nằm ở vị trí LocalSystem đọc được và `python314.dll` phải có trong system `PATH`. Python cài riêng dưới `%LOCALAPPDATA%` thường không đọc được bởi LocalSystem; nếu ACL máy bạn cấp quyền đọc cho SYSTEM thì vẫn có thể dùng. Trên máy hiện tại, thư mục Python314 có `SYSTEM: Full Control` và `where.exe python314.dll` tìm thấy DLL.

```powershell
.\.venv\Scripts\python.exe -m app.windows_service install
```

Nếu service đã được cài nhưng đang dùng runtime host cũ, cập nhật binary/recovery (giữ LocalSystem, chuyển startup sang Automatic), rồi chạy từng lệnh sau trong cùng cửa sổ Administrator:

```powershell
.\.venv\Scripts\python.exe -m app.windows_service stop
.\.venv\Scripts\python.exe -m app.windows_service update
.\.venv\Scripts\python.exe -m app.windows_service start
Get-Service OpenGuardKidsLearningService
sc.exe qc OpenGuardKidsLearningService
sc.exe qfailure OpenGuardKidsLearningService
sc.exe qfailureflag OpenGuardKidsLearningService
```

Dừng và gỡ khi xong:

```powershell
.\.venv\Scripts\python.exe -m app.windows_service stop
.\.venv\Scripts\python.exe -m app.windows_service remove
```

SCM restart tối đa ba lần (1, 5, 15 phút), sau đó dừng. Các mốc restart đặt bằng `sc.exe failure`; cờ recovery khi dừng lỗi đặt bằng Windows Service Control API để hỗ trợ bản `sc.exe` không có tùy chọn `failureflag`. Installer đặt `pythonservice.exe`, `pywintypes314.dll` và `python314.dll` trong `.venv\Scripts`, đồng thời đăng ký `PythonClass` và `AppDirectory` cho pywin32; Python base vẫn phải có quyền đọc thư viện chuẩn của nó. Nếu service đã tồn tại sau khi cập nhật code, dùng lệnh `update` trước `start`; lệnh này giữ nguyên LocalSystem/Manual. `TASK-025` đã được xác minh trên máy lab; để chạy lại script kiểm tra định nghĩa/runtime mà không cài service:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task025_service_definition.py
```

## Những gì có trong bước đầu (lịch sử, không phải hiện trạng)

- `GET /health`: xác nhận tiến trình API đang phản hồi.
- Service/tray cục bộ và SQLite demo ở TASK-025–031 chỉ cung cấp presence/status, không giám sát hoạt động và không thực thi chính sách.
- Chưa có kết nối đồng bộ máy chủ, dữ liệu trẻ thực, đăng nhập, hay kiểm soát ứng dụng/web.

## Tiến trình học

1. Khởi động API và hiểu request/response.
2. Thêm cấu hình và lưu trữ cục bộ.
3. Xây dựng chính sách và đồng bộ giả lập.
4. Chỉ sau khi các lớp trên rõ ràng mới xem xét tích hợp Windows, luôn có biểu tượng và thông báo minh bạch.

## TASK-026 — Giao diện khay Windows

TASK-026 chạy độc lập: nếu chưa có token/service của TASK-027/030/031 thì giao diện vẫn hiện timer demo cục bộ.

Quyết định: [TASK-026-tray-ui](decisions/TASK-026-tray-ui.md). `app/tray_agent.py` cung cấp cửa sổ trạng thái minh bạch, timer demo và menu biểu tượng khay để mở trạng thái hoặc thoát. Đóng cửa sổ chỉ thu nhỏ giao diện vào khay.

Chạy bằng PowerShell thường trong tài khoản Windows chuẩn; bước TASK-026 không cần cài service, cấp ACL hay tạo token:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\app\tray_agent.py
```

Giữ cửa sổ PowerShell mở trong lúc kiểm tra. Sau khi xác minh, chọn Thoát trong menu biểu tượng.

Kiểm tra riêng các dấu mốc triển khai TASK-026 (không thay thế kiểm tra giao diện trực tiếp):

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task026_tray_ui.py
```

## TASK-027 — Kênh giao tiếp cục bộ

Quyết định: [TASK-027-local-channel](decisions/TASK-027-local-channel.md). `app/local_channel.py` chỉ lắng nghe trên `127.0.0.1:45731`, xác thực bearer token và cung cấp status/policy cùng hàng đợi event theo schema đã cho phép. Không có endpoint chặn web hay giám sát hoạt động.

Xác minh riêng TASK-027 bằng database tạm và token tổng hợp; không cần khởi động service, provision TASK-030/031 hay dùng token thật:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task027_local_channel.py
```

Verifier kiểm tra bind loopback, thiếu/sai/đúng bearer token, status/policy, event hợp lệ, event sai schema và body vượt giới hạn. Khi hoàn thành TASK-030/031, kiểm tra tích hợp kênh/kho/watchdog bằng verify_local_agent_integration.py. Không in hoặc chia sẻ token thật.

## TASK-028 — Thông báo hiện diện

Quyết định: [TASK-028-presence-notice](decisions/TASK-028-presence-notice.md). Giao diện khay hiển thị trạng thái/timer demo và thông báo khi agent khởi động để người dùng tài khoản Windows biết agent đang chạy.

Trong PowerShell thường của tài khoản Windows chuẩn, đăng ký chạy tự động cho riêng tài khoản hiện tại:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --enable-startup
```

Kết quả mong đợi: `Tray startup registered for the current user.`. Nếu tray TASK-026 đang chạy, chọn `Tắt OpenGuard` trong menu biểu tượng để tránh hai phiên. Đăng xuất tài khoản Windows rồi đăng nhập lại. Xác nhận biểu tượng xuất hiện và thông báo nêu rõ agent đã khởi động. Đây là kiểm tra trực tiếp trên desktop; không cần Administrator, service hay provision TASK-030/031.

Nếu cần gỡ tự khởi động, chạy `.\.venv\Scripts\python.exe -m app.tray_agent --disable-startup` trong PowerShell thường của cùng tài khoản. Nếu không thấy thông báo, kiểm tra Notification Center và cài đặt thông báo/Do not disturb của Windows; ghi lại trường hợp không hiện để xử lý trước khi nghiệm thu.

## TASK-029 — Dừng service khi tray vắng mặt

Quyết định: [TASK-029-visible-tray-watchdog](decisions/TASK-029-visible-tray-watchdog.md). Service chờ tray trong grace period 90 giây khi khởi động và thoát nếu heartbeat bị mất quá 30 giây. Đây là hành vi fail-safe minh bạch, không phải cơ chế tự ẩn hoặc ép chạy.

Xác minh riêng logic watchdog bằng dữ liệu tổng hợp, không cài service hoặc đụng tới ProgramData:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task029_watchdog.py
```

Verifier kiểm tra biên grace 90 giây, heartbeat hợp lệ, timeout 30 giây và đường dừng bình thường trong mã service. Phép thử SCM thật cần token/kho ProgramData; thực hiện sau TASK-030/031: với tray chạy, thoát tray rồi xác nhận service dừng trong 30 giây; sau đó để tray thoát, khởi động service và xác nhận nó dừng sau grace 90 giây. Dùng PowerShell Administrator chỉ cho lệnh quản lý service; đóng tray và đăng nhập chạy tray bằng PowerShell thường.

## TASK-030 — ACL cho dữ liệu cục bộ

Quyết định: [TASK-030-local-acl](decisions/TASK-030-local-acl.md). Kho dùng `%ProgramData%\OpenGuardKids`; SYSTEM/Administrators có quyền ghi, tài khoản chuẩn chỉ được đọc token IPC theo ACL đã cấp.

Chọn tài khoản Windows thường đã dùng cho TASK-026/028; tài khoản không được thuộc Administrators. Trong PowerShell **Run as Administrator**, thay `COMPUTER\StandardUser` bằng tên nhận từ lệnh `whoami` của tài khoản chuẩn:

```powershell
Set-Location G:\open
.\scripts\provision_task030_acl.ps1 -ChildAccount 'COMPUTER\StandardUser'
icacls "$env:ProgramData\OpenGuardKids"
icacls "$env:ProgramData\OpenGuardKids\IPC"
icacls "$env:ProgramData\OpenGuardKids\IPC\tray.token"
```

Script chỉ đặt ACL và tạo token một lần nếu chưa có; chạy lại sẽ giữ nguyên token. Script không khởi tạo SQLite vì đó là TASK-031. Sau đó, trong PowerShell thường của tài khoản chuẩn, chạy `.\scripts\verify_task030_acl.ps1` để xác nhận đọc được token nhưng không ghi được vào kho. Chạy cùng verifier trong PowerShell Administrator để xác nhận quyền tạo/xóa tệp thử của quản trị viên. Không mở/hiển thị nội dung token.

## TASK-031 — Kho SQLite cục bộ

Quyết định: [TASK-031-local-store](decisions/TASK-031-local-store.md). `app/local_store.py` lưu policy hiện hành và hàng đợi event trong SQLite/WAL dưới `%ProgramData%\OpenGuardKids` để service có thể dùng kho khi không có kết nối máy chủ.

Xác minh riêng logic SQLite/WAL và persistence bằng dữ liệu tổng hợp trong thư mục tạm:

Chạy lệnh này trong PowerShell thường dưới tài khoản OpenGuardLab:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task031_local_store.py
```

Sau khi TASK-030 đã đặt ACL, khởi tạo kho ProgramData cho TASK-031 trong PowerShell **Run as Administrator**:

```powershell
.\.venv\Scripts\python.exe -m app.windows_service stop
.\.venv\Scripts\python.exe -m app.local_store init --data-dir "$env:ProgramData\OpenGuardKids"
icacls "$env:ProgramData\OpenGuardKids\agent-state.sqlite3"
```

Verifier tích hợp tổng hợp, chạy riêng sau khi hoàn tất TASK-029/031; không dùng thay các bước xác minh riêng của TASK-031:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_local_agent_integration.py
```

Trong PowerShell chuẩn OpenGuardLab, xác nhận tài khoản không thể mở database để ghi (service phải dừng để tránh nhầm khóa file với ACL):

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "G:\open\scripts\verify_task031_store_acl.ps1"
```

Sau khi service đã được khởi động lại trong PowerShell Administrator, chạy dưới OpenGuardLab để xác nhận service đọc policy đã lưu trong ProgramData:

```powershell
.\.venv\Scripts\python.exe .\scripts\verify_task031_service_store.py --expected-revision <phiên-bản-policy>
```

Verifier SQLite/WAL dùng thư mục tạm, không cài service và không thay ACL. Verifier ACL chỉ thử mở database để ghi rồi đóng, không sửa dữ liệu và không thay ACL. Hành vi watchdog của SCM khi tray vắng thuộc bước tích hợp TASK-029.

## TASK-032 — Mã ghép đôi phụ huynh

API GET /enroll/consent trả nội dung consent và phiên bản để giao diện trình bày. POST /enroll/codes yêu cầu session phụ huynh còn hiệu lực, CSRF header, child thuộc parent, xác nhận consent và đúng phiên bản. Mã 8 ký tự hết hạn sau 10 phút; response chỉ trả mã rõ một lần, database chỉ lưu digest. PairingConsent lưu thời điểm, parent/child/code, phiên bản và hash của nội dung đồng ý.

Xác minh logic bằng dữ liệu tổng hợp trong database tạm (script không in mã):

Chạy .\.venv\Scripts\python.exe .\scripts\verify_task032_pairing_code.py

Dashboard phụ huynh thật có nút **Ghép thiết bị lab**: tải consent versioned, yêu cầu xác nhận rõ ràng, gửi session + CSRF, rồi chỉ hiển thị mã 8 ký tự dùng một lần trong 10 phút. `app.policy_lab_agent --enroll` nhận mã bằng prompt ẩn và gọi `POST /enroll`; credential chỉ ở bộ nhớ trong lần chạy lab. Chủ dự án đã xác minh luồng portal → API → agent cùng máy qua loopback và chạy `scripts/verify_task032_http_csrf.py`: yêu cầu thiếu session nhận HTTP 401, thiếu CSRF trên phiên hợp lệ nhận HTTP 403. TASK-032 Done; bài ghép VM và tích hợp Windows 11 của bản cá nhân nằm ở TASK-078.

## TASK-033 — Đăng ký agent

`POST /enroll` nhận JSON gồm `code` và `device_fingerprint` (`platform: "windows"`, `agent_version`). Mã hợp lệ chỉ dùng một lần; thành công trả device/child ID, device secret, access token và refresh token. Schema từ chối fingerprint có trường định danh ngoài danh sách tối thiểu. Endpoint cần `OPENGUARD_DEVICE_TOKEN_SIGNING_KEY_B64`, `OPENGUARD_DATA_KEY_B64` và `OPENGUARD_DATA_KEY_ID`; nếu chưa cấu hình, endpoint từ chối khởi chạy thao tác enrollment bằng HTTP 503. Không commit hoặc chia sẻ các giá trị khóa.

Tạo device-token key lab một lần bằng PowerShell thường; script giữ nguyên key đã có và không in bí mật:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "G:\open\scripts\initialize_device_token_key.ps1"
```

API phải được khởi chạy từ tiến trình đã nạp biến này. Sau khi tạo key, mở PowerShell thường mới, dừng API cũ bằng `Ctrl+C`, rồi chạy lại lệnh uvicorn trong mục “Chạy máy chủ”.

Chạy verifier logic trong PowerShell thường, từ thư mục dự án:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task033_enrollment.py
```

Verifier dùng database tạm và khóa giả trong bộ nhớ; không cần quyền Administrator, không gọi HTTP và không cài Windows Service. Nó kiểm tra mã đúng/sai/hết hạn/đã dùng, tạo device và credential, lưu hash, giới hạn fingerprint và audit IP mã hóa. Verifier đã PASS ngày 2026-12-03; biên bản ở `evidence/TASK-033-enrollment-verification.md`. TASK-033 Done theo tiêu chí enrollment backend. Kiểm tra HTTP/TLS và luồng phụ huynh end-to-end là bước tích hợp tiếp theo, trong đó giao diện phụ huynh chờ đăng nhập/dashboard của TASK-032.

## TASK-034 — Phiên bản policy

`app/services/policies.py` tạo snapshot policy mã hóa mới cho mỗi lần thay đổi, đánh version riêng theo child và giữ lịch sử cũ. Hàm kiểm tra child thuộc parent và chỉ nhận JSON object hợp lệ. Chưa có route ghi policy qua dashboard/API. Từ TASK-035, tạo snapshot bắt buộc signer Ed25519 và ký metadata/version cùng nội dung policy; bản ghi lịch sử còn sentinel từ trước TASK-035 phải được ký lại trước khi phân phối.

Chạy verifier trong PowerShell thường từ thư mục dự án:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task034_policy_versions.py
```

Verifier dùng database tạm và khóa giả trong bộ nhớ; không cần Administrator, không gọi HTTP và không cài service. Nó kiểm tra hai cập nhật liên tiếp, nội dung giải mã, version riêng theo child và quyền sở hữu. Verifier đã PASS ngày 2026-12-04; biên bản ở `evidence/TASK-034-policy-version-verification.md`. TASK-034 Done cho lưu version; việc ký/xác minh tính toàn vẹn nằm ở TASK-035.

## TASK-035 — Toàn vẹn policy

Chọn chữ ký Ed25519 bất đối xứng: server giữ private key; agent chỉ cần public key được ghim theo `key_id`. Chữ ký ràng buộc canonical JSON của policy cùng `policy_id`, `child_id`, version, mốc phát hành/hết hạn, thuật toán và key ID. Agent phải từ chối key ID lạ, thuật toán khác, nội dung bị sửa hoặc chữ ký sai. Private key production nạp từ `OPENGUARD_POLICY_SIGNING_PRIVATE_KEY_B64` (base64 của đúng 32 byte) và `OPENGUARD_POLICY_SIGNING_KEY_ID`; không commit/chia sẻ private key. Verifier dùng key tổng hợp tạm trong bộ nhớ nên không cần cấu hình biến môi trường.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task035_policy_integrity.py
```

Verifier sử dụng database tạm, không cần Administrator, không gọi HTTP và không cài service. Nó thử policy đúng, payload sửa, signature sửa, version sửa, key ID không được tin cậy và thuật toán không hỗ trợ. Verifier đã PASS ngày 2026-12-04; biên bản ở `evidence/TASK-035-policy-integrity-verification.md`. TASK-035 Done theo tiêu chí ký/xác minh logic; HTTP/TLS và tích hợp agent thật sẽ được kiểm tra ở bước tích hợp.

## TASK-036 — Nhịp tim agent

Agent gửi `POST /heartbeat` mỗi 60 giây với bearer access token, `agent_status` (`running`/`degraded`), `quota_used_seconds` và `policy_version`. Server xác định thiết bị từ token, lưu trạng thái mới nhất, rồi trả version policy hiện tại và tối đa 50 lệnh còn hạn của thiết bị. Lệnh không bị đánh dấu đã nhận cho tới khi có ack ở task lệnh sau. Trạng thái quota được lưu mới nhất theo thiết bị, không giữ lịch sử heartbeat vô hạn.

`app/heartbeat_client.py` cung cấp scheduler dùng đồng hồ monotonic để tránh trôi chu kỳ do chỉnh giờ Windows. Scheduler chưa được nối vào tray hoặc Windows Service hiện tại. Verifier gọi trực tiếp route/service trong cùng tiến trình, không mở HTTP socket và không đợi đủ một phút thật.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task036_heartbeat.py
```

Verifier dùng database tạm và token giả; không cần Administrator, service đang chạy hay khóa production. Nó kiểm tra cadence 60 giây, schema, thiếu/sai bearer token, lưu trạng thái, policy version và lọc lệnh chờ. Verifier đã PASS ngày 2026-12-04; biên bản ở `evidence/TASK-036-heartbeat-verification.md`. TASK-036 Done theo tiêu chí verifier logic. Kết nối HTTP qua socket/TLS và nối scheduler vào tray/Windows Service sẽ làm ở phần tích hợp agent.

## TASK-037 — Tải policy mới

`GET /policy?known_version=N` xác thực bearer token thiết bị, chỉ tìm policy thuộc child của device đó, giải mã và kiểm tra chữ ký Ed25519 trước khi trả payload. `304` nghĩa là agent đã có version hiện tại; `409` báo client khai version cao hơn server; `404` nghĩa là chưa có policy hợp lệ. Agent helper kiểm tra device/child, thời hạn và chữ ký bằng public key tin cậy rồi mới ghi vào bảng `remote_policy` của SQLite cục bộ. Policy remote đã xác minh được ưu tiên đọc hơn demo cache; policy hỏng không thay cache. Khi lỗi mạng, caller giữ nguyên policy đang có.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task037_policy_download.py
```

Verifier dùng database tạm, khóa và token tổng hợp trong bộ nhớ; không cần Administrator hay cấu hình khóa thật. Nó gọi route trực tiếp trong tiến trình, không thử HTTP socket/TLS. Verifier đã PASS ngày 2026-12-04; biên bản ở `evidence/TASK-037-policy-download-verification.md`. TASK-037 Done theo tiêu chí logic; phần tải qua mạng và nối chu kỳ poll vào tray/Windows Service vẫn cần kiểm tra ở bước tích hợp.

## TASK-038 — Kênh lệnh khẩn

Prototype có WebSocket `/commands/ws` được xác thực bằng bearer token trong handshake, phát lệnh đúng device/child, lệnh hết hạn bị bỏ qua và payload chỉ được rỗng. Loại lệnh allow-list là `lock`, `unlock`, `add_time_15m`; agent ACK `received` rồi `applied`/`failed`. Lệnh chưa hoàn tất được gửi lại sau reconnect; HTTP `POST /commands/{command_id}/ack` là fallback. Server đóng kết nối khi token hết hạn hoặc device bị thu hồi.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task038_command_channel.py
```

Verifier dùng database tạm và token giả, không cần Administrator/service và không mở socket mạng. Nó dùng ASGI driver trong tiến trình để kiểm tra xác thực, phát lệnh dưới 5 giây, ACK WebSocket và HTTP fallback, lưu trạng thái, cùng việc loại payload ngoài hợp đồng. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-038-command-channel-verification.md`. TASK-038 Done theo tiêu chí logic của verifier; đây chưa phải phép đo WSS/TLS thật và chưa thi hành khóa/mở khóa Windows. Nối lệnh với hành vi agent thật cần kiểm tra ở bước tích hợp.

## TASK-039 — Chạy ngoại tuyến

Agent đọc policy đã xác minh gần nhất từ SQLite cục bộ, nên lỗi mạng không thay hoặc xóa cache và timer tiếp tục giảm. Policy mới chỉ ghi đè cache sau khi TASK-037 xác minh chữ ký/scope/version; phản hồi 304 làm mới mốc xác minh mà không reset timer. Tại đúng 7 ngày không xác minh được server, status chuyển `limited_fail_open`, tắt cưỡng chế cứng và giữ ngoại lệ an toàn. Trạng thái kết nối và mốc xác minh được lưu cục bộ để service/tray giải thích đang dùng cache hay đã quá hạn. Cache remote cũ được nâng cấp với cột `verified_at` lấy ban đầu từ `updated_at`.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task039_offline_policy.py
```

Verifier dùng SQLite tạm, khóa Ed25519 tổng hợp và thời gian giả lập; không cần Administrator/service, không mở mạng. Nó mô phỏng migration cache, lỗi fetch, 304 và policy mới ký hợp lệ. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-039-offline-policy-verification.md`. TASK-039 Done theo phạm vi logic prototype; chưa kiểm tra mất Internet vật lý, tích hợp transport định kỳ vào tray/service, chống chỉnh lùi đồng hồ (TASK-048) hoặc thi hành khóa/chặn thật.

## TASK-040 — Đồng bộ sự kiện theo lô

Agent giữ event trong SQLite outbox khi chưa có ACK. Khi đồng bộ, `POST /events` nhận 1–100 event kèm bearer token và `Idempotency-Key`; server kiểm tra tất cả event thuộc device/child đã xác thực, mã hóa subject, rồi ghi batch cùng digest idempotency trong một transaction. Retry đúng key và nội dung trả duplicate count; key cũ với nội dung khác trả HTTP 409. Agent chỉ xóa event khỏi outbox khi ACK đủ số lượng.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task040_event_batch_sync.py
```

Verifier dùng SQLite tạm và credentials tổng hợp; mô phỏng server commit nhưng mất ACK, sau đó kiểm tra retry/idempotency và drain queue. Không cần Administrator/service, không mở mạng. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-040-event-batch-verification.md`. TASK-040 Done theo phạm vi logic prototype; chưa kiểm tra upload Internet thật hoặc uploader định kỳ trong Windows Service.

## TASK-041 — Áp dụng hết hạn ngoại tuyến

`effective_policy` giữ toàn bộ quy tắc đã xác minh tới trước mốc 7 ngày. Tại đúng 7 ngày không xác minh được máy chủ, nó bỏ quota/lịch/danh sách chặn cũ khỏi policy hiệu lực, giữ `safety_exceptions` và luôn cho phép cuộc gọi khẩn cấp hệ điều hành. Bản cache gốc vẫn lưu để xác minh/cập nhật khi kết nối lại; `GET /v1/policy` chỉ trả payload hiệu lực. Đây là quyết định posture cho prototype, chưa có engine khóa/chặn thật.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task041_offline_expiry.py
```

Verifier dùng SQLite tạm và thời gian giả lập; kiểm tra N−1 giây, đúng N, sau N qua lần mở lại store và phục hồi sau xác minh server. Không cần Administrator/service, không mở mạng. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-041-offline-expiry-verification.md`. TASK-041 Done theo phạm vi logic prototype; chưa kiểm tra mất Internet vật lý, anti-clock-rollback hay thi hành enforcement thật.

## TASK-042 — Ngoại lệ an toàn

Chính sách chỉ miễn domain cổng trường và domain/số dịch vụ cứu hộ khi chúng được cấu hình chính xác; không có wildcard. Hotline 111 và cuộc gọi khẩn cấp hệ điều hành luôn được evaluator giữ lại, kể cả khi global lock hoặc policy ngoại tuyến hết hạn. Đây là logic policy mô phỏng, chưa phải bộ lọc Windows thực.

Chạy verifier trong PowerShell thường, không cần Administrator:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task042_safety_exceptions.py
```

Verifier dùng domain/số giả và SQLite tạm; kiểm tra ngoại lệ khi mô phỏng lock/block, từ chối schema quá rộng/sai định dạng và giữ ngoại lệ sau khi policy hết hạn. Nó không mở website thật, không gọi số điện thoại và không kiểm tra tích hợp hệ điều hành. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-042-safety-exceptions-verification.md`. TASK-042 Done theo phạm vi logic prototype; chưa có Windows enforcement engine.

## TASK-043 — Hạn mức ngày

Policy `daily_quota` có `weekday_minutes` và `weekend_minutes` riêng. Ngày địa phương được phân loại thứ Hai–thứ Sáu/ngày thường và thứ Bảy–Chủ nhật/cuối tuần. Khi usage chạm hạn mức, evaluator báo ân hạn 60 giây; khóa logic bắt đầu tại hạn mức + 60 giây. Mức dùng và trạng thái khóa được lưu theo ngày trong SQLite.

Chạy verifier trong PowerShell thường, không cần Administrator:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task043_daily_quota.py
```

Verifier dùng thời gian tổng hợp và SQLite tạm; không chờ đồng hồ thật và không khóa Windows. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-043-daily-quota-verification.md`. TASK-043 Done theo phạm vi logic prototype. Bộ đếm chưa nối vào tray/Windows Service, chưa có UI cấu hình hay timezone setting, và chưa thực thi khóa trên Windows.

## TASK-044 — Lịch tuần

Policy `weekly_schedule.days` là ma trận 7×48: thứ Hai đến Chủ nhật, mỗi ô 30 phút; `true` cho phép và `false` khóa. Evaluator cần thời gian địa phương có timezone, chọn ô hiện hành và trả chu kỳ kiểm tra tối đa 5 giây để bắt ranh giới ô.

Chạy verifier trong PowerShell thường, không cần Administrator:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task044_weekly_schedule.py
```

Verifier mô phỏng ranh giới ô, rollover nửa đêm/tuần và kiểm tra schema. Nó không chờ đồng hồ thật, không khóa Windows và không kiểm tra timer của Windows Service. Verifier đã PASS ngày 2026-12-05; biên bản ở `evidence/TASK-044-weekly-schedule-verification.md`. TASK-044 Done theo phạm vi logic prototype; evaluator chưa được nối vào agent thực thi.

## TASK-045 — Đếm thời gian thực

`UsageCounter` dùng monotonic time, loại khoảng workstation khóa và dừng cộng sau hơn 5 phút không có input. `WindowsActivitySource` đọc tuổi input và tên input desktop trong phiên người dùng; nếu không xác định được desktop, adapter coi máy đang khóa để tránh cộng nhầm.

Chạy kiểm tra nhanh mô phỏng một giờ:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py
```

Để chạy bài lab nghiệm thu một giờ thật, mở PowerShell thường trong phiên Windows người dùng và dùng đồng hồ độc lập:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py --live-hour
```

Làm theo các mốc script: phút 0–15 dùng máy; phút 15–20 khóa máy; phút 20–30 mở khóa rồi để yên; phút 30–60 dùng máy. Mục tiêu khoảng 3000 giây active trong 3600 giây, sai số không quá 30 giây. Chưa cần quyền Administrator. Chưa nối counter vào Windows Service/khóa thực; (Cập nhật: TASK-045 Done — bài đo 60 phút trên VM sai số ≤30 giây.) Biên bản: `evidence/TASK-045-real-time-counter-verification.md`.

## TASK-046 — Cảnh báo thời gian

Tray theo dõi `remaining_seconds` từ service và hiển thị Windows notification tại các mốc còn 10, 5 và 1 phút. Tracker bỏ cảnh báo lặp trong cùng countdown, và re-arm khi policy version đổi hoặc thời gian được tăng. Policy remote hết hạn không tạo cảnh báo quota; demo countdown vẫn có thể minh họa. Cảnh báo chưa được tính trực tiếp từ usage counter và daily quota.

Chạy verifier trong PowerShell thường, không cần Administrator:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task046_time_warnings.py
```

Verifier dùng thời gian giả lập, kiểm tra đủ ba mốc, chống lặp, đặt lại countdown và message text; không chờ thực tế 10 phút. Verifier PASS ngày 2026-12-05 và chủ dự án xác nhận đã thấy ba notification demo trên Windows; biên bản ở `evidence/TASK-046-time-warnings-verification.md`. TASK-046 Done theo phạm vi logic và demo UI; cảnh báo chưa nối trực tiếp với usage counter/daily quota.

Muốn xem ba notification ngay trên Windows (demo khoảng 30 giây, không cần service/quota):

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-time-warnings
```

Demo chỉ trình diễn giao diện 10/5/1 phút. (Cập nhật 11/12/2026: Tray managed hiển thị thời gian còn lại và ân hạn từ bộ đếm của service; xem TASK-046/047.)

## TASK-047 — Ân hạn lưu bài

Sau khi quota TASK-043 đạt hạn mức, `evaluate_quota_gate()` cho mục tiêu thường thêm 60 giây usage để lưu bài; đúng tại `limit + 60` nó chuyển sang trạng thái khóa logic. Hotline 111 và cuộc gọi khẩn cấp hệ điều hành tiếp tục được phép theo TASK-042. Usage/locked state dựa trên SQLite của quota.

Chạy verifier trong PowerShell thường, không cần quyền Administrator:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task047_save_grace.py
```

Verifier mô phỏng đủ 60 giây, kiểm tra mốc khóa, SQLite reopen và ngoại lệ; không chờ thật hay khóa Windows. Verifier logic PASS ngày 2026-12-05, nhưng (Cập nhật: TASK-047 Done — ân hạn lưu bài và khóa ứng dụng quan sát trên VM ngày 11/12/2026.) Chưa nối vào UsageCounter/Windows lock; kịch bản demo D1 được nhắc trong checklist chưa có trong workspace. Biên bản: `evidence/TASK-047-save-grace-verification.md`.

Muốn quan sát countdown và trạng thái khóa demo trên giao diện trong khoảng 70 giây:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-save-grace
```

Cửa sổ hiện 60 giây để lưu bài, sau đó chuyển sang `ĐÃ KHÓA (DEMO)` trong 10 giây rồi tự đóng. Chủ dự án đã xác nhận demo UI hiển thị đúng trạng thái; biên bản ở `evidence/TASK-047-save-grace-verification.md`. Đây chỉ là trạng thái demo trong app; không khóa phiên Windows hay chặn máy thật. TASK-047 vẫn cần làm rõ kịch bản D1 trước khi hoàn tất checklist hiện tại.

## TASK-048 — Chống lùi đồng hồ

Guard duy trì mốc UTC logic không giảm theo `time.monotonic()` và dùng ngày địa phương từ mốc này cho quota. Đợt chỉnh lùi được ghi vào bảng integrity SQLite riêng để không đổi schema bảy trường TASK-009.

Chạy verifier mô phỏng trong PowerShell thường, không cần quyền Administrator:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task048_clock_rollback.py
```

Verifier không chỉnh đồng hồ Windows; phép thử lùi giờ ba tiếng trên máy lab vẫn cần làm và ghi biên bản trước khi đánh dấu TASK-048 Done. Thiết kế và biên bản: `decisions/TASK-048-clock-rollback.md`, `evidence/TASK-048-clock-rollback-verification.md`.

## TASK-049 — Nhận diện ứng dụng

Rule ứng dụng gồm tên tiến trình, SHA-256 và hành động allow/block. SHA-256 quyết định danh tính, nên bản sao giữ nguyên nội dung vẫn được nhận ra sau khi đổi tên; tên trùng nhưng hash khác được coi là unknown. Bộ nhận diện chỉ băm file do caller chỉ định, không chạy hoặc tự quét ứng dụng.

Chạy verifier trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task049_application_identity.py
```

Verifier đầu dùng file giả trong thư mục tạm. Bài lab dùng bản sao Notepad thật, đổi tên thành `game.exe` và xác nhận danh tính SHA-256 đã PASS ngày 2026-12-06; TASK-049 Done. Chạy lại bằng `scripts/verify_task049_real_notepad_lab.py`. Chi tiết: `decisions/TASK-049-application-identity.md`, `evidence/TASK-049-application-identity-verification.md`.

## TASK-050 — Xử lý ứng dụng bị chặn

Khi caller gửi danh tính đã khớp hash với rule `block`, luồng prototype gọi callback kết thúc PID, hiển thị giải thích tiếng Việt và xếp event `blocked_app`. Allow/unknown không bị động tới; lỗi kết thúc được báo rõ và không ghi nhận là block thành công. Module không tự quét tiến trình hay tự chọn PID.

Chạy verifier tổng hợp trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task050_blocked_application.py
```

Xem notification demo Windows (khoảng 10 giây, không kết thúc app thật):

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-blocked-app
```

Verifier dùng callback giả; detector/terminator chưa được nối với tiến trình Windows. Vì vậy bài checklist kết thúc app bị chặn và xác nhận app miễn chặn còn chạy vẫn cần tích hợp an toàn và lab riêng. Chi tiết: `decisions/TASK-050-blocked-application.md`, `evidence/TASK-050-blocked-application-verification.md`.

## TASK-051 — Bộ lọc tên miền

`DomainFilterPolicy` nhận allow/block rules cho miền gốc chuẩn; evaluator khớp miền con theo ranh giới DNS và xét ngoại lệ an toàn chính xác trước. `LocalDnsFilteringProxy` là UDP DNS proxy loopback, mặc định bind `127.0.0.1:53`; truy vấn bị chặn nhận REFUSED, truy vấn được phép/không khớp được chuyển tới upstream IPv4 cấu hình tường minh. Chính sách tải về được validate trước khi cache.

Chạy verifier logic bằng PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task051_domain_filter.py
```

Verifier TASK-051 chỉ kiểm tra logic thuần với hostname `.example`. Phương án corpus 50 BLOCK + 20 EDUCATION/ALLOW được chốt tại TASK-074; TASK-075 chạy UDP proxy với mock upstream loopback. Những kiểm tra đó không đổi DNS adapter Windows, không xác minh trình duyệt, TCP hay giao thức DoH. Không đánh dấu TASK-051 Done chỉ từ verifier logic. Tài liệu: `decisions/TASK-051-domain-filter.md`, `evidence/TASK-051-domain-filter-verification.md`.

## TASK-052 — Bảng phân loại

Workbook nguồn đã được nhập thành `catalogs/classification_catalog_seed_240.json` bằng importer Python standard library:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\import_task052_catalog.py
```

Kiểm tra catalog:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task052_catalog.py
```

Catalog có 240 mục, 6 nhóm × 40; gồm website, application, game và các rule trừu tượng. Nguồn được giữ nguyên, hash nguồn lưu trong catalog; mọi mục là `unreviewed`, các hành động chỉ là giá trị gợi ý chứ chưa thành policy chạy. Không có hostname người lớn thật trong nhóm không phù hợp lứa tuổi của seed. Verifier PASS ngày 2026-12-05; TASK-052 Done. Policy mặc định được chủ dự án duyệt và xác minh riêng tại TASK-053; corpus acceptance tổng hợp nằm riêng ở TASK-074 và không kích hoạt catalog. Chi tiết: `decisions/TASK-052-classification-catalog.md`, `evidence/TASK-052-catalog-verification.md`.

## TASK-053 — Chính sách mặc định 6–11 tuổi

Chủ dự án đã duyệt mapping: EDUCATION→ALLOW, ENTERTAINMENT/SOCIAL/GAMES→LIMIT, AGE_INAPPROPRIATE→BLOCK, UNCLASSIFIED→REVIEW. LIMIT dùng quota/lịch hiện có; nếu chưa có cấu hình thì cần phụ huynh duyệt. REVIEW chặn đến khi phụ huynh duyệt. Policy nằm ở `catalogs/classification_policy_6_11_v1.json`.

Xây lại policy từ catalog và chạy verifier bằng PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\build_task053_default_policy.py
.\.venv\Scripts\python.exe .\scripts\verify_task053_classification_policy.py
```

Verifier dùng domain tổng hợp để kiểm tra sáu mapping, semantics quota/lịch và parent approval, cùng thứ tự ngoại lệ an toàn. Chủ dự án chạy verifier PASS ngày 2026-12-05; TASK-053 Done theo phạm vi policy/evaluator prototype. Evaluator chưa được nối với service, DNS hoặc agent; chưa có enforcement Windows/UI phụ huynh. Chi tiết: `decisions/TASK-053-default-policy-6-11.md`, `evidence/TASK-053-classification-policy-verification.md`.

## TASK-054 — SafeSearch qua DNS

Chủ dự án chọn Google, Bing và YouTube Restricted Mode. Policy strict ở `catalogs/safe_search_policy_strict.json` chuyển CNAME của các endpoint được duyệt lần lượt tới `forcesafesearch.google.com`, `strict.bing.com` và `restrict.youtube.com`. Danh sách host YouTube theo hướng dẫn DNS chính thức; không rewrite `youtube.com` gốc hoặc `youtu.be`.

Chạy demo DNS proxy loopback, không thay đổi DNS của Windows:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.safe_search_dns --upstream-ip 1.1.1.1 --port 15353 --debug
```

Trong cửa sổ PowerShell thứ hai chạy `nslookup`, rồi nhập `server 127.0.0.1`, `set port=15353`, `set type=CNAME` và truy vấn `www.google.com.`, `www.bing.com.`, `www.youtube.com.` (có dấu chấm cuối để tránh Windows tự nối hậu tố mạng như `.lan`). Tham số `--debug` in query/đích CNAME ở cửa sổ proxy. Dùng cổng 15353 để tránh chia sẻ cổng với wildcard listeners trên cổng mDNS 5353. Hướng dẫn đầy đủ ở `evidence/TASK-054-safe-search-verification.md`. Chưa kiểm tra trên trình duyệt vì proxy demo không được Windows resolver sử dụng tự động; chưa nối DNS adapter/service. (Cập nhật: TASK-054 Done ngày 11/12/2026 — proxy của service trả CNAME strict kèm địa chỉ; Edge trong VM xác nhận Google/Bing/YouTube ở chế độ an toàn.) Quyết định và nguồn chính thức: `decisions/TASK-054-safe-search.md`.

## TASK-055 — Giải thích mọi lần chặn

Thông báo chặn ứng dụng và website nêu đối tượng, lý do và người đặt luật. DNS proxy trả `REFUSED` nhưng đồng thời gửi notice riêng tới UI khay; không chèn trang giả vào HTTPS hay che giấu lỗi trình duyệt. Chạy demo ứng dụng bằng `python -m app.tray_agent --demo-blocked-app`; hướng dẫn demo domain `.example` qua DNS proxy và kỳ vọng notification ở `evidence/TASK-055-block-explanations.md`.

Chủ dự án xác nhận notification website và ứng dụng hiện lý do/người đặt luật ngày 2026-12-05; TASK-055 Done theo phạm vi minh bạch prototype. `nslookup` của bài thử domain báo `No response from server`, cần tiếp tục xử lý riêng với DNS/TASK-051/054. Chưa nối proxy trong Windows Service (LocalSystem) tới tray qua IPC và chưa có detector tiến trình thật. Chi tiết: `decisions/TASK-055-block-explanations.md`, `evidence/TASK-055-block-explanations.md`.

## TASK-056 — Xem trước dashboard phụ huynh

Dashboard demo dùng Jinja2 và chỉ hiển thị dữ liệu giả. Nó chạy bằng ASGI app tách riêng, không truy cập API/kho dữ liệu thật; các nút chỉ minh họa. Cài dependency nếu cần:

```powershell
.\.venv\Scripts\python.exe -m pip install Jinja2
```

Mở PowerShell thường tại thư mục dự án, chạy máy chủ demo:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.dashboard_demo:app --host 0.0.0.0 --port 8765
```

Trên máy tính mở `http://127.0.0.1:8765`. Để xem bằng điện thoại trên cùng Wi-Fi, lấy IPv4 của máy tính bằng `ipconfig`, rồi mở `http://<IPv4-máy-tính>:8765` trên điện thoại. Nếu Windows hỏi quyền truy cập mạng riêng, chỉ cho phép trên Private network; dừng máy chủ bằng `Ctrl+C` sau khi xem. Không dùng router/port forwarding hoặc Wi-Fi công cộng cho preview này. Chủ dự án xác nhận giao diện hiển thị đầy đủ, không bị khuất trên máy tính và điện thoại ngày 2026-12-05. TASK-056 Done cho tiêu chí preview responsive; đây vẫn là giao diện demo, không đăng nhập hay điều khiển thiết bị thật. Chi tiết: `decisions/TASK-056-parent-dashboard.md`, `evidence/TASK-056-parent-dashboard.md`.

## TASK-057 — Cấu hình hạn mức trong portal phụ huynh

Policy ghi thật hiện được nối trong `app.main`; `/quota` ở dashboard demo cổng 8765 vẫn chỉ là bản minh họa. Nếu chưa có khóa ký, mở PowerShell thường tại `G:\open` và tạo Ed25519 key cho môi trường lab:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "G:\open\scripts\initialize_policy_signing_key.ps1"
```

Khóa được giữ trong biến môi trường User và không in ra. Mở PowerShell thường mới để nạp biến, rồi tạo hồ sơ trẻ lab thuộc tài khoản phụ huynh:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.parent_account_admin --create-child
```

Nhập email tài khoản đã tạo và tên hiển thị thử. Khởi động lại API `app.main`, mở `http://127.0.0.1:8000/auth/login`, đăng nhập và chọn **Mở bảng điều khiển** → **Hạn mức**. Chỉnh hai giá trị rồi lưu; máy chủ tạo policy version mới đã mã hóa/ký. Tải lại trang để đọc giá trị từ server.

Chủ dự án xác nhận lưu hạn mức trả HTTP 200; sau khi tải lại trang, các giá trị vẫn giữ nguyên và version policy mới được hiển thị (2026-12-05). Dashboard thật có nút **Ghép thiết bị lab**: nút hiển thị đúng nội dung consent, chỉ tạo pairing code sau xác nhận, mã dùng một lần và hết hạn trong 10 phút.

Để chạy agent lab đồng bộ policy (không giám sát/chặn Windows), trước hết bảo đảm API đã được khởi động sau khi tạo device-token key ở TASK-033. Từ PowerShell thường mới, xuất khóa công khai xác minh và đặt URL API:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\export_policy_trust.py
$env:OPENGUARD_LAB_AGENT_API_URL = 'http://127.0.0.1:8000'
```

Sau đó tạo pairing code trên portal và chạy agent runner trong cửa sổ PowerShell có URL đã đặt:

```powershell
.\.venv\Scripts\python.exe -m app.policy_lab_agent --enroll
```

Trong portal `/parent/dashboard`, bấm **Ghép thiết bị lab**, đọc xác nhận và chấp thuận nếu bạn là người giám hộ. Nhập mã một lần vào prompt ẩn của agent runner trong 10 phút. Runner giữ credential chỉ trong bộ nhớ, polling `/policy` mỗi 5 giây, kiểm tra chữ ký bằng file public key dưới `%LOCALAPPDATA%\OpenGuardKids`, rồi cache policy trong SQLite lab riêng. Nó không dùng private signing key, không nối Windows Service hiện tại, và không thực thi khóa/chặn.

KT-057 đã được chủ dự án xác minh ngày 2026-12-05: agent nhận version 1 (`100/200`), sau khi lưu hạn mức mới nhận version 2 (`123/323`) trong dưới 1 giây theo stopwatch; API log ghi `GET /policy` HTTP 200. TASK-057 Done theo tiêu chí lưu policy, đọc lại và agent nhận bản mới trong 60 giây. Runner là lab client chỉ kiểm chữ ký và cache policy; chưa nối Windows Service và không thực thi khóa/hạn mức trên máy. Chi tiết: `decisions/TASK-057-quota-settings.md`, `evidence/TASK-057-quota-settings.md`.

## TASK-058 — Cấu hình lịch tuần

Portal thật có link **Lịch tuần** trong từng hồ sơ trẻ. Ma trận có 7 hàng (Thứ Hai–Chủ nhật) và 48 ô/ngày, mỗi ô 30 phút; chọn ô là cho phép, bỏ chọn là khóa. Khi chưa có `weekly_schedule`, trang hiển thị lịch mặc định cho phép toàn bộ thời gian. API PUT yêu cầu parent session, CSRF, same-origin và đúng quyền sở hữu hồ sơ; backend tạo policy version mã hóa/ký, giữ nguyên `daily_quota` và các trường khác. Lịch dùng giờ địa phương hiện tại của thiết bị; chưa có giao diện chọn múi giờ.

Sau khi cập nhật mã, khởi động lại API trong PowerShell thường. Mở `http://127.0.0.1:8000/parent/dashboard` → **Lịch tuần**. Bỏ chọn một ô, lưu và tải lại để xác nhận. Khi agent lab đang chạy, nó polling mỗi 5 giây và in `Applied policy version N` cùng các khoảng giờ. Chủ dự án xác minh TASK-058 ngày 2026-12-05: agent nhận version 11 với `Mon 00:30-24:00` và `Tue 00:30-24:00`, các ngày khác `00:00-24:00`; TASK-058 Done theo tiêu chí thay đổi ô và kiểm tra lịch trên agent lab. Runner chỉ cache policy, chưa nối Windows Service và chưa khóa máy. Chi tiết: `decisions/TASK-058-weekly-schedule.md`, `evidence/TASK-058-weekly-schedule.md`.

## TASK-059 — Danh sách ứng dụng phụ huynh

Trong PowerShell thường chạy API bằng cấu hình khóa lab hiện có (dừng API cũ bằng Ctrl+C trước khi khởi động lại):

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở `/parent/dashboard`, rồi **Ứng dụng** ở hồ sơ trẻ. Bấm **Thêm luật**, chọn file `.exe` không nhạy cảm; trình duyệt tự tính SHA-256 và điền tên tiến trình/ID gợi ý. Chọn `Chặn` hoặc `Cho phép`, lưu và tải lại để kiểm tra dữ liệu. File không được upload. Có thể xóa luật và lưu danh sách rỗng. API tạo policy mới có chữ ký, đồng thời giữ nguyên quota/lịch.

Để kiểm tra đồng bộ, khởi chạy lại agent lab với cùng URL/credential/trust file đã dùng ở TASK-057 (nếu agent cũ đang chạy, dừng bằng Ctrl+C trước). Sau mỗi thay đổi agent phải báo `Applied policy version N` và `applications: <tên>=block` hoặc `=allow`; khi xóa hết, báo `applications empty`. Agent chỉ xác minh/cache và in luật, không thực thi chặn ứng dụng.

Chủ dự án xác minh ngày 2026-12-05: policy version 12 giữ nguyên sau tải lại; agent nhận rule `new text document.exe=block`, `deskin_setup_v3.3.5.3_x64.exe=allow` và sau khi xóa báo `applications empty`. TASK-059 Done theo phạm vi cấu hình/đồng bộ. Chưa nối với detector/terminator Windows nên danh sách chưa tự chặn hay đóng ứng dụng đang chạy. Chi tiết: `decisions/TASK-059-application-list.md`, `evidence/TASK-059-application-list.md`.

## TASK-060 — Danh sách tên miền phụ huynh

Trang **Tên miền** theo từng hồ sơ trẻ nhận mỗi dòng một miền gốc chuẩn hóa, ví dụ `blocked.example`, trong danh sách chặn và cho phép. Không nhập URL, wildcard, đường dẫn hoặc hostname con. Luật áp dụng cho root và subdomain; luật cụ thể hơn thắng, cùng mức cụ thể thì allow thắng block. Safety exceptions đã lưu trong policy được kiểm tra trước.

Sau khi cập nhật mã, khởi động lại API trong PowerShell thường:

```powershell
Set-Location G:\open
\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở `/parent/dashboard` → **Tên miền**. Giữ nguyên luật sẵn có rồi thêm `blocked.example` vào danh sách chặn và `allowed.example` vào danh sách cho phép; lưu và tải lại. Xem trước `sub.blocked.example` (kỳ vọng `block`) và `sub.allowed.example` (kỳ vọng `allow`). Bản xem trước chỉ dùng policy đã lưu, không gửi DNS request.

Để agent in định dạng domain mới, khởi chạy lại agent lab sau khi dừng phiên cũ bằng Ctrl+C. Tạo pairing code mới trên portal và dùng `\.venv\Scripts\python.exe -m app.policy_lab_agent --enroll`; sau khi agent nhận policy, cần thấy dòng `Applied policy version N` và `domains: block=[blocked.example]; allow=[allowed.example]`.

Sau đó xóa riêng hai dòng thử (giữ lại luật cũ nếu có), lưu và tải lại; preview `sub.blocked.example` phải chuyển về `forward` nếu không có luật khác khớp. Agent nhận version mới với các danh sách thử đã bỏ. Việc này xác minh cấu hình/preview/đồng bộ; chưa nối DNS proxy/Windows resolver để chặn lưu lượng mạng thật.

Chủ dự án xác nhận ngày 2026-12-05: version 15 còn sau tải lại; preview `sub.blocked.example` là `block`, `sub.allowed.example` là `allow`; sau khi xóa, agent báo hai danh sách rỗng và preview trả `forward (no_matching_rule)`. TASK-060 Done theo phạm vi cấu hình/preview/đồng bộ. Danh sách từ xa chưa nối vào DNS proxy hay Windows resolver, nên chưa chặn lưu lượng thật. Chi tiết: `decisions/TASK-060-domain-list.md`, `evidence/TASK-060-domain-list.md`.

## TASK-061 — Yêu cầu thêm giờ từ thiết bị

Nút gửi hiện trên tray client được ghép lab bằng `--request-extra-time`. Nếu API đang chạy bản cũ, dừng bằng Ctrl+C và khởi động lại trong PowerShell thường tại `G:\open` (giữ cùng cửa sổ để giữ biến môi trường khóa):

```powershell
Set-Location G:\open
\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Sau đó, trong portal phụ huynh mở hồ sơ trẻ → **Ghép thiết bị lab**, xác nhận consent và lấy mã dùng một lần. Trong PowerShell thường:

```powershell
Set-Location G:\open
$env:OPENGUARD_LAB_AGENT_API_URL = 'http://127.0.0.1:8000'
\.venv\Scripts\python.exe -m app.tray_agent --request-extra-time
```

Nhập mã ghép đôi ở prompt ẩn. Cửa sổ tray lab hiện nút **Xin thêm 15 phút**. Bấm một lần; sau khi API trả xác nhận, portal → hồ sơ trẻ → **Yêu cầu thêm giờ** sẽ liệt kê số phút, thời gian và ID/fingerprint của thiết bị gửi. Mã thiết bị chỉ được giữ trong bộ nhớ của tray process, không lưu/in ra. Mỗi lần enroll bằng mã sẽ tạo một thiết bị lab mới.

Request được lưu như event `unlock_request` đã xác thực thiết bị trong event store; nó chỉ tạo yêu cầu để phụ huynh xem, không đồng ý hoặc cộng thêm giờ tự động. Chủ dự án xác nhận portal hiển thị yêu cầu 15 phút trên đúng thiết bị Windows agent `0.1.0-lab`, event ID 1; TASK-061 Done theo phạm vi gửi/lưu/hiển thị. Chi tiết: `decisions/TASK-061-extra-time-request.md`, `evidence/TASK-061-extra-time-request.md`.

## TASK-062 — Báo chặn nhầm

Để thử an toàn, trước hết dừng API cũ bằng `Ctrl+C` trong cửa sổ PowerShell đang chạy API rồi khởi động lại trong chính cửa sổ đó (để giữ nguyên biến môi trường bí mật). Sau đó mở trang phụ huynh `/parent/dashboard`, chọn **Ghép thiết bị lab**, xác nhận consent và lấy mã mới. Trong PowerShell thường ở `G:\open`, chạy:

```powershell
Set-Location G:\open
$env:OPENGUARD_LAB_AGENT_API_URL = 'http://127.0.0.1:8000'
\.venv\Scripts\python.exe -m app.tray_agent --report-false-block --demo-blocked-domain
```

Nhập mã ghép đôi khi được hỏi (ký tự không hiển thị). Khi thông báo thử `blocked-demo.example` hiện, bấm chính thông báo hoặc biểu tượng OpenGuard Kids ở khay để mở cửa sổ agent; bấm **Báo chặn nhầm website này**. Sau khi tray báo đã gửi, về trang phụ huynh → hồ sơ trẻ → **Báo chặn nhầm**, tải lại và kiểm tra miền `blocked-demo.example`, trạng thái chờ xem lại, cùng thiết bị gửi. Mỗi mã ghép tạo một device lab mới. API lưu riêng một báo cáo, mã hóa miền và giới hạn nội dung ở miền đăng ký chuẩn; không lưu URL đầy đủ và không tự thay đổi policy.

Chủ dự án đã xác nhận portal hiện `blocked-demo.example`, trạng thái **Chờ xem lại** và đúng thiết bị sau khi gửi; TASK-062 Done. Báo cáo không tự cập nhật policy. Chi tiết: `decisions/TASK-062-false-block-report.md`, `evidence/TASK-062-false-block-report.md`.

## TASK-063 — Duyệt/từ chối yêu cầu và phản hồi thiết bị

Khởi động lại API trong PowerShell đang giữ các biến môi trường khóa để nạp bảng `request_decisions` và endpoint phản hồi:

```powershell
Set-Location G:\open
\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Trong portal `/parent/dashboard`, bấm **Ghép thiết bị lab**, xác nhận consent và lấy mã. Trong PowerShell thường thứ hai:

```powershell
Set-Location G:\open
$env:OPENGUARD_LAB_AGENT_API_URL = 'http://127.0.0.1:8000'
\.venv\Scripts\python.exe -m app.tray_agent --request-extra-time --report-false-block --demo-blocked-domain
```

Nhập pairing code ẩn. Trong cửa sổ agent bấm **Xin thêm 15 phút**; khi thông báo `blocked-demo.example` xuất hiện, mở cửa sổ agent và bấm **Báo chặn nhầm website này**. Để thử đủ bốn quyết định: gửi thêm một yêu cầu xin giờ bằng nút tương ứng; ở portal duyệt một yêu cầu giờ và từ chối yêu cầu còn lại. Với báo chặn nhầm, dùng hai lần ghép thiết bị riêng (mỗi lần lấy pairing code mới) để tạo hai báo cáo; duyệt một và từ chối báo cáo kia. Có thể đóng tray đầu tiên sau khi đã nhận phản hồi trước khi ghép lần hai.

Trong portal, **Yêu cầu thêm giờ** và **Báo chặn nhầm** đều hiện trạng thái sau khi lưu. Tray lab đang mở sẽ poll phản hồi và hiện notification/label; thiết bị ACK sau khi Windows nhận notification. Tray làm mới access/refresh token trong bộ nhớ mỗi 10 phút để duy trì nhận phản hồi trong phiên chạy dài. Duyệt xin giờ xếp command `add_time_15m` cho thiết bị trong một giờ; đây là hàng đợi lệnh, chưa chứng minh bộ đếm/quota Windows đã áp dụng lệnh. Từ 12/12/2026 (chủ dự án yêu cầu), duyệt báo chặn nhầm đưa trang vào danh sách luôn cho phép bằng một phiên bản chính sách ký mới; trước đó chỉ ghi nhận sẽ xem lại. Chủ dự án xác nhận đủ bốn phản hồi trên tray và trạng thái còn sau tải lại portal; TASK-063 Done theo phạm vi này. Chi tiết: `decisions/TASK-063-request-review.md`, `evidence/TASK-063-request-review.md`.

## TASK-064 — Thống kê thời lượng

Trong hồ sơ của trẻ ở `/parent/dashboard`, chọn **Thời lượng**. Trang hiển thị biểu đồ 7 ngày gần nhất và 8 tuần gần nhất, nhóm theo giờ Việt Nam. Chỉ event `app_stop` có `duration_sec` được cộng để tránh tính lặp; nếu chưa có event dạng này, trang sẽ báo chưa có dữ liệu. Đây là tổng thời lượng sự kiện nhận từ agent, không phải timer demo hay hạn mức policy.

Chủ dự án chạy verifier ngày 2026-12-05: tổng theo ngày/tuần, rollover UTC+7, lọc event và cách ly child đều PASS. Portal lab cũng đã hiển thị đúng trạng thái rỗng. TASK-064 Done; số liệu thật sẽ xuất hiện khi agent gửi các event `app_stop` có thời lượng. Chi tiết: `decisions/TASK-064-usage-reports.md`, `evidence/TASK-064-usage-reports.md`.

Để kiểm tra phép tổng hợp bằng dữ liệu giả trong database tạm (không đọc/ghi database portal), chạy:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task064_usage_reports.py
```

Verifier đối chiếu ngày/tuần qua ranh giới Chủ nhật–thứ Hai theo UTC+7, bỏ qua duration của event không phải `app_stop`, xác nhận cách ly dữ liệu giữa hai hồ sơ và trạng thái hồ sơ rỗng. Verifier đã PASS và kết quả được ghi vào `evidence/TASK-064-usage-reports.md`.

## TASK-065 — Xếp hạng ứng dụng

Trong hồ sơ trẻ ở `/parent/dashboard`, mở **Top ứng dụng**. Báo cáo xếp tối đa 10 ứng dụng theo tổng thời lượng lớn hơn 0 của event `app_stop` trong cùng cửa sổ tám tuần của TASK-064. Session lặp được cộng lại; khi tổng bằng nhau, tên app là thứ tự phụ ổn định. Chỉ parent sở hữu hồ sơ được xem; trang không cache nội dung giải mã. Không có event phù hợp thì hiển thị trạng thái rỗng.

Chạy verifier với database tạm, không thay đổi database portal:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task065_top_apps.py
```

Chủ dự án chạy verifier ngày 2026-12-05: 13 ứng dụng hợp lệ, top 10 đúng, gộp session và tie-break PASS; event ngoài phạm vi, child khác và hồ sơ rỗng xử lý đúng. TASK-065 Done theo tiêu chí ranking. Portal vẫn cần agent gửi event `app_stop` thật để hiện dữ liệu thực. Chi tiết: `decisions/TASK-065-top-apps.md`, `evidence/TASK-065-top-apps.md`.

## TASK-066 — Xếp hạng tên miền

Trong hồ sơ trẻ ở `/parent/dashboard`, mở **Top tên miền**. Báo cáo xếp tối đa 10 miền theo số event `domain_query` trong cùng cửa sổ tám tuần của TASK-064/065. `blocked_domain` không gộp vào lượt sử dụng; số liệu này không phải thời lượng duyệt web. Miền lặp được gộp, số lượt giảm dần, tie-break theo tên miền. Chỉ parent sở hữu hồ sơ được xem; trang không cache nội dung giải mã. Không có event phù hợp thì hiển thị trạng thái rỗng.

Chạy verifier bằng database tạm, không sửa database portal:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task066_top_domains.py
```

Chủ dự án chạy verifier ngày 2026-12-05: 13 miền `.example` an toàn, top 10 và tie-break chính xác; event bị chặn, ngoài khoảng, child khác và hồ sơ rỗng được xử lý đúng. TASK-066 Done theo tiêu chí ranking; portal cần agent gửi `domain_query` thật để hiện dữ liệu thực. Chi tiết: `decisions/TASK-066-top-domains.md`, `evidence/TASK-066-top-domains.md`.

## TASK-067 — Thống kê lần chặn

Trong hồ sơ trẻ ở `/parent/dashboard`, mở **Lần chặn & yêu cầu**. Báo cáo trong tám tuần hiển thị số event `blocked_app`/`blocked_domain`, 100 lần chặn mới nhất, và các yêu cầu xin thêm giờ/báo chặn nhầm với trạng thái phụ huynh. Số liệu chỉ phản ánh event server đã nhận, không khẳng định thiết bị thực thi lệnh chặn. Chủ dự án đã xác minh thống kê với bộ event/yêu cầu có tổng biết trước; TASK-067 Done. Chi tiết: `decisions/TASK-067-block-request-report.md`, `evidence/TASK-067-block-request-report.md`.
Verifier chạy trên database tạm, không sửa database portal:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task067_block_request_report.py
```

Chủ dự án xác nhận ngày 2026-12-05: 2 app blocks, 3 domain blocks, 4 yêu cầu đúng trạng thái; scope child, kỳ báo cáo và trạng thái rỗng đều PASS. TASK-067 Done. Chi tiết: `decisions/TASK-067-block-request-report.md`, `evidence/TASK-067-block-request-report.md`.

## TASK-068 — Báo cáo dành cho trẻ

Trong `/parent/dashboard`, **Xem trước báo cáo trẻ** mở trang trong phiên phụ huynh; **Chuyển giao cho trẻ** khởi tạo phiên child-view riêng theo TASK-070. Trang “Hôm nay em đã dùng gì?” hiển thị thời lượng ứng dụng hôm nay, top ứng dụng/miền, lần chặn và yêu cầu bằng ngôn ngữ đơn giản. Nó dùng cùng hàm tổng hợp, hồ sơ trẻ, múi giờ UTC+7 và kỳ tám tuần như các trang phụ huynh; tên miền là lượt truy vấn, không phải thời lượng. Trang chỉ đọc và không cache. Dự án chưa có tài khoản trẻ riêng nên child-view là bàn giao có giám sát, chưa xác thực người đang cầm trình duyệt.

Verifier `scripts/verify_task068_child_report.py` PASS ngày 2026-12-05 trên dữ liệu tổng hợp: thời lượng, top app/miền, lần chặn, trạng thái yêu cầu, cửa sổ tám tuần và quyền sở hữu hồ sơ khớp với các bộ tổng hợp phụ huynh; database tạm tự xóa. TASK-068 Done theo tiêu chí báo cáo. Kết quả không xác nhận agent trên lab đã gửi dữ liệu thật hoặc thay cho kiểm tra giao diện thủ công. Thiết kế: `decisions/TASK-068-child-report.md`; biên bản: `evidence/TASK-068-child-report.md`.

## TASK-069 — Nhật ký thay đổi

Trong `/parent/dashboard`, mở hồ sơ trẻ rồi chọn **Nhật ký thay đổi**. Route `/parent/children/{child_id}/audit` hiển thị tối đa 100 mục gần nhất cho hồ sơ và thiết bị của trẻ. Hạn mức, lịch, luật ứng dụng/miền và quyết định yêu cầu được ghi cùng giao dịch với thay đổi. Mỗi bản ghi có actor/ID, thời điểm UTC (hiển thị UTC+7), IP và before/after; IP và snapshots được mã hóa khi lưu. Chỉ phụ huynh sở hữu hồ sơ được xem; trang không cache. Log ghi nhận thay đổi phía máy chủ, không chứng minh agent đã thực thi policy.

Verifier `scripts/verify_task069_audit_log.py` PASS ngày 2026-12-05 trên database tổng hợp tạm: bốn loại policy, hai quyết định, actor/time/IP, before/after mã hóa, trang audit và quyền sở hữu; database tạm tự xóa. TASK-069 Done theo tiêu chí phần mềm. Verifier gọi handler trực tiếp do FastAPI TestClient cần package `httpx2` chưa có; chưa kiểm tra thủ công trên trình duyệt/lab. Thiết kế: `decisions/TASK-069-audit-log.md`; biên bản: `evidence/TASK-069-audit-log.md`.

## TASK-070 — Minh bạch hai chiều

Trong `/parent/dashboard`, parent bấm **Chuyển giao cho trẻ** ở đúng hồ sơ. Trình duyệt chuyển đến `/child-view/report` bằng phiên read-only 30 phút; URL không chứa `child_id`, child-view không có quyền sửa policy hoặc xem full audit. **Nhật ký luật** chỉ hiện thay đổi quota/lịch/app/domain trước/sau của hồ sơ đang gắn session. Khi bàn giao, cookie parent bị xóa trong browser này; thoát hoặc hết phiên yêu cầu parent đăng nhập lại. Chưa có tài khoản/PIN định danh riêng cho trẻ; đây là handoff có giám sát.

TASK-070 Done sau khi chủ dự án xác nhận đối chiếu báo cáo/nhật ký, giới hạn hồ sơ, bàn giao cookie và thoát phiên trên trình duyệt. Thiết kế: `decisions/TASK-070-child-view.md`; biên bản: `evidence/TASK-070-child-view.md`.

## TASK-071 — Tự xóa sau 90 ngày

API và Windows Service chạy dọn lịch sử tương ứng lúc khởi động rồi mỗi 24 giờ. Phạm vi xóa và dữ liệu cần giữ được chốt tại `decisions/TASK-071-retention.md`. Job giữ policy hiện tại, profile/account/device và clock high-water mark; event cũ hơn 90 ngày bị từ chối khi upload để không phục hồi dữ liệu đã dọn. Đây là xóa bản ghi logic SQLite, không phải cam kết forensic secure erase. Verifier, gồm kiểm tra tombstone TASK-072, PASS ngày 2026-12-05; TASK-071 Done. Biên bản: `evidence/TASK-071-retention.md`.

## TASK-072 — Xóa dữ liệu theo yêu cầu

Dashboard phụ huynh có nút xóa từng hồ sơ với xác nhận hai bước. Máy chủ xóa policy, lịch sử, yêu cầu, audit và dữ liệu ghép đôi của hồ sơ; thu hồi thiết bị ngay. Nếu agent offline, server giữ tombstone tối thiểu và mã định danh thiết bị dạng SHA-256 để chỉ cho token cũ lấy trạng thái xóa/ACK; không cho phép API thông thường. Khi agent kết nối lại, `app.policy_lab_agent` xóa event outbox, cache policy và quota của đúng child rồi ACK. Sau ACK cuối, server xóa hồ sơ/thiết bị; receipt hoàn tất được dọn sau 90 ngày theo TASK-071. Agent không bao giờ kết nối lại thì cache trên máy đó phải được xóa thủ công; dashboard báo số thiết bị còn chờ.

Thiết kế và phạm vi: `decisions/TASK-072-data-deletion.md`. Synthetic verifier và kiểm tra luồng trên lab đều PASS ngày 2026-12-05; TASK-072 Done. Biên bản: `evidence/TASK-072-data-deletion.md`.

## TASK-073 — Dữ liệu và quyền riêng tư

`PRIVACY.md` liệt kê fields trong server models, local SQLite stores, browser demo storage, credentials, audit và logs cùng mục đích, vị trí/bảo vệ, thời hạn lưu và nhóm được xem. Server, ProgramData và lab-agent schema đã đối chiếu read-only ngày 2026-12-05 bằng `scripts/inspect_task073_schema.py`; công cụ chỉ in tên bảng/cột. TASK-073 Done. Tài liệu nêu rõ các lưu trữ chưa có lịch tự xóa và giới hạn của xóa SQLite/WAL.

## TASK-074 — Bộ miền kiểm thử an toàn

`catalogs/task074_safe_domain_corpus.json` là fixture riêng, chỉ gồm hostname `.example` dành riêng; nó không được cài thành policy hoặc gửi truy vấn DNS. Quyết định đếm: 50 ca BLOCK và 20 ca EDUCATION/ALLOW, giữ đủ 60 mục theo sáu nhóm phụ lục rồi thêm 10 ca BLOCK_CONTROL tổng hợp. Chạy kiểm tra offline trong PowerShell thường:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task074_safe_domains.py
```

TASK-074 Done: chủ dự án chạy verifier ngày 2026-12-06; số lượng, phân nhóm, expected action và subdomain đều PASS. Biên bản: `evidence/TASK-074-safe-domain-corpus.md`. Chi tiết cách đếm và giới hạn: `decisions/TASK-074-safe-domain-corpus.md`.

## TASK-075 — Nghiệm thu bộ lọc

Verifier chạy 50 ca BLOCK và 20 miền giáo dục qua DNS proxy cùng mock upstream trên loopback; không truy vấn DNS Internet, không đổi DNS Windows. Nó đo ngưỡng chặn 95%, yêu cầu 0/20 education false positive, kiểm tra ngoại lệ an toàn và 8 CNAME SafeSearch. Kết quả từng miền được ghi vào `evidence/TASK-075-domain-results.json`.

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task075_filter_acceptance.py
```

TASK-075 Done ngày 2026-12-06: block 50/50 (100%), education false positives 0/20, chuyển tiếp education 20/20, boundary/ngoại lệ an toàn PASS và SafeSearch CNAME 8/8 PASS. Báo cáo từng miền: `evidence/TASK-075-domain-results.json`; biên bản: `evidence/TASK-075-filter-acceptance.md`. Các nhóm category trong fixture không ghi đè semantics LIMIT của TASK-053. Giới hạn: đây không phải thử nghiệm website thật, DNS adapter Windows hoặc giao thức DoH.

## TASK-076 — Đánh giá DoH

TASK-074/075 có năm fixture `doh-endpoint-01.example` đến `doh-endpoint-05.example`; cả năm bị DNS proxy UDP từ chối trong acceptance mock. Chủ dự án chọn phạm vi A: nghiệm thu fixture tổng hợp và ghi rõ chưa kiểm tra endpoint/giao thức DoH thật. TASK-076 Done trong phạm vi này; không chứng minh phát hiện/chặn HTTPS/QUIC DoH. Xem `decisions/TASK-076-doh-evaluation.md` và `evidence/TASK-076-doh-evaluation.md`.

## TASK-077 — Nghiệm thu thời gian D1

Đã gom bằng chứng TASK-043–048 vào ma trận tổng hợp và lập runbook đề xuất. (Ghi chú cũ, đã được thay thế: TASK-077 Done ngày 11/12/2026 — đo 60 phút trên VM sai số ≤30 giây, khóa ứng dụng theo policy thay cho khóa toàn phiên Windows theo quyết định đã duyệt.) Xem `decisions/TASK-077-time-demo-acceptance.md` và `evidence/TASK-077-time-demo-acceptance.md`.

## TASK-078 — Nghiệm thu luồng tích hợp

Ma trận tích hợp gồm pairing/enrollment, policy update, command/ACK, offline/reconnect, yêu cầu, xóa đúng child và watchdog. Bản cá nhân được chủ dự án giới hạn nghiệm thu trên Windows 11 x64 ngày 08/12/2026; dự án hiện không tuyên bố tương thích Windows 10. (Cập nhật: TASK-078 Done ngày 12/12/2026 — đủ INT-01…07 trên VM, gồm thực thi offline và xóa dữ liệu.) VM Windows 11 đã ghép qua HTTPS, nhận policy và giữ cache khi ngắt mạng; sau khi nối lại đã nhận policy mới trong 15,26 giây. Lab agent có WebSocket command consumer; `add_time_15m` đã nhận và ACK `applied`, grant chỉ ghi quota cache lab, chưa nối tray timer/Windows enforcement. Chưa đo mốc lệnh dưới 5 giây. Uploader SQLite outbox nay được nối vào lab agent: retry dùng khóa idempotency ổn định theo lô và chỉ xóa event sau ACK đầy đủ. `scripts/queue_task078_outbox_probe.py` xếp một event tổng hợp 0 giây, `scripts/inspect_task078_outbox.py` đọc số hàng chờ để xác minh `1 → 0`; lượt VM xác minh chưa chạy. Dùng hồ sơ thử dùng một lần cho ca xóa. Runbook: `decisions/TASK-078-integration-acceptance.md`; biên bản: `evidence/TASK-078-integration-acceptance.md`.

## TASK-079 — Nghiệm thu bảo mật

TASK-079 Done ngày 2026-12-06: bộ tổng hợp đạt 16/16 PASS trên Windows 11 build 26300, Python 3.14.10. Các ca tự động dùng dữ liệu giả/database tạm và TLS loopback; không thao tác ACL/service hay dùng dữ liệu gia đình. ACL được đối chiếu với biên bản TASK-030 ngày 2026-12-03; schema/privacy với TASK-073 ngày 2026-12-05. Chi tiết: `evidence/TASK-079-security-verification.json`, `evidence/TASK-079-security-acceptance.md`; quyết định: `decisions/TASK-079-security-acceptance.md`.

## TASK-080 — Ngân sách nhóm ứng dụng

Đã thêm hai nhóm cố định cho luật ứng dụng: Học tập (mặc định không giới hạn) và Trò chơi (mặc định 45 phút/ngày), dropdown gán nhóm trên portal, cùng SQLite counters độc lập theo ngày. Chỉ app rule được allow và gán nhóm được cộng; app blocked/unknown không được tính. Verifier TASK-080, retention TASK-071 và deletion TASK-072 PASS ngày 2026-12-06 trên database tạm. TASK-049 Done sau bài lab Notepad thật. (Cập nhật: TASK-080 Done ngày 11/12/2026; service khóa ứng dụng nhóm Trò chơi trên VM qua TASK-050.) Xem `decisions/TASK-080-application-group-budgets.md` và `evidence/TASK-080-application-group-budgets.md`.

## TASK-081 — Nhiệm vụ và thưởng giờ

Phụ huynh có trang **Nhiệm vụ và thưởng giờ** từ dashboard để giao nhiệm vụ thử (1–120 phút), xem trạng thái và duyệt/từ chối khi trẻ báo hoàn thành. Agent lab có thể báo hoàn thành qua `--submit-task TASK_ID` sau khi ghép đôi hoặc dùng credential lab đã cấp; agent đọc quyết định duyệt và ghi grant một lần vào SQLite local. Verifier `scripts/verify_task081_reward_tasks.py` PASS ngày 2026-12-06. (Cập nhật: TASK-081 Done ngày 11/12/2026 — Windows Service cộng thưởng đúng một lần trên VM; nút **Con đã làm xong nhiệm vụ** trên Tray, Tray hiện kết quả duyệt/từ chối.) Xem `decisions/TASK-081-reward-tasks.md` và `evidence/TASK-081-reward-tasks.md`.

## TASK-082 — TOTP cho phụ huynh

Sau khi đăng nhập, mở **Bảo mật tài khoản** (`/auth/totp`). Nhập mật khẩu để tạo khóa Base32, thêm vào ứng dụng xác thực TOTP, rồi nhập mã 6 số để bật. Phiên cũ bị thu hồi. Lưu 10 mã khôi phục trước khi đăng nhập lại. Với tài khoản đã bật TOTP, mục **Tạo bộ mã mới** yêu cầu mật khẩu và một mã TOTP còn hiệu lực. Bộ mới thay thế bộ cũ.

Mỗi mã khôi phục dùng một lần cùng mật khẩu. Khi mất thiết bị xác thực, chọn tùy chọn tắt cấu hình cũ trong luồng đăng nhập bằng mã khôi phục. Hệ thống thu hồi phiên và mã cũ, rồi mở trang thiết lập để bật lại TOTP. Xem [cách sử dụng](docs/user-guide/USER_GUIDE_VI.md#đăng-ký-và-đăng-nhập) và verifier `scripts/verify_task082_totp.py`.

## Chạy service sau TASK-030/031 (Administrator)

Sau khi hoàn tất ACL/token ở TASK-030 và khởi tạo SQLite ở TASK-031, cập nhật runtime rồi khởi động service trong PowerShell **Run as Administrator**:

```powershell
.\.venv\Scripts\python.exe -m app.windows_service stop
.\.venv\Scripts\python.exe -m app.windows_service update
.\.venv\Scripts\python.exe -m app.windows_service start
Get-Service OpenGuardKidsLearningService
```

Đăng ký chạy tray khi đăng nhập (tùy chọn) trong PowerShell của tài khoản chuẩn:

```powershell
.\.venv\Scripts\python.exe -m app.tray_agent --enable-startup
```

Gỡ autostart bằng `python.exe -m app.tray_agent --disable-startup` trong cùng tài khoản. Sau khi hoàn tất kiểm tra, dừng/gỡ service nếu không tiếp tục dùng:

```powershell
.\.venv\Scripts\python.exe -m app.windows_service stop
.\.venv\Scripts\python.exe -m app.windows_service remove
```

