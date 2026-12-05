# TASK-006 — Đặc tả giao thức máy chủ và agent

- Ngày: 03/12/2026
- Trạng thái: Đặc tả hoàn thành ngày 03/12/2026; các tham số thuộc phạm vi TASK-013/019/035/040 sẽ được chốt tại các task đó.
- Người quyết định cuối cùng: Người dùng/chủ dự án.
- Căn cứ: Checklist_OpenGuard_Kids.md, A03, trang 3–4.

## Quy ước chung

- Giao thức ứng dụng dùng HTTPS/TLS 1.2 trở lên; WebSocket dùng WSS trên cùng máy chủ. Không đưa token vào query string.
- Dữ liệu và response là JSON UTF-8; thời gian dùng ISO 8601 UTC; thời lượng là số giây.
- JSON lỗi thống nhất: `{"error":{"code":"...","message":"...","request_id":"...","retryable":false}}`. `message` không chứa bí mật hoặc dữ liệu cá nhân thừa.
- Dashboard dùng session cookie; agent dùng `Authorization: Bearer <access_token>`. Access token hết hạn sau 15 phút, gắn với `device_id`; refresh token được xoay vòng và thu hồi phía máy chủ khi gỡ thiết bị.
- Lỗi mạng có thể thử lại theo backoff; mutation phải có khóa chống trùng ngoài từng event record. Chưa quyết định định dạng cuối của idempotency key; đề xuất header `Idempotency-Key` cho mỗi lô.
- Máy chủ phân quyền và kiểm tra quyền sở hữu đối tượng tại tầng truy vấn, không tin `child_id`/`device_id` do client tự gửi.

Ma trận role tối thiểu và helper kiểm tra phía server được chốt tại TASK-023: parent quản lý dữ liệu trẻ thuộc mình; child-view chỉ đọc báo cáo của child đã gắn với identity; admin quản trị nền tảng nhưng không đọc dữ liệu gia đình mặc định. Admin cần grant `audit:view:any` rõ ràng để xem audit; parent vẫn phải qua query ownership ở TASK-024.

## Endpoint

### 1. Xác thực phụ huynh — `/auth`

| Method / path | Yêu cầu | Thành công | Lỗi chính |
| --- | --- | --- | --- |
| `POST /auth/login` | `email`, `password`, CSRF token | `200`; session cookie HttpOnly, Secure, SameSite=Lax, tối đa 12 giờ | `400` dữ liệu sai; `401` thông tin không hợp lệ; `423` khóa tạm; `429` giới hạn tốc độ |
| `POST /auth/refresh` | Session/refresh hiện tại, CSRF token | `200`; gia hạn theo quy tắc session, xoay refresh token nếu dùng token flow | `401` hết hạn/thu hồi; `403` CSRF |
| `POST /auth/logout` | Session, CSRF token | `204`; hủy session ở server và xóa cookie | `401`; `403` |

Yêu cầu mật khẩu, khóa sau 5 lần sai/15 phút, rate limit theo IP, CSRF, cookie và session theo F5-01–F5-06. Token refresh có thời hạn tối đa và vòng đời khóa được chốt ở TASK-013/TASK-019.

### 2. Ghép đôi thiết bị — `/enroll`

| Method / path | Yêu cầu | Thành công | Lỗi chính |
| --- | --- | --- | --- |
| `POST /enroll/codes` | Parent session + CSRF; child/profile đích | `201`; mã ngẫu nhiên 8 ký tự, hết hạn sau 10 phút | `401`, `403`, `429` |
| `POST /enroll` | `code`, `device_fingerprint` tối thiểu (nền tảng/phiên bản agent, không serial hoặc định danh quảng cáo) | `201`; `device_id`, child association và cặp token | `400` sai định dạng; `404` mã không tồn tại; `410` mã hết hạn/đã dùng; `409` mã đã tiêu thụ |

Mã dùng một lần và chỉ lưu hash ở server. Mọi ghép đôi được audit; agent xác minh chứng chỉ máy chủ.

### 2.1 Nhịp tim — `/heartbeat`

Agent gửi `POST /heartbeat` bằng access token thiết bị mỗi 60 giây. Request gồm `agent_status` (`running` hoặc `degraded`), `quota_used_seconds` (số nguyên không âm) và `policy_version` (số nguyên không âm). `device_id` được lấy từ token, không nhận ID thiết bị do client tự khai.

