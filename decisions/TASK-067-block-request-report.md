# TASK-067 — Thống kê lần chặn

- Trạng thái: Done; đối chiếu dữ liệu tổng hợp PASS ngày 2026-12-05.

## Quyết định thiết kế

- Báo cáo dùng cùng cửa sổ tám tuần theo giờ Việt Nam UTC+7 của TASK-064–066.
- Lượt chặn được đếm từ hai event chính thức: `blocked_app` và `blocked_domain`. Báo cáo thể hiện tổng cùng từng loại, và liệt kê tối đa 100 event mới nhất; số tổng vẫn tính toàn bộ event trong kỳ.
- Yêu cầu trẻ được tổng hợp từ event `unlock_request` và bảng `FalseBlockReport`; mỗi dòng hiện loại yêu cầu, nội dung tối thiểu, thời gian, thiết bị và trạng thái `pending`/`approved`/`rejected`.
- Danh sách yêu cầu lấy tối đa 100 mục mới nhất trong kỳ. Không suy diễn event chặn thành thời gian sử dụng hay khẳng định đã cưỡng chế thành công trên Windows.
- Chỉ parent đang đăng nhập sở hữu child được truy vấn. Nội dung mã hóa chỉ giải mã trong lúc render; response đặt `Cache-Control: no-store`.

## Phạm vi triển khai

- `app/services/usage_reports.py`: tổng hợp số event chặn và hợp nhất hai nguồn yêu cầu theo thời gian.
- `app/routes/parent_usage_reports.py`: route `/parent/children/{child_id}/reports/blocks`, xác thực parent session và quyền sở hữu child.
- `templates/parent_block_request_report.html`: tổng số chặn, danh sách chặn và danh sách yêu cầu có trạng thái.
- `templates/parent_dashboard_real.html`: liên kết **Lần chặn & yêu cầu** trong hồ sơ trẻ.

## Giới hạn

Số liệu phản ánh dữ liệu server đã nhận. Nếu agent chưa phát event `blocked_app`/`blocked_domain`, số lần chặn hiển thị 0 dù policy có luật chặn. Không khẳng định enforcement Windows thật.

## Nghiệm thu

Verifier đối chiếu tổng ứng dụng/miền và danh sách yêu cầu với bộ event/yêu cầu có tổng biết trước đã PASS; đã kiểm tra trạng thái, loại event, khoảng thời gian, child scope và trạng thái rỗng. Biên bản: `evidence/TASK-067-block-request-report.md`.
