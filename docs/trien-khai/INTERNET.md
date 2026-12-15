# Máy chủ trên Internet

> **Chưa nghiệm thu.** Chế độ chạy thật đã qua kiểm thử tự động trên Windows. Chưa chạy trên VPS Linux, sau Nginx thật hay với chứng chỉ công khai. Chỉ dùng cho thử kín cho tới khi hoàn tất mục "Còn thiếu" bên dưới. Không dùng cho máy ảo; máy ảo vẫn theo [MAY_AO.md](MAY_AO.md).

Nginx nhận HTTPS từ Internet rồi chuyển vào máy chủ OpenGuard đang nghe ở `127.0.0.1:8000`. Cổng 8000 không mở ra ngoài.

Thay `kids.example.com` bằng tên miền của bạn. Các lệnh dưới chạy trên VPS Linux x64 có Python 3.14, Nginx và certbot.

## 1. Cài mã nguồn và tạo khóa (một lần)

```bash
sudo useradd --system --home-dir /var/lib/openguard --shell /usr/sbin/nologin openguard
sudo install -d -o openguard -g openguard -m 700 /var/lib/openguard
# Chép mã nguồn vào /opt/openguard, không kèm data/, .local-certs/, dist/ và .venv/
cd /opt/openguard
sudo python3.14 -m venv .venv
sudo .venv/bin/pip install --only-binary=:all: --no-deps -r requirements-server.txt
sudo -u openguard .venv/bin/python scripts/run_production.py init --state-dir /var/lib/openguard
```

`/var/lib/openguard` chứa khóa và cơ sở dữ liệu. **Chép ngay `server-keys.json` và `policy-trust.json` ra một nơi riêng tư ngoài VPS** (làm một lần). Mất `server-keys.json` thì không đọc lại được dữ liệu lẫn bản sao lưu, và mọi máy phải ghép lại. Lệnh `init` không ghi đè khóa đã có.

## 2. Chứng chỉ

Trỏ tên miền về VPS, mở cổng 80 và 443, rồi:

```bash
sudo certbot certonly --nginx -d kids.example.com --reuse-key \
  --deploy-hook 'install -o openguard -g openguard -m 644 /etc/letsencrypt/live/kids.example.com/fullchain.pem /var/lib/openguard/server-cert.pem && systemctl reload nginx'
```

- `--reuse-key` là **bắt buộc**. Agent ghi nhớ khóa của máy chủ; đổi khóa thì mọi máy mất kết nối và phải ghép lại.
- Sao lưu cả `/etc/letsencrypt`, vì khóa riêng của chứng chỉ nằm ở đó.
- Lệnh chỉ chép phần công khai cho OpenGuard để trang cài đặt hiện đúng mã chứng chỉ.

## 3. Nginx

```nginx
server {
    listen 443 ssl;
    server_name kids.example.com;
    ssl_certificate     /etc/letsencrypt/live/kids.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/kids.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    access_log off;            # không lưu địa chỉ IP của gia đình
    client_max_body_size 1m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location = /commands/ws {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 1h;
    }
}
```

Thiếu `X-Forwarded-Proto` hoặc sai `Host` thì máy chủ trả lỗi 400 cho mọi trang trừ `/health`.

## 4. Tự chạy cùng máy chủ

`/etc/systemd/system/openguard.service`:

```ini
[Unit]
Description=OpenGuard Kids
After=network-online.target

[Service]
User=openguard
WorkingDirectory=/opt/openguard
EnvironmentFile=/etc/openguard-mail.env
ExecStart=/opt/openguard/.venv/bin/python scripts/run_production.py run --state-dir /var/lib/openguard --public-origin https://kids.example.com --certificate /var/lib/openguard/server-cert.pem
Restart=on-failure
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=/var/lib/openguard
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
```

