# TASK-005 — Thiết kế thành phần OpenGuard Kids

- Ngày: 02/12/2026
- Trạng thái: Hoàn thành ngày 03/12/2026 theo yêu cầu của chủ dự án; kiểm tra Windows 10 được tách riêng tại TASK-004.
- Căn cứ: Checklist_OpenGuard_Kids.md, A02, trang 3–4.
- Người quyết định cuối cùng: Người dùng/chủ dự án.

## Lựa chọn đề xuất

| Hạng mục | Lựa chọn | Lý do |
| --- | --- | --- |
| Máy chủ lab | LAN, không dùng VPS cho bản lab | Giữ dữ liệu trong mạng do nhóm kiểm soát; tránh phụ thuộc nhà cung cấp ngoài. |
| Dashboard | Jinja2 + HTMX | Dùng chung Python/FastAPI, ít thành phần cần học, vẫn làm được giao diện trình duyệt điện thoại. |
| IPC dịch vụ ↔ khay | Windows named pipe có ACL | Chỉ giao tiếp cục bộ, không mở thêm cổng TCP; quyền pipe giới hạn cho SYSTEM và người dùng đang đăng nhập. |
| Kho dữ liệu | SQLite + SQLAlchemy riêng cho máy chủ và agent; WAL | Phù hợp lab/đồ án nhỏ, dễ kiểm tra; tách dữ liệu máy chủ khỏi cache/hàng đợi trên thiết bị. |
| Kết nối agent ↔ máy chủ | HTTPS/TLS 1.2+; ghim chứng chỉ ở agent | Bảo vệ dữ liệu trên LAN và xác minh đúng máy chủ. |

Người dùng đã duyệt cấu hình thiết kế này ngày 03/12/2026. Đây là quyết định thiết kế cho bản dự án; các lựa chọn là cách triển khai yêu cầu nguồn.

## Sơ đồ thành phần

```mermaid
flowchart LR
    P[Phụ huynh trên trình duyệt điện thoại/máy tính] -->|HTTPS trong LAN| D[Dashboard Jinja2 + HTMX]
    D -->|API nội bộ FastAPI| S[Máy chủ FastAPI + Uvicorn]
    S <--> DB[(SQLite máy chủ + SQLAlchemy + WAL)]
    S <-->|HTTPS/TLS 1.2+, heartbeat 60 giây, WebSocket lệnh| A[Windows Service / Agent]
    A <--> L[(SQLite cục bộ trong ProgramData<br/>policy cache + event queue)]
    A <-->|Named pipe, ACL| T[Tray UI trong phiên người dùng]
    T -->|Hiển thị trạng thái, thông báo, yêu cầu| C[Trẻ/người dùng thiết bị]
```

## Trách nhiệm thành phần

### Windows Service / Agent — vai trò mô phỏng M2

- Chạy nền theo thiết kế minh bạch; chính sách yêu cầu LocalSystem cho tác vụ hệ thống.
- Đọc chính sách đã xác minh từ kho cục bộ, quản lý quota/lịch và các bộ thực thi được duyệt.
- Gửi heartbeat 60 giây, nhận policy version/lệnh và đồng bộ sự kiện theo lô.
- Dùng TLS 1.2+ và xác minh chứng chỉ máy chủ được ghim.
- Không đọc nội dung, ghi phím, chụp màn hình hay lưu URL đầy đủ.
- Nếu không thể hiện trạng thái khay theo yêu cầu, dừng thay vì ẩn.

### Tray UI — vai trò mô phỏng M2/M3

- Chạy trong phiên người dùng, luôn cho thấy biểu tượng và trạng thái agent.
- Hiện thời gian còn lại, cảnh báo, giải thích lý do chặn, yêu cầu của trẻ và phản hồi.
- Chỉ gọi các lệnh cục bộ theo allow-list qua named pipe; không gửi lệnh shell tùy ý.

### Named pipe cục bộ

