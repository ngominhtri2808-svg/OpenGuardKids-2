# Biên bản TASK-080 — Ngân sách nhóm ứng dụng

- Trạng thái: In Progress — verifier nhóm/retention/deletion PASS; portal reload và phụ thuộc còn chờ.
- Ngày triển khai: 2026-12-06 (Asia/Saigon)
- Người triển khai: Codex; người nghiệm thu cuối: Chủ dự án.

## Thay đổi

- Trang `/parent/children/{child_id}/applications` có hạn mức theo ngày: Học tập (mặc định không giới hạn) và Trò chơi (mặc định 45 phút), cùng dropdown gán nhóm cho mỗi app rule.
- Policy schema giữ lại group IDs/hạn mức dưới `application_policy`; invalid minute values, extra fields, group IDs lạ và app policy sai bị từ chối.
- Local SQLite lưu hai bộ đếm theo ngày và group riêng. Allowed app có assignment được đếm; blocked/unknown/ungrouped bị loại.
- Group counter được đưa vào retention 90 ngày và xóa child TASK-072; `PRIVACY.md` đã cập nhật để mô tả các trường này.
- Policy lab in cấu hình nhóm khi nhận policy mới. Đây là counter/evaluator logic; chưa nối với sampler tiến trình Windows để tự đo ứng dụng active hoặc thực thi khóa.

## Xác minh còn chờ

Chủ dự án chạy các verifier ngày 2026-12-06 trong PowerShell tại `G:\open`; tất cả PASS:

```text
Group assignments and budgets survive application-policy serialization: PASS
Study and games accrue into separate daily counters: PASS
Game limit boundary at 45 minutes does not affect study usage: PASS
Blocked, unknown, and ungrouped applications are excluded: PASS
Both group counters persist across reopen and remain scoped by day: PASS
Negative, oversized, non-integer, and unknown budget fields are rejected: PASS
TASK-080 group-budget verification: PASS (temporary database removed; synthetic app IDs only)

Server-side before/after 90-day cleanup, foreign-key ordering, and retained current data: PASS
Local outbox/quota/cache cleanup preserves recent rows and the clock high-water mark: PASS
TASK-071 synthetic retention verification: PASS (temporary databases removed)

Server erases one child's data immediately and blocks normal device access; other child remains: PASS
Agent cache erase is scoped to the target child and preserves another child's cache: PASS
Reconnect wipe acknowledgement finalizes deletion without restoring old events: PASS
TASK-072 synthetic verification: PASS (temporary databases removed)
```

Chạy từ PowerShell tài khoản phát triển:

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task080_application_group_budgets.py
.\.venv\Scripts\python.exe .\scripts\verify_task071_retention.py
.\.venv\Scripts\python.exe .\scripts\verify_task072_child_data_deletion.py
```

Còn chờ mở portal trang **Ứng dụng**, gán một app thử vào Học tập và một app thử vào Trò chơi, lưu rồi tải lại để xác nhận group assignment và hai hạn mức còn nguyên trong policy version mới. Không dùng file/app gia đình thật. TASK-045, TASK-049 và TASK-077 cũng còn In Progress trong checklist.

## Phụ thuộc chưa nghiệm thu

TASK-049 đã Done ngày 2026-12-06 sau bài lab bản sao Notepad thật. Chủ dự án đã duyệt runbook D1 tạm và phạm vi TASK-048 mô phỏng. TASK-045 live-hour Windows và biên bản TASK-077 còn chờ. TASK-080 không được đánh dấu Done trước khi checklist xác nhận các phụ thuộc này.

## Kết luận nghiệm thu ngày 2026-12-06

**Nghiệm thu một phần; chưa chấp nhận Done.** Chủ dự án đã gửi kết quả PASS cho verifier TASK-080, TASK-071 và TASK-072. API loopback trả health `ok`; tiến trình policy lab agent hiện không chạy. Chưa có xác nhận portal lưu group assignment/ngân sách qua tải lại, và chưa có log agent nhận policy nhóm trong lượt lab hiện tại. TASK-049 đã Done; TASK-045 và TASK-077 còn In Progress trong checklist. Cần hoàn thành các bằng chứng còn thiếu rồi mới nghiệm thu Done.

Không yêu cầu gửi pairing code vào chat. Khi cần khởi chạy agent lại, chủ dự án phải tự chấp thuận ghép đôi trên portal và nhập mã dùng một lần trực tiếp vào prompt ẩn PowerShell; agent giữ credential trong RAM và cần để cửa sổ chạy mở.

## Portal lưu và tải lại ngày 11/12/2026 — PASS

`scripts/verify_task080_portal_reload.py` gọi đúng handler PUT/GET trang **Ứng dụng** với SQLite tạm, phiên phụ huynh tổng hợp và app ID tổng hợp (`study-lab`, `game-lab`, `other-lab`). Kết quả trên Windows 11, Python 3.14.10:

```text
Application groups and budgets saved as policy version 1: PASS
Reload shows both group assignments, the ungrouped rule and both budgets: PASS
Groups and budgets carried into policy version 2 after a quota edit: PASS
Unlimited study and 45-minute game budget survive reload: PASS
TASK-080 portal reload verification: PASS (temporary database removed; synthetic app IDs only)
```

Hồi quy cùng lượt PASS: TASK-080 nhóm, TASK-071, TASK-072, TASK-069. Ngân sách nhóm trên VM đã có lượt thực thi `game-lab`/`study-lab` theo nhóm tại TASK-050. Điều kiện còn lại duy nhất: TASK-077 được chủ dự án ký.

## Kết luận ngày 11/12/2026

**Done.** Verifier nhóm, portal reload, TASK-045, TASK-049 và TASK-077 đều đạt. TASK-077 được chủ dự án ký ngày 11/12/2026.
