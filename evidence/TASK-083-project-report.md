# Báo cáo kỹ thuật OpenGuard Kids

Bản nghiệm thu nội bộ, cập nhật ngày 12/12/2026. **TASK-083 Done** — chủ dự án xác nhận ngày 12/12/2026. Phạm vi bản cá nhân là Windows 11 x64 trong VM Hyper-V được cấp phép. Windows 10 x64 thuộc đề bài gốc và còn thiếu bằng chứng. Đề bài yêu cầu bảng trường dữ liệu, mục đích, thời hạn lưu và người được xem trong `PRIVACY.md`. Các mục H01/H02 và phụ thuộc nằm trong checklist. [Đề bài gốc](../tai-lieu-goc/MoTa_Doan_QLyViecSuDungPCCuaTre.docx) · [Checklist](../Checklist_OpenGuard_Kids.md) · [Quyền riêng tư](../PRIVACY.md)

## Kiến trúc triển khai

```mermaid
flowchart LR
    P["Phụ huynh và báo cáo trẻ"] -->|HTTPS| B["FastAPI và dashboard Jinja2"]
    B <--> D[("SQLite máy chủ")]
    A["Windows Service / Agent"] <-->|HTTPS ghim chứng chỉ và WSS| B
    A <--> S[("SQLite cục bộ và thông tin ghép DPAPI")]
    T["Tray trong phiên người dùng"] <-->|HTTP 127.0.0.1 có bearer token| A
    A --> W["App Controller trong LabApps và DNS proxy cục bộ"]
```

Máy chủ giữ tài khoản, quan hệ sở hữu, policy đã ký, báo cáo và trạng thái thiết bị. Service dùng LocalSystem, còn tray chạy dưới tài khoản Windows chuẩn đã chọn. IPC hiện tại chạy trên loopback cổng 45731 với token được bảo vệ bằng ACL. App Controller giới hạn thao tác đến tiến trình trong phạm vi lab, còn DNS proxy cần upstream IPv4, chỉ định lúc cài hoặc bằng `python -m app.windows_service set-dns-upstream` cho máy đã ghép đôi. Agent dừng xử lý khi tín hiệu tray quá hạn. [Thiết kế ban đầu](../decisions/TASK-005-architecture.md) · [Thực thi service](../app/windows_service.py) · [IPC](../app/local_channel.py)

## Vòng đời giao thức và ngoại tuyến

1. Phụ huynh đăng nhập qua HTTPS, xác nhận đồng ý ghép thiết bị và tạo mã dùng một lần có hạn 10 phút. Máy chủ gắn thiết bị đúng hồ sơ và cấp token. Agent bảo vệ thông tin ghép đôi bằng DPAPI.
2. Agent gửi heartbeat mỗi 60 giây. Nó tải policy qua HTTPS, kiểm tra chữ ký Ed25519, đúng phạm vi hồ sơ và thiết bị, phiên bản và thời hạn. Policy không đổi trả HTTP 304. Kênh WSS xử lý lệnh và ACK. Cấp thêm 15 phút dùng cùng mã lệnh để tránh cấp lại sau phát lại.
3. Khi mất mạng, Agent dùng cache đã xác minh trong giới hạn thời hạn policy và tối đa 7 ngày từ lần xác minh. Khi hết giới hạn, các luật chặn cứng từ cache ngừng áp dụng và lớp policy giữ ngoại lệ an toàn. Outbox giữ batch đến khi nhận đủ ACK, với khóa chống trùng theo thiết bị và batch.
4. Khi xóa hồ sơ, máy chủ thu hồi thông tin thiết bị và giữ ticket cho thiết bị offline. Khi kết nối lại, Agent xóa cache, quota và outbox của hồ sơ, xác nhận ticket rồi xóa thông tin ghép đôi. Việc xóa trong SQLite là xóa logic.

[Giao thức](../decisions/TASK-006-protocol.md) · [Hết hạn offline](../decisions/TASK-041-offline-expiry.md) · [Xóa dữ liệu](TASK-072-data-deletion.md)

## Phân loại, dữ liệu và phạm vi sử dụng

Danh mục 6–11 tuổi là dữ liệu thử có phiên bản. Chính sách cho phép/chặn dựa trên luật phụ huynh, ranh giới nhãn miền và ngoại lệ cấu hình chính xác cho cổng trường hoặc cứu hộ. Kiểm thử policy xác nhận thứ tự ưu tiên của các ngoại lệ, gồm 111 và cuộc gọi khẩn cấp hệ điều hành. Chưa xác nhận có thể truy cập các dịch vụ này khi desktop Windows bị khóa.