`/etc/openguard-mail.env` (chủ sở hữu root, quyền 600) chứa `OGK_SMTP_HOST`, `OGK_SMTP_PORT`, `OGK_SMTP_FROM`, `OGK_SMTP_USERNAME`, `OGK_SMTP_PASSWORD`. Xem [README](../../README.md). Địa chỉ trong thư tự lấy theo `--public-origin`. Chưa cấu hình thư thì máy chủ từ chối đăng ký mới.

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now openguard
curl https://kids.example.com/health
```

Chỉ chạy **một** tiến trình máy chủ, vì giới hạn truy cập và kênh lệnh nằm trong bộ nhớ.

## 5. Mời phụ huynh

Mặc định chỉ người có lời mời mới tạo được tài khoản. Mỗi lệnh tạo một liên kết dùng một lần, hạn 7 ngày (đổi bằng `--days`, tối đa 30):

```bash
cd /opt/openguard
sudo -u openguard .venv/bin/python scripts/run_production.py invite --state-dir /var/lib/openguard --public-origin https://kids.example.com
```

Gửi liên kết riêng cho đúng một người. Máy chủ chỉ lưu mã băm nên không xem lại được. Thêm `--cancel-all` để hủy mọi lời mời chưa dùng. Người được mời vẫn phải xác minh email. Muốn mở cho mọi người thì thêm `--open-sign-up` vào lệnh `run`.

## 6. Bộ cài cho máy của con

Build trên Windows bằng `scripts\build-installer.ps1` (xem [BUILD_GUIDE](BUILD_GUIDE.md)), rồi chép EXE lên VPS:

```bash
sudo install -d -o openguard -g openguard -m 700 /var/lib/openguard/installer
sudo install -o openguard -g openguard -m 600 OpenGuardKids-Agent-Lab-x64-Setup.exe /var/lib/openguard/installer/
sha256sum /var/lib/openguard/installer/*.exe    # phải khớp SHA256SUMS.txt
```

Trang `/install` phát tệp này với tên `OpenGuardKids-Setup.exe`, kèm chứng chỉ và khóa công khai của chính sách. Thay tệp thì trang dùng bản mới ngay. Chưa có tệp thì trang báo chưa sẵn sàng. Máy chủ không chạy nếu đó là bộ cài Hyper-V.

Gói tải về kèm chứng chỉ gốc công khai lấy từ gói `ca-certificates` của VPS, vì Windows mới cài có thể chưa có sẵn. Nhờ vậy agent vẫn kết nối khi lần gia hạn dùng chứng chỉ trung gian khác.

## 7. Sao lưu và khôi phục

Khi đang chạy, máy chủ tự lưu một bản mỗi 24 giờ vào `/var/lib/openguard/backups` và giữ 14 bản mới nhất. Bản sao lưu được mã hóa; không có `server-keys.json` thì không mở được. Sao lưu lỗi sẽ có dòng `WARNING: the backup failed` trong `journalctl -u openguard`.

**Bản sao lưu nằm cùng VPS sẽ mất theo VPS.** Hãy chép thư mục `backups` sang máy khác mỗi ngày. Để khóa và bản sao lưu ở hai nơi khác nhau.

```bash
P="sudo -u openguard .venv/bin/python scripts/run_production.py"
$P backup  --state-dir /var/lib/openguard                          # lưu ngay một bản
$P restore --state-dir /var/lib/openguard --backup TỆP --check     # thử tệp, không đổi gì

sudo systemctl stop openguard
$P restore --state-dir /var/lib/openguard --backup TỆP
sudo systemctl start openguard
```

Sang VPS mới: làm lại mục 1 nhưng **không chạy `init`**, mà chép hai tệp khóa vào `/var/lib/openguard` (chủ sở hữu `openguard`, quyền 600) rồi chạy `restore`. Cũng cần chép lại `/etc/letsencrypt` để giữ khóa chứng chỉ.

Sau khi khôi phục:

- Phụ huynh đăng nhập lại; lời mời và mã ghép cũ bị hủy.
- Máy đã ghép trước lúc sao lưu tự nối lại, trừ máy đã ngắt kết nối quá 30 ngày. Máy ghép sau lúc sao lưu phải ghép lại.
- Nếu máy nào đã liên lạc với máy chủ trong lúc dữ liệu bị mất và bị từ chối, máy đó cũng phải ghép lại. Vì vậy đừng chạy máy chủ với cơ sở dữ liệu trống trước khi khôi phục.
- **Dữ liệu, tài khoản hoặc máy đã xóa sau lúc sao lưu sẽ xuất hiện lại.** Phải xóa lại.
- Cơ sở dữ liệu trước đó được giữ thành tệp `.before-restore-…`. Xóa tệp này khi không cần nữa.

## Khác gì bản lab

| | Lab | Chạy thật |
| --- | --- | --- |
| Lệnh chạy | `run_vm_acceptance_backend.py` | `run_production.py` |
| Khóa | DPAPI, gắn với tài khoản Windows | File quyền 600 trong thư mục trạng thái |
| `/docs`, `/openapi.json` | Có | Tắt |
| HTTP thường | Cho phép trên chính máy đó | Từ chối |
| Đăng ký khi chưa có thư | Cho phép | Từ chối |
| Đăng ký | Ai cũng được | Cần lời mời |
| Sao lưu | Tự làm | Mỗi ngày, có mã hóa |

## 8. Cập nhật phiên bản

Cập nhật và khởi động lại **máy chủ trước**, rồi mới phát bộ cài mới. Agent mới gửi thêm trạng thái lọc web; máy chủ cũ từ chối trường này và máy con sẽ không đồng bộ được. Agent cũ vẫn chạy với máy chủ mới.

## Còn thiếu trước khi mở cho người dùng

- Tự chép bản sao lưu ra ngoài VPS và thử khôi phục trên VPS thật.
- Cài sạch bộ cài x64 trên máy ảo, rồi trên máy thật. EXE chưa có chữ ký số nên Windows sẽ cảnh báo.
- Thử lọc web trên máy thật có DNS IPv6, và chính sách DNS bảo mật trong từng trình duyệt.
- Thử agent trên Windows mới cài với chứng chỉ công khai.
- Kiểm tra bảo mật độc lập và rà soát pháp lý về dữ liệu trẻ em.

Kiểm thử: `python scripts/verify_production_mode.py`, `verify_server_backup.py`, `verify_signup_invites.py`, `verify_internet_installer.py`.
