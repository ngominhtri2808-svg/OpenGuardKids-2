# TASK-013 — Giới hạn tốc độ và phân trang

- Ngày nghiệm thu: 03/12/2026
- Căn cứ: Checklist_OpenGuard_Kids.md, F5-03, trang 3 và 7.
- Trạng thái: Middleware và helper phân trang hoàn thành cho bản lab.

## Rate limit theo IP

- Thông thường: tối đa 120 request/IP mỗi 60 giây.
- Các path `/auth` và `/auth/*`: tối đa 30 request/IP mỗi 60 giây.
- Thuật toán: sliding window, trả HTTP 429 với mã `rate_limited` và `Retry-After`.
- Khóa IP lấy từ socket peer `scope.client`; bỏ qua `X-Forwarded-For` để client không tự giả mạo IP. Nếu sau này đặt reverse proxy, chỉ thêm hỗ trợ header sau khi cấu hình rõ proxy đáng tin.
- IP chỉ nằm trong bộ nhớ của limiter tối đa cửa sổ và không được ghi log. Số bucket có giới hạn 10.000.
- Tài khoản lockout sau 5 lần sai (TASK-012) vẫn hoạt động độc lập bên cạnh giới hạn theo IP.

## Phân trang

- `PaginationParams`: mặc định page 1, page size 25; page size từ 1–100; page number từ 1–10.000; field thừa bị từ chối.
- `paginate_query`: giới hạn SQL `LIMIT/OFFSET`, trả `items`, tổng số dòng, trang hiện tại và tổng trang.
- Caller phải cung cấp thứ tự ổn định có khóa phân xử duy nhất (ví dụ `created_at, id`) để tránh kết quả đổi thứ tự giữa các trang.
- Các route danh sách chưa được viết; helper sẽ được dùng khi triển khai `/audit`/`/reports` và các list route.

## Giới hạn cấu hình hiện tại

Limiter là in-memory cho môi trường lab một tiến trình. Nếu chạy nhiều worker/instance, mỗi worker có bucket riêng; khi đó cần một store chia sẻ do chủ dự án duyệt trước khi triển khai production. Ngưỡng 120/30 là cấu hình khởi đầu của bản lab, có thể điều chỉnh khi đo tải/NAT của môi trường thực.

## Kiểm chứng

Chạy `python .\scripts\verify_task013_rate_pagination.py` trong virtualenv dự án:

```text
General IP limit: PASS (3 allowed; 4th receives 429)
Forwarded IP spoofing: PASS (X-Forwarded-For does not change client bucket)
Per-IP isolation: PASS
Auth IP limit: PASS (2 allowed in isolated test config; next receives 429)
Window expiry: PASS
Pagination bounds: PASS (page size capped at 100)
Multi-page query: PASS (5 rows => 2, 2, 1; no duplicates/missing rows)
Temporary database: removed automatically
TASK-013 rate/pagination verification: PASS
```

Ngưỡng nhỏ trong phép thử chỉ để chạy nhanh; middleware của app dùng cấu hình mặc định đã nêu. Database chỉ có dữ liệu tổng hợp và tự xóa.
