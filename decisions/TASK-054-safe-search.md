# Quyết định TASK-054 — SafeSearch qua DNS

- Trạng thái: Chủ dự án chọn Google, Bing và YouTube Restricted Mode; prototype DNS CNAME đã triển khai. Chờ xác minh trên máy và tích hợp đường DNS cho trình duyệt.
- Người quyết định cuối cùng: Chủ dự án.
- Ngày chọn dịch vụ: 2026-12-05.
- Chế độ prototype: Strict cho cả ba dịch vụ; cấu hình DNS riêng, không tự đổi DNS của Windows.

## Hostname và CNAME đã cấu hình

| Dịch vụ | Hostname truy vấn | CNAME đích |
| --- | --- | --- |
| Google Search | `www.google.com`, `www.google.com.vn` | `forcesafesearch.google.com` |
| Bing | `www.bing.com` | `strict.bing.com` |
| YouTube Restricted Mode | `www.youtube.com`, `m.youtube.com`, `youtubei.googleapis.com`, `youtube.googleapis.com`, `www.youtube-nocookie.com` | `restrict.youtube.com` |

Các hostname YouTube là danh sách Google công bố cho cấu hình DNS; không thêm `youtube.com`, `youtu.be` hoặc `googleapis.com` chung vì Google cảnh báo có thể làm dịch vụ hoạt động sai. Tham khảo [Google: Lock SafeSearch for accounts, devices & networks](https://support.google.com/websearch/answer/186669) và [Google Workspace: Control YouTube content available to users](https://knowledge.workspace.google.com/admin/youtube/control-youtube-content-available-to-users). Với Bing, Microsoft nêu ánh xạ `www.bing.com` tới `strict.bing.com` ở cấp mạng trong [Microsoft Learn](https://learn.microsoft.com/en-us/microsoftsearch/security-for-search).

## Giới hạn

`catalogs/safe_search_policy_strict.json` bật các rewrite trong cấu hình; `LocalDnsFilteringProxy` chỉ áp dụng khi caller truyền policy này. Lệnh `python -m app.safe_search_dns` chạy demo proxy trên loopback (mặc định cổng 5353) và không sửa DNS adapter, hosts file, registry hay service. SafeSearch/Restricted Mode là lớp lọc của nhà cung cấp, không phải bảo đảm rằng mọi nội dung nhạy cảm đều bị loại.

Chưa có luồng tự cấu hình DNS cho trình duyệt/Windows. Vì vậy `nslookup` có thể kiểm tra trực tiếp proxy demo; kiểm tra trình duyệt yêu cầu tích hợp DNS adapter/service trong lab và chưa được xác nhận. TASK-054 còn In Progress cho tới khi có bằng chứng theo checklist.
