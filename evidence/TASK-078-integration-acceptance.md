# Biên bản TASK-078 — Nghiệm thu luồng tích hợp

- Trạng thái: In Progress — runbook đã lập; chưa có lần chạy tổng hợp Windows 10/11.
- Người lập ma trận: Codex.
- Người kiểm tra lab: Chờ chủ dự án.
- Môi trường: VM Windows 11 đã được chủ dự án tạo và chạy Python 3.14.10/kiểm tra môi trường PASS trong lượt lab trước; chủ dự án xác nhận ngày 08/12/2026 chưa có VM Windows 10.
- Mạng Hyper-V Default Switch ngày 08/12/2026: IPv4 máy chính `172.24.80.1`; IPv4 VM Windows 11 `172.24.94.104`, subnet mask `255.255.240.0`, gateway `172.24.80.1`. Đây là IP riêng của lab và có thể thay đổi khi Hyper-V tạo lại mạng. Chưa xác minh HTTPS hoặc enrollment qua cặp IP này.

## Ma trận trạng thái hiện tại

| Ca | Trạng thái hồ sơ hiện tại | Còn cần cho TASK-078 |
| --- | --- | --- |
| INT-01 Ghép đôi/enrollment | TASK-032 Done: consent, session/CSRF và agent lab cùng máy qua HTTP loopback PASS; TASK-033 logic PASS | Xác minh ghép VM qua mạng và luồng tích hợp trên Win10/Win11 |
| INT-02 Policy | TASK-037 verifier PASS; TASK-057 có xác nhận policy version cập nhật ngoài lab | Ghi một lượt tương quan end-to-end và cache/restart trên mỗi OS |
| INT-03 Lệnh | TASK-038 verifier logic PASS | Ghi thời gian thực từ lệnh tới nhận/ACK trên socket/client; không coi command queued là timer đã áp dụng |
| INT-04 Offline/recovery | TASK-039/040/041 verifier mô phỏng PASS | Thử ngắt/kết nối mạng ở lab; kiểm version, outbox và chống trùng |
| INT-05 Yêu cầu | TASK-063 lab đã xác nhận 4 trạng thái, tray và portal reload; biên bản hiện Done | Ghi lại/tái lập request/decision/ACK trong lượt tích hợp trên Win10/Win11 |
| INT-06 Xóa dữ liệu | TASK-072 verifier và một lượt lab đã PASS | Chạy/ghi ca tổng hợp trên cả OS bằng child/device dùng một lần; đối chứng child khác |
| INT-07 Watchdog | TASK-029 Done; logic/watchdog và SCM đã có bằng chứng Windows | Ghi OS/build cụ thể trong đợt tổng hợp; không cần làm lại nếu bằng chứng cùng OS/phạm vi còn hợp lệ |

## Giới hạn và bảo vệ dữ liệu thử

Không chạy thao tác xóa trên child hiện có của gia đình. Tạo hồ sơ dùng một lần cho INT-06. Không đưa bearer token, pairing code, cookie, khóa dữ liệu hoặc mật khẩu vào log/ảnh. Chỉ dùng thời gian đo bằng đồng hồ độc lập cho các ngưỡng; không lấy timestamp log của server làm thay thế cho đồng hồ client khi kiểm tra 60 giây/5 giây.

## Kết quả thực tế

Chưa chạy toàn bộ bài tích hợp TASK-078. Ngày 08/12/2026 đã tạo chứng chỉ HTTPS cho `172.24.80.1`, xác minh bằng OpenSSL `-verify_ip` PASS, khởi chạy API HTTPS trên giao diện Hyper-V port 8443 và chạy `scripts/verify_task078_https_link.py` trên máy chính: TLSv1.3, certificate/hostname PASS, `/health` HTTP 200 PASS. Sau khi bật Guest Service Interface và chép certificate công khai, chủ dự án chạy cùng verifier **trong VM Windows 11**: TLSv1.3 certificate/hostname PASS, `/health` HTTP 200 PASS, Windows 11 build 26300, Python 3.14.10. Đây là mốc kết nối an toàn, chưa phải INT-01 enrollment hoặc INT-02 policy. Máy chính vẫn trả `/health` HTTP 200 trên loopback port 8000; public policy trust file được xuất lại và trùng hash với file đã có. Chưa có kết quả INT-01…07 đầy đủ hoặc Windows 10. Runbook và tiêu chí chi tiết tại `decisions/TASK-078-integration-acceptance.md`. Ghi ngày, Windows build/Python, từng kết quả, độ trễ đo, lỗi và lần kiểm tra lại sau khi chủ dự án chạy lab.
