# TASK-044 — Lịch tuần

- Trạng thái: Đã chốt thiết kế prototype; chờ chủ dự án chạy verifier.
- Người quyết định cuối cùng: Chủ dự án.
- Căn cứ: `Checklist_OpenGuard_Kids.md`, F1-02/TASK-044.

## Quy tắc

- Policy dùng `weekly_schedule.days`: đúng 7 hàng theo thứ Hai đến Chủ nhật, mỗi hàng đúng 48 ô.
- Mỗi ô là boolean nghiêm ngặt; `true` cho phép, `false` khóa. Ô số `i` áp dụng từ `00:00 + i × 30 phút` đến trước ranh giới kế tiếp.
- Caller truyền thời gian địa phương có timezone; evaluator chọn ngày và ô theo đồng hồ địa phương đó. Giao diện chọn/múi giờ thiết bị chưa triển khai.
- Bộ kiểm tra trả trạng thái của ô hiện tại và `next_check_seconds`, không quá 5 giây và ngắn hơn nếu sắp đến ranh giới ô. Như vậy logic có thể nhận ra ô khóa trong tối đa 5 giây nếu vòng kiểm tra agent gọi đúng hạn.
- Policy server từ chối schema sai trước khi ký; agent từ chối lịch sai trước khi cache. Dữ liệu lịch nằm trong policy đã ký và cache policy hiện có.

## Giới hạn

Verifier mô phỏng thời điểm qua ranh giới và kiểm tra lịch polling; không chờ đồng hồ thật, khóa phiên Windows hay kiểm tra timer của Windows Service. `app/weekly_schedule.py` hiện là evaluator logic, chưa được nối vào engine cưỡng chế. TASK-041 cũng loại lịch khỏi policy hiệu lực sau khi cache quá hạn.
