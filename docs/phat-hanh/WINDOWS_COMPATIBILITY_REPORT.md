# Tương thích Windows x64

Ngày 13/12/2026. Mức hiện tại là **Alpha có bộ cài độc lập**. Windows 11 VM đã xác nhận các chức năng của bộ cài lab trước. Bản x64 mới có [ma trận riêng](WINDOWS_TEST_MATRIX.md).

| Môi trường | Mục tiêu và bằng chứng |
| --- | --- |
| Windows 10 22H2 x64, build 19045 | Có chốt build trong bộ cài. NOT RUN cài và thực thi trên Windows 10. Phiên bản này hết phục vụ chuẩn ngày 14/10/2025. [Microsoft Lifecycle](https://learn.microsoft.com/en-us/lifecycle/faq/windows) |
| Windows 11 x64 | 24H2 theo edition còn hỗ trợ, 25H2 và các bản x64 còn hỗ trợ. PASS trên VM với bản lab trước. [Windows 11 release information](https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information) |
| Intel/AMD, UAC, Defender, Firewall, SmartScreen | PASS nhận dạng PE AMD64. Bộ cài và gỡ dùng quyền quản trị, tray chạy quyền thường. NOT RUN trên CPU vật lý và với các cơ chế bảo mật cho EXE mới. |

| Nhóm API do dự án gọi | Sàn có ý nghĩa với dự án |
| --- | --- |
| SCM, registry, NTFS ACL, DPAPI | Các API này có trong Windows desktop 10/11. [Service functions](https://learn.microsoft.com/en-us/windows/win32/services/service-functions) · [CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) |
| WTS, phiên, tiến trình và token | WTSQuerySessionInformation có từ Vista. App Controller giới hạn theo phiên console và SID của trẻ. [WTS](https://learn.microsoft.com/en-us/windows/win32/termserv/wtsquerysessioninformationa) · [Quyền tiến trình](https://learn.microsoft.com/en-us/windows/win32/procthread/process-security-and-access-rights) |
| Win32 Shell, icon khay, AUMID, idle và DPI | GetLastInputInfo có từ Windows 2000. SetProcessDpiAwareness có từ Windows 8.1. [Idle](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getlastinputinfo) · [DPI](https://learn.microsoft.com/en-us/windows/win32/api/shellscalingapi/nf-shellscalingapi-setprocessdpiawareness) |
| IP Helper và cấu hình DNS | SetInterfaceDnsSettings yêu cầu Windows 10 build 19041. [Microsoft Win32](https://learn.microsoft.com/en-us/windows/win32/api/netioapi/nf-netioapi-setinterfacednssettings) |
| PowerShell Desktop, Scheduled Tasks và .NET Framework | Bộ cài dùng PowerShell 5.1 và .NET Framework của Windows. Python, Tcl/Tk, VC runtime và module native của agent đi cùng payload. [PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/scripting/windows-powershell/whats-new/what-s-new-in-windows-powershell-51) · [.NET Framework](https://learn.microsoft.com/en-us/dotnet/framework/install/on-windows-and-server) |

Phụ thuộc native bắc cầu được kiểm bằng nạp runtime. Tương thích DPI 125–200%, nhiều phiên và từng bản Windows cần xác nhận riêng.
