# Biên bản TASK-059 — Cấu hình danh sách ứng dụng

- Ngày triển khai: 2026-12-05
- Người triển khai: Codex (UI/API)
- Người nghiệm thu lab: Chủ dự án
- Trạng thái: Đạt xác minh portal và agent lab (Done)

## Đầu ra

- Dashboard phụ huynh có liên kết **Ứng dụng** theo từng hồ sơ trẻ.
- Trang cho phép thêm/xóa luật `allow`/`block`; chọn file `.exe` sẽ tính SHA-256 trong trình duyệt. File không được upload.
- API tạo policy version đã mã hóa/ký và giữ nguyên các trường hiện có. Client agent lab xác minh schema, cache và in luật ứng dụng để kiểm tra đồng bộ.

## Kết quả kiểm tra

Chủ dự án xác nhận trên lab:

1. Portal lưu và tải lại policy version 12: đạt.
2. Agent báo `applications: new text document.exe=block`: đạt.
3. Agent báo thêm `deskin_setup_v3.3.5.3_x64.exe=allow`: đạt.
4. Sau khi xóa hết luật, agent báo `applications empty`: đạt.
5. Không kiểm tra kết thúc tiến trình thật: TASK-059 chỉ cấu hình/lưu/đồng bộ policy, chưa nối detector hoặc terminator Windows.

## Ghi chú nghiệm thu

Môi trường: Windows PowerShell và portal/agent lab. Người kiểm tra: Chủ dự án. Ngày: 2026-12-05. Verifier tự động không chạy trong lượt này.
