# Biên bản xác minh TASK-045 — Đếm thời gian thực

- Trạng thái: Chờ chủ dự án xác minh; TASK-045 vẫn In Progress.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell trong phiên người dùng tương tác, virtualenv tại `G:\open`.
- Bộ kiểm tra nhanh: mô phỏng một giờ, khóa/idle, ngưỡng 5 phút và sai số tối đa 30 giây.
- Bài lab nghiệm thu: chạy một giờ thực, gồm đoạn khóa máy và idle; so sánh counter với đồng hồ độc lập.

## Chạy mô phỏng nhanh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py
```

## Chạy bài lab Windows một giờ

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task045_usage_counter.py --live-hour
```

Chạy trong PowerShell thường, không cần quyền Administrator. Khi script nhắc, bật đồng hồ độc lập và làm theo các mốc: phút 0–15 dùng máy; phút 15–20 khóa máy; phút 20–30 mở máy rồi để yên; phút 30–60 dùng máy. Kết quả mục tiêu khoảng 3000 giây active trong 3600 giây, sai số không quá 30 giây.

## Kết quả ngày 07/12/2026 trên VM Windows 11

Chủ dự án chạy `--live-hour` trong PowerShell thường của VM `OpenGuardKids-Lab`, đường dẫn mã `C:\Users\ngomi\OpenGuardKids`. Verifier mô phỏng đầu lượt PASS. Script đi qua đủ mốc 15/20/30 phút và kết thúc cửa sổ đo 3600 giây. Kết quả live:

```text
Expected active time: 3000 seconds
Counter active time: 2026.9 seconds
Absolute error: 973.1 seconds
RuntimeError: Live one-hour counter error exceeded 30 seconds: 973.1
```

**Kết quả: FAIL; TASK-045 vẫn In Progress.** Ảnh người dùng cung cấp cho thấy kết quả console, nhưng chưa có số cuối của stopwatch độc lập hoặc ghi chép thời điểm khóa/mở khóa và mức tương tác thực tế trong hai pha dùng máy. Vì vậy chưa thể quy lỗi cho bộ đếm hay thao tác lab. Nếu VM không nhận input liên tục trong các pha 0–15 và 30–60, bộ đếm sẽ dừng sau 5 phút idle; script hiện chỉ in tổng cuối, chưa cho biết pha nào mất thời gian. Cần chẩn đoán tín hiệu khóa/idle trong VM trước khi chạy lại bài 60 phút. Không dùng kết quả này để đánh dấu Done.

## Lượt đo lại ngày 07/12/2026

Chủ dự án chạy lại `--live-hour` trên VM. Console báo `Counter active time: 1195.9 seconds`, `Absolute error: 1804.1 seconds` và `RuntimeError: Live one-hour counter error exceeded 30 seconds: 1804.1`. **FAIL lần hai; TASK-045 vẫn In Progress.** Chưa có số cuối stopwatch hoặc quan sát từng pha, nên chưa kết luận nguyên nhân. Phép lấy mẫu riêng sau lượt đầu báo `workstation_locked: False`, `idle_seconds: 0.109` tại thời điểm đang thao tác; mẫu tức thời đó không giải thích được cả giờ trước.

Đã bổ sung `--probe-seconds 60` để in tín hiệu khóa/idle và thời gian được tính mỗi 10 giây khi di chuột trong VM. Lệnh này chỉ để chẩn đoán, không thay thế nghiệm thu 60 phút. Bài `--live-hour` cũng in tổng theo từng pha sau khi hoàn tất để thấy pha nào hụt thời gian.

## Probe 60 giây trên VM ngày 07/12/2026

Chủ dự án cập nhật mã và chạy `--probe-seconds 60`, di chuột trong VM. Các mẫu `t=0,10,20,30,41,51` đều báo `locked=False`; `idle` nằm trong khoảng 0,0–5,5 giây. Tổng cuối: `counted=59.0s`, `locked_samples=0`, `long_idle_samples=0`. **PASS cho tín hiệu hoạt động trong VM ở trạng thái mở khóa và đang thao tác.** Probe không kiểm trạng thái khóa/idle >5 phút và không xác định pha nào của hai lượt 60 phút trước bị thiếu. Chưa đánh dấu TASK-045 Done.

## Giới hạn

Bộ đếm chưa được nối với Windows Service hoặc bộ khóa thực; script phải chạy trong phiên Windows người dùng để đọc input age và input desktop. Không ghi nội dung phím gõ hay dữ liệu cá nhân.