Response trả `device_id`, `child_id`, thời điểm nhận, version agent báo, version policy mới nhất trên server, cờ `policy_update_available` và tối đa 50 lệnh `pending`/`received` chưa hết hạn của đúng thiết bị. Heartbeat không đổi trạng thái lệnh; TASK-038 bổ sung ACK qua WebSocket/HTTP. Heartbeat chỉ lưu trạng thái/quota mới nhất cho mỗi thiết bị, không tạo lịch sử heartbeat vô hạn. Token thiếu/sai/hết hạn hoặc thiết bị bị thu hồi trả `401`; dữ liệu request sai schema trả `422`.

### 3. Chính sách — `/policy`

| Method / path | Yêu cầu | Thành công | Lỗi chính |
| --- | --- | --- | --- |
| `GET /policy` | Agent access token; `known_version` tùy chọn | `200` policy mới; `304` nếu đã có version hiện tại | `401` token; `404` chưa có policy hợp lệ; `409` client báo version cao hơn server; `503` cấu hình/toàn vẹn policy không khả dụng |

Response gồm `policy_id`, `child_id`, `device_id`, `policy_version`, `issued_at`, `expires_at`, payload và envelope toàn vẹn (`key_id`, `algorithm`, `signature` dạng base64). TASK-035 chọn chữ ký Ed25519: agent xác minh bằng public key được ghim theo key ID; chữ ký ràng buộc nội dung và metadata/version. Agent chỉ áp dụng sau khi xác minh chữ ký, TLS pin, đúng device/child, thời hạn và version mới hơn. Không trả dữ liệu ngoài policy của trẻ gắn với thiết bị.

### 4. Sự kiện — `/events`

`POST /events` nhận `{ "events": [...] }` cùng `Idempotency-Key` ở header và bearer access token thiết bị. TASK-040 prototype cho phép 1–100 event mỗi batch. Mỗi event đúng bảy trường nguồn: `ts`, `device_id`, `child_id`, `type`, `subject`, `duration_sec`, `policy_id`. `type` chỉ thuộc allow-list F3-01; `subject` chỉ tên ứng dụng hoặc miền cấp hai. Không nhận/lưu URL đầy đủ, tiêu đề cửa sổ, nội dung, phím gõ hay ảnh màn hình.

Response `202`: `{ "accepted": n, "duplicates": n, "rejected": [] }`. Prototype hiện xác thực nguyên batch trước khi ghi; schema sai trả `422` và không ghi một phần. Idempotency key được hash và scope theo device; cùng key/cùng digest trả duplicate ACK, cùng key/nội dung khác trả `409`. Client chỉ xóa batch cục bộ sau ACK đủ số lượng. Kiểm tra token-device-child ownership; không cho client ghi event cho trẻ/thiết bị khác. Subject được mã hóa trước khi lưu.

### 5. Lệnh — `/commands`

| Method / path | Mục đích | Response / quy tắc |
| --- | --- | --- |
| `GET /commands` | Agent lấy lệnh chờ khi heartbeat hoặc reconnect | Chưa triển khai; hợp đồng dự kiến `200` với `command_id`, `type`, `issued_at`, `expires_at`, `payload`; lệnh hết hạn không được thực thi |
| `WS /commands/ws` (WSS khi triển khai qua mạng) | Kênh nhận lệnh khẩn | Prototype TASK-038: bearer trong handshake, phân quyền theo device/child, poll queue 0,5 giây; agent gửi ACK `received` rồi `applied`/`failed`; lệnh chưa hoàn tất được phát lại sau reconnect |
| `POST /commands/{command_id}/ack` | Xác nhận kết quả thực thi/fallback | Prototype TASK-038 trả `204`; idempotent với cùng trạng thái, chỉ thiết bị đích được ACK |

Lệnh hợp lệ ban đầu: `lock`, `unlock`, `add_time_15m`. Prototype chỉ phát payload rỗng; không cho shell/code tùy ý. Mục tiêu độ trễ lệnh khẩn dưới 5 giây; hàng đợi lưu bền để agent nhận lại khi socket rớt. Verifier TASK-038 đo trong ASGI harness cùng tiến trình, không phải mạng WSS và chưa thực thi hành động Windows.

### 6. Báo cáo — `/reports`

`GET /reports/children/{child_id}/summary?from=...&to=...` trả số liệu tổng thời lượng theo ngày/tuần, top ứng dụng, top miền, số lần chặn và các yêu cầu của trẻ. Parent chỉ xem trẻ thuộc sở hữu; child-view chỉ xem báo cáo của chính mình. Không coi `domain_query` là thời lượng duyệt web nếu không có dữ liệu đo hợp lệ.

