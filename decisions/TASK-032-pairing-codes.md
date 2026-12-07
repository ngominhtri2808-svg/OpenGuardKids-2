# TASK-032 — Mã ghép đôi

- Ngày cập nhật: 2026-12-08
- Trạng thái: Done; logic, portal phụ huynh, agent lab cùng máy và từ chối session/CSRF qua HTTP đã PASS.
- Căn cứ: Checklist_OpenGuard_Kids.md, E01, trang 4; TASK-006/019/023/031.

## Thiết kế

- `GET /enroll/consent` công bố nội dung đồng ý có version `device-pairing-v1` để dashboard hiển thị trước khi yêu cầu tạo mã.
- `POST /enroll/codes` nhận child ID, xác nhận consent và version consent. Chỉ session phụ huynh còn hiệu lực, có CSRF token đúng, và child thuộc đúng parent mới tạo được mã.
- Mã gồm đúng 8 ký tự ngẫu nhiên từ alphabet không có ký tự dễ nhầm, có hạn 10 phút. API trả plaintext một lần; database chỉ lưu SHA-256 digest. Lookup helper từ chối mã sai định dạng, hết hạn hoặc đã tiêu thụ.
- Tạo một `PairingConsent` gắn với code, parent và child, lưu UTC timestamp, version và SHA-256 của nguyên văn consent đã hiển thị. Dòng này là bằng chứng kỹ thuật cho xác nhận trong prototype, không thay thế đánh giá pháp lý/consent thật.
- `create_store()` tạo thêm bảng consent khi mở schema. Dashboard và route đăng nhập phụ huynh đã được nối với luồng tạo mã.

## Nghiệm thu

Ngày 2026-12-03, chủ dự án chạy `scripts/verify_task032_pairing_code.py`; các kiểm tra consent bắt buộc, ownership, mã 8 ký tự/hạn 10 phút/hash-only, hết hạn/đã dùng và consent evidence đều PASS. Biên bản: `evidence/TASK-032-pairing-code-verification.md`.

Ngày 07/12/2026, chủ dự án xác nhận dashboard yêu cầu consent, hủy không tạo mã, đồng ý tạo mã, agent lab cùng máy dùng mã để enroll và nhận policy đã ký. Ngày 08/12/2026, `scripts/verify_task032_http_csrf.py` PASS: thiếu session HTTP 401, đăng nhập phụ huynh lab HTTP 200, thiếu CSRF HTTP 403. Script không tạo mã. Biên bản: `evidence/TASK-032-pairing-code-verification.md`. Ghép VM qua mạng và bài tích hợp trên Windows 10/11 thuộc TASK-078.
