# Bằng chứng bước 01 — API health

- Ngày: 02/12/2026
- Môi trường: Windows, CPython 3.14.10 x64 (`win-amd64`)
- Phiên bản dự án: OpenGuard Kids learning prototype 0.1.0
- Lệnh chạy: `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- Yêu cầu: `GET http://127.0.0.1:8000/health`
- Kết quả: HTTP 200
- Nội dung trả về: `{"status":"ok","service":"openguard-kids-api","time_utc":"2026-12-02T14:58:55.367892+00:00"}`
- Phạm vi chứng minh: API khởi động được và endpoint health phản hồi trên máy hiện tại. Chưa chứng minh tương thích cả Windows 10 và Windows 11.
