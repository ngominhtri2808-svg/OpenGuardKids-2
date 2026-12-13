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

## Kiểm tra CNAME trên host ngày 11/12/2026 — PASS

Chạy launcher thật `python -m app.safe_search_dns --upstream-ip 1.1.1.1 --port 15353 --debug` trên 127.0.0.1 (Windows 11 Pro 10.0.26300, Python 3.14.10). Không đổi DNS adapter của host. Client UDP gửi truy vấn CNAME thô vì `nslookup -port=15353` của Windows báo "No response from server" trong lượt này; chưa xác định nguyên nhân, nên dùng client UDP để đo.

| Hostname | rcode | Đích CNAME |
| --- | --- | --- |
| www.google.com | 0 (NOERROR), 1 answer | forcesafesearch.google.com |
| www.google.com.vn | 0, 1 answer | forcesafesearch.google.com |
| www.bing.com | 0, 1 answer | strict.bing.com |
| www.youtube.com | 0, 1 answer | restrict.youtube.com |
| m.youtube.com | 0, 1 answer | restrict.youtube.com |

Log proxy in đủ 5 truy vấn type=5. Hồi quy cùng lượt: TASK-051, TASK-074, TASK-075 PASS.

Trình duyệt vẫn NOT RUN: cần Windows Service đặt proxy làm DNS trong VM lab, rồi thử truy vấn tìm kiếm trung tính. TASK-054 giữ In Progress đến lúc đó.

## Nghiệm thu nslookup và trình duyệt trong VM ngày 11/12/2026 — PASS

- Môi trường như mục VM của TASK-051 (service lượt 18444, proxy `127.0.0.1:53`, upstream Default Switch `172.25.208.1`).
- Lỗi tìm thấy: câu trả lời SafeSearch chỉ có CNAME, không có A/AAAA của đích; Windows DNS client không tự hỏi tiếp nên trình duyệt không có địa chỉ. Đã sửa `app/dns_filter.py`: proxy hỏi upstream địa chỉ của **đích** (`forcesafesearch.google.com`, `strict.bing.com`, `restrict.youtube.com`) và gắn kèm sau CNAME; hostname gốc không bao giờ được gửi lên upstream. Mất upstream thì vẫn trả CNAME. Verifier mới `scripts/verify_task054_dns_answers.py` PASS; TASK-075 cập nhật kỳ vọng upstream và PASS.
- Truy vấn trực tiếp `127.0.0.1` sau bản sửa (UDP và TCP, 10/10):

| Hostname | Kết quả |
| --- | --- |
| `www.google.com`, `www.google.com.vn` | CNAME `forcesafesearch.google.com`, A `216.239.38.120` |
| `www.bing.com` | CNAME `strict.bing.com`, A `150.171.28.16`, `150.171.27.16` |
| `www.youtube.com`, `m.youtube.com` | CNAME `restrict.youtube.com`, A `216.239.38.120` |

- Trình duyệt Edge (tài khoản `OpenGuardLab`, resolver adapter đặt `127.0.0.1` bằng `lab_dns.ps1`), truy vấn trung tính `weather`:
  - Google: trang cài đặt báo Tìm kiếm an toàn "Tính năng lọc đang bật" và không thay đổi được vì người quản lý mạng đang kiểm soát.
  - Bing: trang Settings báo bắt buộc SafeSearch strict, không có tùy chọn đổi.
  - YouTube: "Restricted Mode: On — Turned on by your network administrator", nút gạt bị vô hiệu.
- Đã từ chối quyền vị trí và cookie không thiết yếu; khôi phục DNS adapter sau thử nghiệm. Không lưu ảnh chụp màn hình.
- Tiêu chí "kiểm chứng bằng nslookup và trình duyệt với truy vấn trung tính" đạt. Chủ dự án rà soát và xác nhận **Done** ngày 11/12/2026.