- Kênh duy nhất giữa tray UI và service trong thiết kế đề xuất.
- ACL giới hạn cho SYSTEM và tài khoản tương tác hiện tại; service xác thực người gọi và kiểm tra cấu trúc từng yêu cầu.
- Các thao tác gồm đọc trạng thái, gửi yêu cầu thêm giờ/xem lại, lấy thông báo và nhận kết quả; không cung cấp thao tác cấu hình tùy ý.

### Kho cục bộ

- SQLite dưới ProgramData, ACL hạn chế quyền ghi theo checklist.
- Chỉ giữ policy đã xác minh gần nhất và hàng đợi sự kiện tối thiểu khi ngoại tuyến.
- Service tiếp tục dùng policy hợp lệ gần nhất khi mất mạng; xử lý hết hạn theo quyết định TASK-003.

### Máy chủ FastAPI/Uvicorn — vai trò mô phỏng M1

- Cung cấp xác thực, ghép đôi thiết bị, policy, events, commands, reports và audit theo TASK-006.
- Lưu trữ SQLite/SQLAlchemy/WAL; kiểm tra quyền sở hữu ở tầng truy vấn.
- Đặt trong LAN lab; chỉ mở firewall cho thiết bị cần thiết; không đưa dịch vụ ra Internet trong bản lab.
- Dashboard và agent kết nối qua HTTPS/TLS; session dashboard và token thiết bị có phạm vi/quyền riêng.

### Dashboard — vai trò mô phỏng M3

- Giao diện web phụ huynh dùng được trên màn hình điện thoại, phục vụ từ máy chủ LAN qua HTTPS.
- Gọi API FastAPI; không truy cập trực tiếp database.
- Hiển thị quản lý quota/lịch/luật, yêu cầu, báo cáo và nhật ký theo quyền.

## Luồng chính

1. Phụ huynh mở dashboard qua HTTPS trên LAN và cập nhật policy.
2. Máy chủ tăng `policy_version`, lưu thay đổi và audit.
3. Agent kết nối/heartbeat qua TLS; kiểm tra chứng chỉ và tính toàn vẹn, tải phiên bản mới rồi lưu cache cục bộ.
4. Service áp chính sách; tray UI hiển thị trạng thái cho người dùng thiết bị.
5. Nếu mất mạng, agent dùng cache và xếp hàng sự kiện đã giảm thiểu dữ liệu; khi mạng về, đồng bộ theo lô và chống trùng.
6. Lệnh khẩn đi qua WebSocket TLS tới agent; service báo kết quả cho tray UI.

## Ranh giới tin cậy và điều kiện vận hành

- Trình duyệt phụ huynh ↔ máy chủ: HTTPS, session bảo vệ, CSRF và phân quyền.
- Máy chủ ↔ agent: TLS ghim chứng chỉ, token thiết bị, policy có chữ ký/HMAC theo quyết định TASK-035.
- Service ↔ tray UI: named pipe cục bộ có ACL; kiểm tra danh tính và allow-list.
- Service ↔ kho cục bộ: ACL NTFS; dữ liệu tối thiểu, quyền SYSTEM/Administrators theo checklist.
- Bản học hiện tại vẫn chạy API trên `127.0.0.1`; chuyển sang topology LAN chỉ sau khi TLS, auth và firewall được cấu hình. Không bind LAN khi chưa có các kiểm soát này.
- Không có VPS/đám mây bên thứ ba trong cấu hình lab đề xuất.

## Rà soát theo tiêu chí TASK-005

- Đã thể hiện Windows Service, Tray UI, máy chủ, dashboard web và kho cục bộ.
- Đã chỉ rõ giao tiếp giữa các thành phần và luồng policy/heartbeat/events/commands.
- Đã chọn phương án lab LAN thay cho VPS.
- Đã nêu trách nhiệm, ranh giới tin cậy và điều kiện an toàn tối thiểu.
- Người dùng đã duyệt thiết kế. Theo chỉ đạo ngày 03/12/2026, TASK-004 Windows 10 được để riêng và không chặn nghiệm thu sơ đồ TASK-005; kiểm tra hệ điều hành vẫn theo dõi tại TASK-004.


