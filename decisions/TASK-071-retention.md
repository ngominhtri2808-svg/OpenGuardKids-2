# TASK-071 — Tự xóa sau 90 ngày

## Phạm vi lưu giữ

Mốc tuổi tính từ thời gian phát sinh tương ứng, so với UTC hiện tại trừ 90 ngày. Chỉ xóa khi timestamp **sớm hơn** cutoff; bản ghi đúng cutoff chưa bị xóa.

- Xóa lịch sử server: usage events, false-block reports, request decisions gắn với event/report đã xóa, audit records, commands, heartbeat cũ và event-batch idempotency metadata.
- Giữ pairing-code hash đã hết hiệu lực cùng consent evidence làm bằng chứng về lần ghép/đồng ý; code không thể dùng lại vì đã tiêu thụ hoặc quá hạn 10 phút.
- Xóa auth/child-view sessions cũ, old signed policy versions không phải policy mới nhất và không còn được event còn hạn tham chiếu.
- Local agent store xóa outbox event theo `ts`, quota tổng và `application_group_quota_state` theo ngày địa phương, clock rollback history theo UTC và remote policy cache nếu lần xác minh thành công cuối cùng đã quá 90 ngày. Clock high-water mark và policy demo singleton được giữ.
- Từ chối event upload có timestamp quá 90 ngày để retry/offline client không tạo lại dữ liệu đã hết hạn.
- Giữ parent account, child profile, device identity và policy mới nhất để không phá cấu hình đang dùng. Xóa dữ liệu của hồ sơ theo yêu cầu riêng thuộc TASK-072.

Xóa SQLite ở đây là xóa bản ghi logic; SQLite/WAL/filesystem không bảo đảm forensic secure erase. Không thay đổi `secure_delete`, vacuum hoặc WAL checkpoint theo cách làm chậm/khóa database dùng thật.

## Lịch chạy

- API database: một lần khi FastAPI khởi động, sau đó mỗi 24 giờ trong tiến trình API.
- Local ProgramData store: một lần khi Windows Service khởi động, sau đó mỗi 24 giờ khi service chạy; nếu dọn local thất bại thì thử lại sau một giờ và ghi lỗi không kèm dữ liệu.
- Job có thể chạy lặp an toàn. Dùng database tạm để kiểm tra, tuyệt đối không gọi purge thủ công nhắm vào database lab trong verifier.

## Phạm vi triển khai

- `app/services/retention.py`: cutoff UTC và xóa history server theo thứ tự an toàn FK.
- `app/main.py`: API lifecycle worker.
- `app/local_store.py`, `app/windows_service.py`: dọn store local.
- `app/routes/events.py`: chặn event cũ hơn retention cutoff.
- `scripts/verify_task071_retention.py`: verifier database tạm cho dữ liệu trước/sau cutoff.

## Nghiệm thu

Chủ dự án chạy `scripts/verify_task071_retention.py` ngày 2026-12-05; verifier hiện tại PASS trên database tạm, gồm cả thời hạn receipt/tombstone TASK-072. TASK-071 Done; không purge thủ công database lab trong bước xác minh.

## Bổ sung do TASK-072

Biên nhận xóa TASK-072 đã hoàn tất và ticket thiết bị dạng hash được giữ 90 ngày kể từ ACK cuối, sau đó dọn cùng nhau. Tombstone còn thiết bị offline không bị xóa dù quá 90 ngày vì cần ngăn thiết bị cũ đồng bộ dữ liệu trở lại. Chủ dự án đã chạy verifier hiện tại và xác nhận PASS.
