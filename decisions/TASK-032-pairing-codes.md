# TASK-032 — Mã ghép đôi

- Ngày cập nhật: 2026-12-03
- Trạng thái: Backend tạo mã và verifier logic đã PASS; tạm hoãn kiểm thử phụ huynh end-to-end cho tới khi có luồng đăng nhập/dashboard. Giữ In Progress.
- Căn cứ: Checklist_OpenGuard_Kids.md, E01, trang 4; TASK-006/019/023/031.

## Thiết kế

- `GET /enroll/consent` công bố nội dung đồng ý có version `device-pairing-v1` để dashboard hiển thị trước khi yêu cầu tạo mã.
- `POST /enroll/codes` nhận child ID, xác nhận consent và version consent. Chỉ session phụ huynh còn hiệu lực, có CSRF token đúng, và child thuộc đúng parent mới tạo được mã.
- Mã gồm đúng 8 ký tự ngẫu nhiên từ alphabet không có ký tự dễ nhầm, có hạn 10 phút. API trả plaintext một lần; database chỉ lưu SHA-256 digest. Lookup helper từ chối mã sai định dạng, hết hạn hoặc đã tiêu thụ.
- Tạo một `PairingConsent` gắn với code, parent và child, lưu UTC timestamp, version và SHA-256 của nguyên văn consent đã hiển thị. Dòng này là bằng chứng kỹ thuật cho xác nhận trong prototype, không thay thế đánh giá pháp lý/consent thật.
- `create_store()` tạo thêm bảng consent khi mở schema. Chưa có dashboard hoặc route login trong ứng dụng hiện tại; endpoint chờ giao diện và authentication flow được tích hợp.

## Kiểm tra còn lại

Ngày 2026-12-03, chủ dự án chạy `scripts/verify_task032_pairing_code.py`; các kiểm tra consent bắt buộc, ownership, mã 8 ký tự/hạn 10 phút/hash-only, hết hạn/đã dùng và consent evidence đều PASS. Biên bản: `evidence/TASK-032-pairing-code-verification.md`.

Kiểm thử HTTP có parent session/CSRF và thao tác từ dashboard được hoãn tới khi các thành phần đăng nhập/giao diện được triển khai. Có thể tiếp tục các task backend độc lập; quay lại TASK-032 trước nghiệm thu luồng ghép đôi tích hợp. TASK-032 vẫn In Progress.
