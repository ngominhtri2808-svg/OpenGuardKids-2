# Biên bản xác minh TASK-054 — SafeSearch

- Trạng thái: UDP query tổng hợp đã tới handler và log CNAME; chưa có xác nhận byte phản hồi ở client. nslookup vẫn timeout; kiểm tra trình duyệt còn chờ tích hợp DNS hệ thống.
- Người thực hiện: Codex triển khai prototype; chủ dự án xác minh lab.
- Ngày triển khai: 2026-12-05.
- Dịch vụ được chủ dự án chọn: Google, Bing, YouTube Restricted Mode.
- Môi trường: Windows PowerShell; chưa chạy lệnh xác minh trên máy người dùng.

## Cấu hình/đầu ra

- `catalogs/safe_search_policy_strict.json`
- `app/schemas/safe_search.py`
- `app/safe_search.py`
- `app/dns_filter.py` — trả CNAME cho endpoint được duyệt, trước luật category/block; ngoại lệ an toàn vẫn được xét trước.
- `app/safe_search_dns.py` — lệnh chạy proxy demo loopback.

Lượt thử đầu cho thấy cổng `5353` đang được dùng đồng thời bởi wildcard listeners; proxy đã đổi mặc định sang `127.0.0.1:15353/UDP` và từ chối chia sẻ cổng, không cần Administrator, không đổi cấu hình mạng Windows. Chủ dự án xác nhận PID `19020` chạy đúng module `app.safe_search_dns` trên cổng `15353`. Gói UDP tổng hợp tới handler, debug log `www.google.com type=5 class=1` và `SafeSearch CNAME: www.google.com -> forcesafesearch.google.com`; dòng xác nhận client nhận số byte chưa được gửi lại. `nslookup` trên Windows vẫn timeout. Cần mạng để chuyển tiếp các truy vấn không nằm trong SafeSearch.

## Cách kiểm tra CNAME bằng nslookup

PowerShell thường thứ nhất:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe -m app.safe_search_dns --upstream-ip 1.1.1.1 --port 15353 --debug
```

Giữ cửa sổ này chạy. Mở PowerShell thường thứ hai, chạy `nslookup`, rồi nhập lần lượt:

```text
server 127.0.0.1
set port=15353
set type=CNAME
www.google.com
www.bing.com
www.youtube.com
```

**Nhập hostname có dấu chấm cuối** để `nslookup` không tự nối hậu tố mạng (ví dụ `.lan`). Với `--debug`, cửa sổ proxy phải in ra query và dòng `SafeSearch CNAME`:

```text
www.google.com.
www.bing.com.
www.youtube.com.
```

Kết quả mong đợi lần lượt có CNAME `forcesafesearch.google.com`, `strict.bing.com`, `restrict.youtube.com`. Có thể kiểm tra thêm các hostname trong bảng tại `decisions/TASK-054-safe-search.md`. Gõ `exit` để thoát nslookup; nhấn `Ctrl+C` ở cửa sổ đầu để dừng proxy.

## Kiểm tra trình duyệt

Chưa thực hiện. Proxy cổng 15353 không được Windows resolver/trình duyệt dùng tự động, và prototype chưa cài cấu hình DNS vào adapter hay Windows Service. Không đánh dấu trình duyệt PASS cho tới khi tích hợp lab an toàn và xác nhận bằng truy vấn tìm kiếm trung tính; không truy vấn nội dung nhạy cảm.
