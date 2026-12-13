# Thư mục scripts

Các file được giữ phẳng vì bộ cài, bài kiểm thử và tài liệu gọi chúng theo đường dẫn này.

| Việc cần làm | File |
| --- | --- |
| Chạy máy chủ lab | `lab_backend_autostart.ps1` (tự chạy khi đăng nhập), `run_vm_acceptance_backend.py`, `start_lab_backend.ps1`, `run_https.py` |
| Mở trang phụ huynh trên điện thoại cùng mạng nhà | `lab_phone_access.py` (cầu nối tạm, tự tắt sau 60 phút) |
| Tạo khoá và chứng chỉ | `initialize_*.ps1`, `create_task078_lab_certificate.py`, `export_policy_trust.py`, `certificate_pin.py` |
| Đóng gói bộ cài | `build_agent_package.py`, `AgentSetup.cs`, `AgentSetup.manifest` |
| Build, xác minh và ký bản x64 | `build-release.ps1`, `build-installer.ps1`, `test-release.ps1`, `sign-release.ps1`, `test-regression.ps1`, `agent-runtime.lock` |
| Cài và gỡ trên máy trẻ | `install_agent.ps1`, `setup_questions.ps1`, `provision_task030_acl.ps1`, `uninstall_agent.ps1`, `check_environment.py`, `check_prepared_upgrade.py` |
| Chép gói vào máy ảo | `stage_agent_in_lab.ps1` |
| Hỗ trợ thử nghiệm lab | `lab_*.py`, `lab_dns.ps1`, `prepare_*.py`, `inspect_*.py`, `queue_*.py`, `wait_*.py`, `task045_preflight.pyw`, `build_task047_050_lab_apps.ps1` |
| Tạo danh mục phân loại | `import_task052_catalog.py`, `build_task053_default_policy.py` |
| Kiểm thử | `verify_*.py`; số TASK nằm trong tên file |
