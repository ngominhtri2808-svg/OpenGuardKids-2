# Ma trận thử nghiệm Windows x64

Ngày 13/12/2026. NOT RUN là ca chưa chạy. BLOCKED là ca cần điều kiện đang thiếu.

Hồi quy tự động trên host đạt **81 PASS, 0 FAIL, 3 NOT RUN**. Bộ bỏ qua có các verifier tương tác đang dùng service/phiên hoặc endpoint lab riêng. Bộ test có chạy HTTPS/WSS và ghép đôi tổng hợp qua loopback. [Biên bản và vị trí log](../../evidence/windows-x64-release-20261213.md)

| Ca thử | Tự động trên host | VM Windows 11 lab | Windows 10 22H2 / máy vật lý |
| --- | --- | --- | --- |
| Build, PE x64, giải nén, tải Tk/SQLite/pywin32, đối chiếu EXE/ZIP | PASS x64 | NOT RUN EXE mới | NOT RUN |
| Cài sạch không Python, mở lần đầu, shortcut, UAC | NOT RUN | BLOCKED với x64, VM hiện có bản cũ | NOT RUN |
| Login, logout, CSRF, TOTP, HTTPS, ghép đôi | Có verifier với dữ liệu tổng hợp | PASS các luồng đã ghi cho bản lab cũ | NOT RUN |
| Lịch, quota, App Controller, DNS IPv4, SafeSearch, đường cứu hộ | Có verifier và mô phỏng | PASS bản trước theo TASK-077/078 | NOT RUN |
| SCM recovery, tray, reboot, tắt tray, khôi phục parent | Có verifier logic | PASS bản trước theo PROGRESS | NOT RUN |
| Mất Internet/backend, TLS pin sai, nối lại, refresh token, backend chậm | Có verifier HTTPS/WSS và offline | Có bằng chứng offline/reconnect với bản trước | NOT RUN |
| Standard user/admin, nhiều phiên/RDP, DPI 125–200% | Có verifier logic phiên | NOT RUN đa phiên và DPI với x64 | NOT RUN |
| Sleep, hibernate, thay mạng và IPv6 | NOT RUN | NOT RUN x64 | NOT RUN |
| Upgrade/sửa chữa, rollback có lỗi, gỡ an toàn | Có verifier PowerShell cho bản cũ | NOT RUN x64 | NOT RUN |
| Defender, SmartScreen, Firewall, chữ ký/timestamp | EXE x64 unsigned | NOT RUN | NOT RUN |
| CPU, RAM, đĩa, khởi động và ổn định dài hạn | Có kích thước artifact | NOT RUN số đo x64 | NOT RUN |

Ghi build Windows, CPU, SHA-256, quyền phiên, trạng thái ghép đôi và Event Log đã lược dữ liệu nhạy cảm. Lượt rollback dùng checkpoint và hồ sơ tổng hợp riêng. Bằng chứng cũ ở [TASK-077](../../evidence/TASK-077-time-demo-acceptance.md), [TASK-078](../../evidence/TASK-078-integration-acceptance.md), [TASK-084](../../evidence/TASK-084-independent-run.md) và [PROGRESS](../../PROGRESS.md).
