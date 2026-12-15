# TASK-001 — Biên bản phạm vi

- Ngày: 02/12/2026
- Trạng thái: Đã chốt cho bản học cá nhân theo mô hình dự án 3 vai trò.
- Căn cứ: Checklist_OpenGuard_Kids.md, P01, trang 1.

## Đồ án chính thức theo nguồn

Windows 10/11 x64; nhóm 3 sinh viên; kế hoạch 7 tuần; bàn giao sản phẩm, báo cáo và vấn đáp cá nhân. Công nghệ dự kiến: Python 3.11+, FastAPI, SQLite, SQLAlchemy, Uvicorn, pywin32 và psutil. Nội dung này vẫn là mục tiêu chính thức theo checklist nguồn; việc một người tự học trước không thay đổi yêu cầu nhóm.

## Giai đoạn tự học hiện tại

- Người thực hiện: một mình, theo yêu cầu của người dùng, để hiểu kiến trúc và luồng trước khi làm cùng nhóm/bàn giao chính thức.
- Môi trường hiện có: Windows x64 với CPython 3.14.10 (`win-amd64`); môi trường ảo dự án `.venv`.
- Phạm vi bước đầu: API cục bộ FastAPI, chỉ lắng nghe trên `127.0.0.1`; endpoint `GET /health`.
- Không coi bản học này là nghiệm thu tương thích Windows 10 và Windows 11; chưa phải sản phẩm hoàn chỉnh.
- Đầu ra: mã nguồn, README, quyết định và bằng chứng trong thư mục dự án.

## Phân vai mô phỏng

Theo xác nhận của người dùng ngày 02/12/2026, giữ mô hình 3 người để học quy trình dự án. Người dùng tự thực hiện vai trò M1 (máy chủ/API/dữ liệu/bảo mật), M2 (agent Windows/thời gian/lọc) và M3 (giao diện/kiểm thử/bằng chứng/báo cáo), đồng thời là người quyết định cuối cùng. Đây là phân vai mô phỏng; không ghi nhận hai thành viên thật khác.

## Kết quả rà soát

Người dùng đã xác nhận giữ dự án ở quy mô 3 người và là người quyết định cuối cùng, đồng thời tự thực hiện ba vai trò mô phỏng để học. Phạm vi nền tảng, thời lượng và bàn giao theo nguồn được giữ nguyên. TASK-001 hoàn thành cho kế hoạch học hiện tại; nếu sau này có nhóm thật, thay vai trò M1/M2/M3 bằng phân công thực tế mà không cần đổi phạm vi.

## Điều chỉnh phạm vi bản cá nhân ngày 08/12/2026

Chủ dự án quyết định nghiệm thu và hoàn thiện **bản cá nhân trên Windows 11 x64**. Windows 10 được loại khỏi phạm vi hoàn thành hiện tại, không còn là điều kiện Done của TASK-004 hoặc TASK-078. Các dòng “Windows 10/11” ở phần trích yêu cầu nguồn vẫn được giữ để đối chiếu; bản cá nhân không được mô tả là đã chứng minh tương thích Windows 10. Nếu dùng kết quả cho đồ án theo nguyên văn nguồn, cần bổ sung lượt Windows 10 và ghi thành một đợt nghiệm thu riêng.

## Điều chỉnh tên gọi ngày 16/12/2026

Chủ dự án quyết định OpenGuard Kids không còn được gọi là "bản học cá nhân". Tài liệu đang dùng gọi là "bản hiện tại". Các biên bản lập trước ngày này giữ nguyên câu chữ lúc ký. Phạm vi nghiệm thu không đổi: Windows 11 x64, chưa có bằng chứng tương thích Windows 10.
