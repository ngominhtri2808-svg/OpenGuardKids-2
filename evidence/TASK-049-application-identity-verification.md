# Biên bản xác minh TASK-049 — Nhận diện ứng dụng

- Trạng thái: Verifier tổng hợp PASS ngày 2026-12-05; bài lab dùng bản sao Notepad thật còn chờ.
- Người kiểm tra: Chủ dự án.
- Môi trường mục tiêu: Windows PowerShell, virtualenv tại `G:\open`.
- Phạm vi verifier: nhận diện theo SHA-256, đổi tên file, tên trùng/hash khác và allow/block metadata.

## Lệnh

```powershell
Set-Location G:\open
.\.venv\Scripts\python.exe .\scripts\verify_task049_application_identity.py
```

Chạy bằng PowerShell thường, không cần quyền Administrator. Verifier tạo file giả trong thư mục tạm, không chạy ứng dụng và tự dọn thư mục.

## Kết quả mong đợi

- `Executable copy renamed from notepad.exe to game.exe keeps its hash identity: PASS`
- `Matching application hash returns its configured block action: PASS`
- `Unknown executable content is not mistaken for a known app: PASS`
- `Matching process name with different SHA-256 is rejected as unknown: PASS`
- `TASK-049 application identity verification: PASS`

## Kết quả thực tế

Chủ dự án chạy verifier ngày 2026-12-05 trong Windows PowerShell tại `G:\open`. Toàn bộ kiểm tra PASS:

```text
Executable copy renamed from notepad.exe to game.exe keeps its hash identity: PASS
Matching application hash returns its configured block action: PASS
Unknown executable content is not mistaken for a known app: PASS
Matching process name with different SHA-256 is rejected as unknown: PASS
TASK-049 application identity verification: PASS (synthetic files; no real app launched)
```

## Bài lab theo checklist còn chờ

Checklist yêu cầu sao chép `notepad.exe` trong môi trường lab, đổi tên bản sao thành `game.exe`, rồi xác nhận nhận diện theo hash vẫn đúng. Chưa chạy phép thử này; không đổi tên hay chạy file hệ thống gốc. Verifier giả lập không thay thế bằng chứng lab cho tiêu chí đó.