Response có `period`, `totals`, `top_apps`, `top_domains`, `blocked_count`, `requests`; tất cả subject đã được thu gọn đúng chính sách riêng tư. Giới hạn khoảng truy vấn, tối đa 10 top items và phân trang các danh sách dài.

### 7. Kiểm toán — `/audit`

`GET /audit?child_id=...&cursor=...&limit=...` trả trang sự kiện kiểm toán đã phân quyền: actor, timestamp, IP, object, giá trị cũ/mới đã che bí mật. Chỉ parent sở hữu hoặc admin được phân quyền xem. `limit` có trần; cursor opaque; không bao giờ trả password/token/secret.

## Mã lỗi tối thiểu

| HTTP | Mã | Ý nghĩa / xử lý |
| --- | --- | --- |
| 400 | `invalid_request` | JSON/field sai; không thử lại nếu chưa sửa |
| 401 | `unauthorized` | Thiếu/hết hạn/thu hồi token; refresh hoặc ghép đôi lại |
| 403 | `forbidden` | Sai vai trò, CSRF hoặc không sở hữu đối tượng |
| 404 | `not_found` | Đối tượng không tồn tại hoặc không được phép lộ ra |
| 409 | `version_conflict` / `already_consumed` | Đồng bộ version hoặc mã ghép đôi đã dùng |
| 410 | `expired` | Mã/lệnh/tài nguyên đã hết hạn |
| 422 | `validation_error` | Field sai schema/allow-list |
| 429 | `rate_limited` | Giới hạn tốc độ; kèm `Retry-After` |
| 5xx | `server_error` | Không gửi dữ liệu dở; retry backoff với idempotency key |

## Vòng đời kết nối

1. **Đăng nhập parent:** `/auth/login` tạo session; CSRF token áp dụng cho mọi thao tác ghi.
2. **Ghép đôi:** dashboard tạo mã; agent gửi mã + fingerprint tối thiểu; mã chỉ dùng một lần; server trả device identity và token.
3. **Kết nối thường trực:** agent mở WSS khi có hỗ trợ và gửi heartbeat HTTPS mỗi 60 giây gồm trạng thái, quota đã dùng và `policy_version`; response có version hiện tại và lệnh chờ.
4. **Đồng bộ policy:** heartbeat báo version server mới hơn thì GET `/policy?known_version=...`; agent xác minh TLS pin + chữ ký Ed25519 + device/child + hạn dùng/version, lưu nguyên tử vào kho cục bộ rồi mới dùng policy mới. Lỗi mạng/kiểm tra giữ policy đã xác minh gần nhất.
5. **Lệnh khẩn:** WSS đẩy lock/unlock/+15 phút; agent ack; nếu rớt socket thì nhận lệnh chưa hết hạn qua GET `/commands` khi reconnect.
6. **Ngoại tuyến:** tiếp tục policy cache và queue event cục bộ; áp dụng quyết định 7 ngày từ TASK-003. TASK-039 lưu lần xác minh server gần nhất, tiếp tục timer; TASK-041 giữ quy tắc bình thường trước N và chỉ xuất ngoại lệ an toàn sau N. Không mất queue khi process restart.
7. **Khôi phục mạng:** xác thực lại; tải policy mới trước, hoặc làm mới mốc xác minh nếu server trả 304; gửi event batch idempotent; ack/loại bản trùng; cập nhật cursor/version.
8. **Thu hồi/gỡ:** server thu hồi refresh/access credentials và đánh dấu device revoked; thiết bị bị từ chối ở mọi endpoint. Gỡ offline giữ lệnh xóa chờ, không cho dữ liệu đã xóa quay lại.

## Điểm cần chốt ở các task liên quan

- Xoay Ed25519 signing key và phân phối public key tin cậy: cần chốt trước khi triển khai môi trường phát hành; thuật toán đã chọn tại TASK-035.
- Thời hạn refresh token, rate limit và pagination ceilings: TASK-013/TASK-019.
- Idempotency key và xử lý retry: TASK-040.
- Hạn dữ liệu, quyền audit và báo cáo: TASK-069/TASK-071/TASK-073.

## Rà soát TASK-006

Đặc tả bao phủ `/auth`, `/enroll`, `/policy`, `/events`, `/commands`, `/reports`, `/audit`; mỗi nhóm có request/response, phân quyền và lỗi. Đã mô tả vòng đời ghép đôi, heartbeat, đổi policy, WSS, ngoại tuyến và kết nối lại. Tính đến 2026-12-05, health, pairing/enrollment, heartbeat, tải policy, kênh lệnh/ACK và nhận event batch chống trùng đã có prototype; các route khác vẫn là đặc tả hoặc chờ task tương ứng.