Event gồm đúng bảy trường và chủ thể giới hạn ở tên ứng dụng hoặc miền đăng ký. Hệ thống không thu nội dung tin nhắn, nội dung phím gõ, ảnh màn hình hoặc URL đầy đủ. Phụ huynh xem hồ sơ mình sở hữu, còn phiên báo cáo trẻ chỉ có quyền đọc trong phạm vi được bàn giao. Dữ liệu lịch sử thuộc chính sách dọn 90 ngày. Dùng trong lab được cấp phép với hồ sơ tổng hợp và xác nhận của người có quyền quản lý thiết bị. [Phân loại 6–11](../decisions/TASK-053-default-policy-6-11.md) · [Bảng lưu giữ](../PRIVACY.md)

## Kết quả nghiệm thu

| Hạng mục | Kết quả có bằng chứng | Trạng thái |
| --- | --- | --- |
| TASK-075 | Loopback chặn 50/50, chặn nhầm 0/20 miền giáo dục, SafeSearch 8/8. Ngày 11/12 tối trên VM: proxy của service chặn miền gốc/con (REFUSED, UDP+TCP), resolver Windows và Edge bị chặn kèm giải thích; SafeSearch CNAME kèm địa chỉ 10/10, Google/Bing/YouTube báo chế độ an toàn bị khóa bởi mạng (TASK-051/054). | **051/054 Done**, chủ dự án xác nhận 11/12/2026. |
| TASK-077 | **Done, chủ dự án ký 11/12/2026.** D1 mô phỏng 2.999/3.000 giây; đo 60 phút trên VM sai số ≤30 giây theo đồng hồ độc lập; VM chặn `game-lab` đúng mốc quota + 60 giây ân hạn, `study-lab` vẫn chạy; ngoại lệ NT6 đạt ở lớp policy/DNS. | Không khóa toàn phiên Windows (thay bằng khóa ứng dụng theo policy đã duyệt); lịch và NT6 chỉ kiểm ở lớp logic. |
| TASK-078 | Loopback INT-01…07 đạt. VM có bằng chứng ghép đôi, heartbeat, tải policy, kết nối lại trong tối đa 25 giây, ACK báo chặn nhầm 0,41 giây; 11/12 tối: không cộng lặp sau restart SCM, service `Stopped` 31,6 giây sau khi mất tray, Tray một phiên; INT-06 xóa khi offline, agent tự xóa 1,57 giây sau khi nối lại, hồ sơ khác không đổi; INT-04 khi offline vẫn khóa `game-lab` đúng mốc quota + ân hạn, nối lại outbox 10 sự kiện gửi trong 1,7 giây, không trùng. | **Done**, chủ dự án xác nhận 12/12/2026. |
| TASK-081 | VM 11/12 tối: Tray báo hoàn thành, duyệt → cộng đúng 900 giây một lần, restart không lặp, từ chối không cộng; 12/12: Tray hiện kết quả duyệt (kèm số phút) hoặc từ chối. | **Done**, chủ dự án xác nhận 11/12/2026. |
| TASK-079 | Bộ kiểm thử bảo mật tự động đạt 16/16 (06/12/2026); ACL theo biên bản TASK-030, schema/quyền riêng tư theo TASK-073. | **Done** 06/12/2026. |
| Hồi quy toàn bộ 12/12/2026 | 72 verifier trên host Windows 11 (Python 3.14): 70 PASS, 2 NOT RUN, 0 FAIL. Lượt đầu có 3 mục lỗi do kiểm tra lỗi thời hoặc thiếu tham số, đã xử lý và chạy lại PASS: TASK-025 còn đòi mô tả service cũ "does not monitor" (đã đổi theo phạm vi hiện tại); `verify_prepared_setup.py` mặc định trỏ gói 10/12 (nay chọn gói mới nhất); TASK-078 HTTPS chạy với backend 18444. NOT RUN: TASK-031 (chỉ chạy trong VM với tham số, đã có biên bản VM) và TASK-032 (cần server cổng 8000 và tài khoản nhập tay). | PASS |

[Lọc](TASK-075-filter-acceptance.md) · [D1](TASK-077-time-demo-acceptance.md) · [Tích hợp](TASK-078-integration-acceptance.md) · [Bảo mật](TASK-079-security-acceptance.md)
