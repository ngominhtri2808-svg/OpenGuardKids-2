# OpenGuard Kids — Quy tắc an toàn và thử nghiệm

Trạng thái: Quy tắc đã được rà soát cho bản học cá nhân hiện tại  
Ngày lập: 02/12/2026

## Quy tắc bắt buộc theo checklist nguồn

1. Không đọc nội dung tin nhắn, thư hoặc tài liệu.
2. Không ghi phím, chụp màn hình hoặc lưu URL đầy đủ; chỉ xử lý siêu dữ liệu tối thiểu đã nêu trong yêu cầu.
3. Không ẩn tiến trình/dịch vụ, dùng rootkit hoặc chống gỡ kiểu mã độc.
4. Không gửi dữ liệu cho bên thứ ba.
5. Chỉ thử trên máy lab do nhóm kiểm soát và được phép sử dụng; không thử trên trẻ thật hoặc máy người khác khi chưa được đồng ý.
6. Dùng dữ liệu giả lập và miền công khai an toàn/trung tính do nhóm quản lý. Không gọi tổng đài thật trong thử nghiệm.
7. Khi agent không thể hiển thị biểu tượng hoạt động theo thiết kế minh bạch, agent phải tự dừng; không chuyển sang chế độ ẩn.

## Cách ghi bằng chứng

Mỗi phép thử ghi mã ca thử, ngày, người thử, phiên bản, hệ điều hành, dữ liệu giả lập, kết quả mong đợi/thực tế và đường dẫn bằng chứng. Không đưa dữ liệu cá nhân hoặc bí mật vào ảnh chụp, log hay báo cáo.

## Điều kiện cần rà lại nếu chuyển sang đồ án chính thức

- Nhóm chính thức rà soát lại quy tắc trước khi đưa mã/bản demo vào nghiệm thu chung.
- Ghi các máy lab bổ sung và người chịu trách nhiệm nếu dùng thiết bị ngoài máy cá nhân hiện tại.
- Xin phép và rà soát lại trước mọi thay đổi làm mở rộng phạm vi thử nghiệm.

## Kết quả rà soát hiện tại

Bản hiện tại có API health, service Windows và tray UI minh bạch; kênh service–tray chỉ bind loopback, timer là demo, SQLite là kho local thử nghiệm. Code chưa giám sát hoạt động máy, đọc cửa sổ/URL, hoặc thực thi hạn chế ứng dụng/website. Event chỉ được thêm qua endpoint đã xác thực và phải đúng schema tối thiểu; thử nghiệm dùng dữ liệu tổng hợp. Chi tiết và kết luận TASK-002 nằm trong `decisions/TASK-002-safety.md`. Nếu thêm giám sát hoặc cưỡng chế luật, rà soát lại trước khi triển khai.

## Truy vết

TASK-002; nguồn: Checklist_OpenGuard_Kids.md, yêu cầu P02, trang 2. Chi tiết rà soát và căn cứ nghiệm thu: `decisions/TASK-002-safety.md`; kết quả chạy API: `evidence/step-01-api-health.md`.


