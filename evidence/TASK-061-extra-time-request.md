# Biên bản TASK-061 — Xin thêm giờ

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex (tray/API/portal)
- Người nghiệm thu lab: Chủ dự án
- Trạng thái: Đạt xác minh portal (Done)

## Đầu ra

- Tray client lab có nút **Xin thêm 15 phút** sau khi enroll thiết bị.
- Nút gửi event `unlock_request` tới API bằng device bearer và idempotency key.
- API lưu event đã mã hóa, gắn child/device lấy từ token đã xác thực.
- Trang phụ huynh `/parent/children/{child_id}/requests` liệt kê thời gian, số phút và fingerprint/ID thiết bị; chỉ chủ hồ sơ được xem.

## Kết quả chủ dự án xác nhận

- Ảnh portal hiển thị **Xin thêm 15 phút** với nhãn **Yêu cầu đã gửi**: PASS.
- Yêu cầu nằm trong hồ sơ đúng trẻ và hiện device fingerprint Windows, agent `0.1.0-lab`, device ID `8715afa7-cdef-454a-a66d-3476af799b36`: PASS.
- Portal ghi event ID `1` lúc `17:42:55 5/12/2026`; yêu cầu được lưu và phụ huynh đọc được: PASS.
- Không có thao tác phê duyệt/cộng giờ trên trang; TASK-061 chỉ gửi/lưu/hiển thị yêu cầu.

## Ghi chú nghiệm thu

Môi trường: Windows lab, portal phụ huynh. Người kiểm tra: Chủ dự án. Ngày xác nhận: 2026-12-05. Agent `0.1.0-lab`. Bằng chứng hình ảnh được chủ dự án gửi trong cuộc trò chuyện; verifier tự động không chạy.
