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

## Bài lab theo checklist

Ngày 2026-12-06, Codex chạy `scripts/verify_task049_real_notepad_lab.py` trên Windows với Python trong virtualenv. Script sao chép `%WINDIR%\System32\notepad.exe` thật vào thư mục tạm dưới tên `game.exe`, so sánh SHA-256 với file gốc, gọi bộ nhận diện với rule `notepad.exe`, rồi dọn bản sao. Không chạy hoặc đổi tên file gốc.

```text
Real Notepad copy renamed to game.exe retains its SHA-256 identity: PASS
TASK-049 Windows copy verification: PASS (original unchanged; copy removed)
```

Kết luận: TASK-049 Done theo tiêu chí nhận diện bản sao đổi tên. Bài này không chứng minh bộ lọc hoặc kết thúc tiến trình Windows.

