# TASK-004 — Bằng chứng môi trường phát triển

- Ngày: 02/12/2026
- Nguồn: Checklist_OpenGuard_Kids.md, yêu cầu A01.
- Interpreter: CPython 3.14.10, `win-amd64`.
- Virtualenv: `.venv` trong thư mục dự án.
- Hệ điều hành đã xác nhận: Microsoft Windows 11 Pro, version 10.0.26200, build 26200.

## Thư viện trong virtualenv

| Thành phần | Phiên bản | Kết quả |
| --- | --- | --- |
| FastAPI | 0.165.0 | Cài và import được |
| Uvicorn | 0.55.0 | Cài và import được; API đã khởi động |
| SQLite (thư viện chuẩn Python) | SQLite 3.50.4 | Có sẵn trong CPython 3.14.10 |
| SQLAlchemy | 2.1.9 | Cài và import được |
| passlib | 1.9.5 | Cài và import được |
| pywin32 | 312 | Cài; `win32api` import được |
| psutil | 7.2.2 | Cài và import được |

## Kết quả kiểm tra

Lệnh tái lập: `.\\.venv\\Scripts\\python.exe .\\scripts\\check_environment.py`. Kết quả trên máy hiện tại: `Environment check: PASS`; Python 3.11+, SQLite và toàn bộ thư viện trong bảng đều đạt.

- API khởi động trên Windows 11 và `GET /health` trả HTTP 200; xem `step-01-api-health.md`.
- Các thư viện cần cho bước đầu import được trong `.venv`.
- Ngày 08/12/2026, chủ dự án đã kiểm `scripts/check_environment.py` trong VM Windows 11 build 26300, Python 3.14.10: `Environment check: PASS`. Theo điều chỉnh phạm vi bản cá nhân trong `decisions/TASK-001-scope.md`, TASK-004 được đóng cho Windows 11. Windows 10 x64 chưa được kiểm tra và không được tuyên bố là tương thích.
- Phiên bản thư viện được ghi tại thời điểm cài. Khi tái lập môi trường, dùng `python -m pip freeze` để tạo lockfile có phiên bản chính xác.


