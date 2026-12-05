# Biên bản xác minh TASK-046 — Cảnh báo thời gian

- Ngày xác minh: 2026-12-05
- Trạng thái: PASS; hoàn thành logic cảnh báo và demo notification Windows.
- Người kiểm tra: Chủ dự án.
- Môi trường: Windows PowerShell và virtualenv tại `G:\open`.
- Phạm vi: Ranh giới 10/5/1 phút, chống lặp, đặt lại chu kỳ và nội dung notification.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task046_time_warnings.py
```

Chạy trong PowerShell thường, không cần quyền Administrator. Verifier dùng số giây giả lập, không chờ 10 phút và không bắt buộc mở tray.

## Kết quả cần thấy

- `10-, 5-, and 1-minute threshold transitions fire once each: PASS`
- `Skipped polling interval reports all elapsed warning milestones: PASS`
- `New countdown or policy revision re-arms warnings: PASS`
- `Visible warning messages match all three milestones: PASS`
- `TASK-046 time-warning verification: PASS`

## Demo notification Windows nhanh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.tray_agent --demo-time-warnings
```

Demo mở tray trong khoảng 30 giây và lần lượt gửi ba notification. Không cần Administrator/service và không chờ countdown 10 phút. Nó chỉ xác nhận hiển thị giao diện, không xác nhận timer quota thật.

Sau khi chủ dự án gửi kết quả, ghi ngày, console output verifier và xác nhận đã nhìn thấy cả ba notification tại đây.

## Kết quả thực tế

Chủ dự án chạy verifier và xác nhận Windows đã hiện thông báo 10, 5, 1 phút:

```text
10-, 5-, and 1-minute threshold transitions fire once each: PASS
Skipped polling interval reports all elapsed warning milestones: PASS
New countdown or policy revision re-arms warnings: PASS
Visible warning messages match all three milestones: PASS
TASK-046 time-warning verification: PASS (notification timing simulated; no Windows toast shown)
```

Output verifier mô phỏng logic; việc thông báo thực sự hiện trên Windows được chủ dự án xác nhận riêng.

## Giới hạn

Verifier chỉ xác minh logic tracker và message text; demo notification được chủ dự án xác nhận. Cảnh báo chưa nối trực tiếp với counter `daily_quota`.
