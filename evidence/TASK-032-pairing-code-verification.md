# Biên bản xác minh TASK-032 — Mã ghép đôi

- Ngày: 2026-12-03
- Người kiểm tra: Chủ dự án
- Cách chạy: Windows PowerShell; database tổng hợp trong thư mục tạm
- Trạng thái: Logic nghiệp vụ PASS; luồng portal/API/agent lab loopback PASS ngày 07/12/2026; còn xác minh từ chối CSRF thiếu trên phiên phụ huynh trước khi chốt Done.

## Kết quả

Chủ dự án chạy `scripts/verify_task032_pairing_code.py`; verifier báo:

- `Explicit consent required before code creation: PASS`
- `Child ownership scope: PASS`
- `Eight-character code, ten-minute expiry, hash-only storage: PASS`
- `Expired code rejection: PASS`
- `Versioned, timestamped consent evidence and consumed-code rejection: PASS`
- Kết thúc `TASK-032 pairing-code verification: PASS`; database tạm đã được xóa và mã không in ra.

## Luồng HTTP lab ngày 07/12/2026

- API `app.main` chạy trên máy chính qua `http://127.0.0.1:8000`; `GET /enroll/consent` trả HTTP 200.
- Chủ dự án đăng nhập portal phụ huynh. Bấm **Ghép thiết bị lab** rồi chọn **Hủy** ở consent: không thấy mã xuất hiện. Sau khi chuẩn bị agent và đồng ý consent, portal tạo mã; mã chỉ được nhập vào prompt ẩn, không chia sẻ trong biên bản.
- `app.policy_lab_agent --enroll` báo `Device enrolled. Credentials remain in memory and will not be printed or saved.`, bắt đầu polling mỗi 5 giây, kiểm khóa công khai `openguard-lab-ed25519-v1` và báo `Applied policy version 23` đúng hồ sơ trẻ thử nghiệm. Điều này xác nhận mã đã được tiêu thụ thành công qua route enrollment và agent nhận policy đã ký. Không ghi device/child ID đầy đủ vào biên bản này.
- Gửi `POST /enroll/codes` qua HTTP loopback **không có session cookie** bằng client riêng: HTTP 401. Không có mã mới được trả về.

## Còn chờ

Một lần POST từ phiên phụ huynh **có cookie nhưng thiếu `X-CSRF-Token`** phải nhận HTTP 403. Chưa có bằng chứng thực nghiệm cho ca này, nên TASK-032 vẫn In Progress. Luồng vừa xác minh dùng portal/agent cùng máy chính; không tuyên bố đã ghép VM qua mạng, việc đó thuộc nghiệm thu tích hợp TASK-078.

Đã chuẩn bị `scripts/verify_task032_http_csrf.py` để kiểm tra HTTP 401/403 qua một phiên lab riêng trên loopback. Script dùng mã trẻ không tồn tại, không tạo mã ghép đôi và không in mật khẩu, token hay mã xác thực. Chờ chủ dự án chạy script khi API đang mở và gửi các dòng PASS để chốt biên bản.
