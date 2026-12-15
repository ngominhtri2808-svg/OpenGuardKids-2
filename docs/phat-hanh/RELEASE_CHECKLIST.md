# Checklist phát hành x64

- [x] Tạo EXE, ZIP và runtime x64 có CPython cùng Tcl/Tk.
- [x] Kiểm PE, nạp runtime và đối chiếu payload trích từ EXE với ZIP.
- [x] Tạo SHA-256, quy trình build, ký và test.
- [x] Thêm workflow GitHub Actions. Chưa có lượt chạy trên GitHub.
- [ ] Xác nhận EXE cài, ghép, reboot, cập nhật, rollback và gỡ trên VM sạch. Ghi lượt độc lập vào TASK-084.
- [ ] Chạy ma trận Windows 10/11 x64, Intel/AMD, DPI, quyền và nhiều phiên.
- [ ] Xác minh xác thực hai đầu IPC, quyền tối thiểu của service và hành vi Defender/Firewall/SmartScreen.
- [ ] Ký Authenticode, xác minh publisher, timestamp và SHA-256 sau ký.
- [ ] Chạy số đo hiệu năng, sleep/hibernate, ổn định và mất kết nối.
- [ ] Xác minh backend production với cấu hình triển khai được duyệt.

Trạng thái **Alpha**. Xem [KNOWN_ISSUES](KNOWN_ISSUES.md).
