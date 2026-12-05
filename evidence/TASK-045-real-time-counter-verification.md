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

## Kết quả

Chờ chủ dự án chạy cả verifier mô phỏng và bài lab Windows; ghi console output, thời lượng đồng hồ độc lập và trạng thái session thực tế tại đây. Không đánh dấu Done chỉ dựa trên mô phỏng.

## Giới hạn

Bộ đếm chưa được nối với Windows Service hoặc bộ khóa thực; script phải chạy trong phiên Windows người dùng để đọc input age và input desktop. Không ghi nội dung phím gõ hay dữ liệu cá nhân.
