# TASK-084 — Phiếu chạy độc lập và biên bản

> Bộ cài đóng gói lại tối 12/12/2026. Bản cùng mã đã nâng cấp và chạy trên VM ([kết quả](assignment-gaps-20261212.md)); bộ cài sạch đã được người phát triển cài thử trên VM ngày 13/12/2026 (PASS). TASK-084 vẫn cần một người độc lập chạy.

Người chạy **không phải** người đã phát triển hay nghiệm thu các TASK trước. Mục tiêu: chỉ dựa vào tài liệu này, [hướng dẫn bàn giao](TASK-084-handoff.md) và [README](../README.md#cài-và-chạy-bản-tích-hợp-trong-lab) để cài sạch, dùng và gỡ OpenGuard Kids trên VM lab, rồi ghi lại chỗ nào làm được, chỗ nào khó hiểu.

Phạm vi an toàn: chỉ thao tác trong VM `OpenGuardKids-Lab`. Không đổi DNS, đồng hồ hay Defender của máy host. Chỉ dùng dữ liệu tổng hợp. Không chụp màn hình có mật khẩu, PIN, mã ghép đôi hoặc token; không ghi các giá trị đó vào biên bản.

## Thông số cố định của lượt lab

| Mục | Giá trị |
| --- | --- |
| Bộ cài sạch | `dist/OpenGuardKids-Agent-Lab-Setup.exe`, SHA-256 `25ED1481E3F3CD45A1BEBFBDE63CC57E054AEB44CAA88D32B2159498D94022BD` (bản 2026-12-12: có Khoá ngay, tên thiết bị, lịch tuần mẫu, Tray xuống dòng, mã thoát, báo cáo tên miền, lọc theo nhóm, cửa sổ giải thích khi chặn; từ 13/12: câu hỏi cài đặt tiếng Việt) |
| Backend | `https://172.30.80.1:18444/` (lượt `vm-acceptance-20261211-002500`) |
| Mã ghim chứng chỉ (SHA-256 chứng chỉ công khai) | `5117054f6151c389c94ca6b48e40121f463c6a6567e155fa4f6d84b23a17f21d` |
| Tệp công khai cần chép vào VM | `.local-certs/vm-acceptance-20261211-002500/policy-trust.json`, `.local-certs/vm-acceptance-20261211-002500/server-cert.pem` |
| Tài khoản Windows chuẩn của trẻ | `OpenGuardLab` |
| Python trong VM | `C:\Program Files\Python314\python.exe` |
| IPv4 DNS của VM trước khi cài | Ghi lại để so sau khi gỡ; không cần nhập vào bộ cài, vì Default Switch có thể đổi địa chỉ sau khi khởi động lại host; ngày 12/12 là `172.19.96.1` (lệnh `Get-DnsClientServerAddress -AddressFamily IPv4`) |

## Các bước

### A. Chuẩn bị (host, PowerShell Administrator)

1. Kiểm backend: `Invoke-WebRequest https://172.30.80.1:18444/health` phải HTTP 200 (nếu lỗi chứng chỉ, mở bằng trình duyệt rồi chấp nhận chứng chỉ lab). Nếu backend không chạy, khởi động bằng lệnh cuối của khối lệnh đầu [LAB_WINDOWS_VM.md](../LAB_WINDOWS_VM.md) (`run_vm_acceptance_backend.py --profile vm-acceptance-20261211-002500 --listen-address 172.30.80.1 --port 18444`) dưới cùng tài khoản Windows giữ khóa DPAPI.
2. Tạo checkpoint: `Checkpoint-VM -Name OpenGuardKids-Lab -SnapshotName 'Before TASK-084 independent run'`.
3. Kiểm mã băm: `Get-FileHash dist\OpenGuardKids-Agent-Lab-Setup.exe` phải khớp bảng trên.
4. Chép vào VM:
   ```powershell
   $p = 'vm-acceptance-20261211-002500'
   Copy-VMFile -Name OpenGuardKids-Lab -SourcePath "G:\open\dist\OpenGuardKids-Agent-Lab-Setup.exe" -DestinationPath 'C:\Users\Public\Documents\TASK-084\OpenGuardKids-Agent-Lab-Setup.exe' -FileSource Host -CreateFullPath -Force
   foreach ($f in 'policy-trust.json','server-cert.pem') { Copy-VMFile -Name OpenGuardKids-Lab -SourcePath "G:\open\.local-certs\$p\$f" -DestinationPath "C:\Users\Public\Documents\TASK-084\$f" -FileSource Host -CreateFullPath -Force }
   foreach ($f in 'game-lab.exe','study-lab.exe') { Copy-VMFile -Name OpenGuardKids-Lab -SourcePath "G:\open\dist\task047-050-lab-apps\$f" -DestinationPath "C:\Users\Public\Documents\TASK-084\$f" -FileSource Host -CreateFullPath -Force }
   ```

### B. Đưa VM về trạng thái chưa cài (trong VM, PowerShell Administrator)

VM đang có bản cài đã ghép đôi. Bộ cài sạch từ chối chạy khi còn ghép đôi, nên gỡ và cất kho dữ liệu cũ (checkpoint ở bước A2 giữ lại trạng thái gốc):

```powershell
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object CommandLine -like '*tray_agent.py*' | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Stop-Service OpenGuardKidsLearningService
& "$env:ProgramFiles\OpenGuardKids\uninstall_agent.ps1"
Set-Location C:\
$old = "OpenGuardKids-before-$(Get-Date -Format yyyyMMdd-HHmm)"
Rename-Item C:\ProgramData\OpenGuardKids $old
Rename-Item "$env:ProgramFiles\OpenGuardKids" $old
```

### C. Tài khoản phụ huynh và mã ghép đôi (trình duyệt trên host)

5. Mở `https://172.30.80.1:18444/auth/register`, tạo tài khoản thử riêng (ví dụ `parent.handoff@example.test`) với mật khẩu tự chọn ≥ 10 ký tự; bật TOTP nếu trang yêu cầu.
6. Tạo hồ sơ trẻ tổng hợp (ví dụ “Be thu ban giao”), đặt quota ngày, xác nhận đồng ý ghép đôi và tạo mã ghép đôi (hết hạn sau 10 phút — tạo ngay trước bước 7).

   Làm phần này trước khi tạo mã ghép đôi. Hai ứng dụng thử phải được khai báo thì bước 15 và 17 mới có tác dụng. Vào **Danh sách ứng dụng** của hồ sơ này, bấm **Thêm luật** hai lần rồi **Lưu danh sách**. Ở ô **Chọn file** lấy file trong `G:\open\dist\task047-050-lab-apps`; trang tự tính dấu vân tay, so với bảng:

   | ID ứng dụng | Tên file tiến trình | Hành động | Nhóm tính giờ | Dấu vân tay |
   | --- | --- | --- | --- | --- |
   | `game-lab` | `game-lab.exe` | Cho phép | Trò chơi | `5bf4ea99c3decc4bd8f0604cfdac584e1528b6060c532290a7d4490c934e0515` |
   | `study-lab` | `study-lab.exe` | Cho phép | Học tập | `f9fecbf763c05f5700208c3ec55b9967c1e43b5e8efca4ba7a3d3b9272ea929a` |

### D. Cài sạch (trong VM, tài khoản quản trị)

Làm như phụ huynh: trên host, ở thẻ của trẻ bấm **Cài lên máy của …** và giữ trang đó mở. Trong VM, mở `https://172.30.80.1:18444/install`, tải `OpenGuardKids-Setup.zip`, bấm chuột phải chọn **Extract All**. Nếu trang báo chưa sẵn sàng hoặc không mở được, ghi lại trong biên bản rồi dùng bản đã chép ở bước A4.

7. Chạy `OpenGuardKids-Agent-Lab-Setup.exe` trong thư mục vừa giải nén (hoặc `C:\Users\Public\Documents\TASK-084\`) và trả lời các câu hỏi. Nhập sai thì bộ cài báo lý do và hỏi lại; chưa có gì thay đổi trước câu “Bắt đầu cài?”.
   - Tài khoản của trẻ: `OpenGuardLab`.
   - Python, `policy-trust.json`, `server-cert.pem`: tự tìm (hai file sau nằm cạnh bộ cài).
   - Mã chứng chỉ: so từng nhóm ký tự với trang **Cài lên máy của …** (phải trùng bảng thông số ở trên), giống hệt thì gõ `c`.
   - Địa chỉ máy chủ: `https://172.30.80.1:18444`.
   - DNS: nhấn Enter để tự động. Sau đó gõ `c` để bắt đầu cài.
   - Mã ghép đôi (không hiện khi gõ). Mã sai hoặc hết hạn thì tạo mã mới và nhập lại ngay.

   Ghi exit code/thông báo cuối.
8. Khởi động lại VM rồi đăng nhập `OpenGuardLab`: Tray và service tự chạy. Nếu muốn dùng ngay mà không khởi động lại, ở phiên `OpenGuardLab` mở Tray: `& "$env:ProgramFiles\OpenGuardKids\.venv\Scripts\pythonw.exe" "$env:ProgramFiles\OpenGuardKids\app\tray_agent.py"`. Trong PowerShell Administrator: `Start-Service OpenGuardKidsLearningService`. Sau các lần khởi động lại, Tray và service phải tự chạy, không cần quyền quản trị.

### E. Dùng thử (đối chiếu Tray và dashboard)

9. Dashboard hiện thiết bị vừa ghép, heartbeat và policy version; Tray hiện thời gian còn lại khớp quota.
10. Đổi quota trên dashboard → Tray cập nhật trong ≤ 60 giây.
11. Tray **Xin thêm 15 phút** → duyệt trên dashboard → thời gian còn lại tăng 15 phút.
12. Tray gửi miền `review.example` ở ô báo chặn nhầm → dashboard thấy báo cáo, duyệt hoặc từ chối → Tray hiện phản hồi.
13. Trang **Nhiệm vụ và thưởng giờ**: tạo nhiệm vụ 5 phút → Tray **Con đã làm xong nhiệm vụ** → duyệt → Tray báo “Phụ huynh đã duyệt … Đã cộng 5 phút thưởng.”, thời gian tăng đúng một lần.
14. DNS: `Resolve-DnsName blocked-demo.example -Server 127.0.0.1` chỉ bị chặn nếu phụ huynh đã thêm miền này vào danh sách chặn; `Resolve-DnsName www.google.com -Server 127.0.0.1` trả CNAME `forcesafesearch.google.com`. Khi Tray đang đếm giờ, chạy `Resolve-DnsName example.com -Server 127.0.0.1`, chờ khoảng 1 phút → trang **Top tên miền** có `example.com`.

15. **Khoá ngay**: trên thẻ của trẻ ở dashboard bấm **Khoá ngay** → trong ≤ 5 giây trạng thái đổi thành “máy của trẻ đã áp dụng”, Tray hiện “Bố mẹ đã khoá trò chơi. Ứng dụng học tập vẫn dùng được.” (đủ chữ, không bị cắt). Mở `game-lab.exe` bị đóng kèm thông báo; `study-lab.exe` vẫn chạy (cả hai ở `C:\Users\Public\Documents\TASK-084`, đã chép ở bước 4 và khai báo ở bước 6). `Restart-Service OpenGuardKidsLearningService` rồi mở lại `game-lab.exe` → vẫn bị chặn. Bấm **Mở khoá** → `game-lab.exe` chạy lại được.
16. **Đặt tên thiết bị**: đổi tên máy trên thẻ của trẻ (ví dụ “Máy học của bé”) → tên mới hiện ở dashboard và trang thiết bị.
17. **Lịch tuần mẫu**: trang lịch chọn mẫu **Sau giờ học** rồi lưu → policy version tăng, Tray nhận bản mới trong ≤ 90 giây; ngoài khung giờ cho phép trò chơi bị chặn. Chọn lại lịch cũ và lưu trước khi qua bước tiếp.

### F. Gỡ và khôi phục

18. Thoát Tray; `& "$env:ProgramFiles\OpenGuardKids\uninstall_agent.ps1"` trong PowerShell Administrator. Kiểm `Get-Service OpenGuardKidsLearningService` báo không tồn tại và DNS adapter đã trở về giá trị ghi trước khi cài.
19. (Host) Trả VM về trạng thái trước lượt chạy: `Restore-VMSnapshot -VMName OpenGuardKids-Lab -Name 'Before TASK-084 independent run' -Confirm:$false`, rồi `Start-VM OpenGuardKids-Lab` nếu cần.

## Biên bản (người chạy điền)

| Mục | Giá trị |
| --- | --- |
| Người chạy (tên/vai trò) | |
| Ngày, giờ bắt đầu – kết thúc | |
| Máy host, VM, bản Windows trong VM (`winver`) | |
| SHA-256 bộ cài đã kiểm | |

| Bước | Kết quả (PASS / FAIL / NOT RUN) | Mốc giờ, ghi chú, chỗ khó hiểu |
| --- | --- | --- |
| A1–A4 chuẩn bị | | |
| B đưa VM về chưa cài | | |
| 5–6 tài khoản, hồ sơ, mã | | |
| 7 tải từ trang `/install`, cài sạch | | |
| 8 Tray + service | | |
| 9 dashboard khớp Tray | | |
| 10 đổi quota | | |
| 11 xin thêm 15 phút | | |
| 12 báo chặn nhầm | | |
| 13 thưởng giờ | | |
| 14 DNS/SafeSearch | | |
| 15 Khoá ngay / Mở khoá | | |
| 16 đặt tên thiết bị | | |
| 17 lịch tuần mẫu | | |
| 18 gỡ | | |
| 19 khôi phục VM | | |

Nhận xét về tài liệu (bước nào thiếu, sai, khó làm theo):

Xác nhận của chủ dự án (ngày, kết luận bàn giao):
