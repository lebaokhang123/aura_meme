# Production readiness cho AuraMeme

Dùng file `compose.production.yaml` riêng. Profile mặc định D02 vẫn chạy cục bộ như trước. Cấu hình production mặc định chỉ publish HTTPS loopback. Đưa dịch vụ ra Internet, cấp chứng chỉ công khai, mở firewall và giám sát thuộc bước triển khai riêng.

## Tài nguyên cần chuẩn bị

- PostgreSQL 17 trên network Docker nội bộ riêng, không publish cổng database. Tạo database trống `aurameme_prod`. Dùng owner `aurameme_migrator` và runtime role `aurameme_app`. Cả hai role phải là non-superuser và không có CREATEDB, CREATEROLE, REPLICATION hay BYPASSRLS. Chỉ migrator được CREATE trên schema public. App cần CONNECT, USAGE trên schema và các quyền đọc/ghi nghiệp vụ.
- Thu hồi quyền database/schema của PUBLIC theo chính sách quản trị. Từ phiên DBA, cấp mặc định quyền DML trên bảng mới do migrator tạo bằng `ALTER DEFAULT PRIVILEGES FOR ROLE aurameme_migrator IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO aurameme_app;`. Sau migration, thu hồi INSERT/UPDATE/DELETE của app trên `alembic_version`. App chỉ cần SELECT cho readiness. Database này có backup PostgreSQL riêng và quy trình restore đã thử trước khi dùng dữ liệu thật.
- Sao chép `.env.production.example` thành `.env.production` cho path và origin HTTPS chính xác. URL tài khoản và xác thực origin lấy từ `AURAMEME_PUBLIC_ORIGIN`. Nếu dùng cổng HTTPS không chuẩn, ghi cổng đó trong origin. Đặt DNS hostname đúng chứng chỉ và giữ cùng origin qua proxy.
- Tạo thư mục secret bên ngoài checkout trên filesystem Linux, restrict thư mục host và giữ file private mode 0400. Compose file secrets dùng bind mount và giữ UID host. Các file `database_url`, `migration_db_url`, `auth_signing_key` phải đọc được bởi UID 10001. `tls_key` phải đọc được bởi UID 101. Chứng chỉ public `tls_certificate` phải đọc được bởi Nginx. Dùng UID được ánh xạ tương ứng nếu daemon có user namespace.
- DSN runtime và migration dùng `postgresql+psycopg://`, database `aurameme_prod` và role tương ứng. Sinh signing key bằng `openssl rand -hex 32`. Mount mỗi credential chỉ vào service cần đọc. Dùng TLS xác thực với PostgreSQL qua mạng ngoài network riêng, cấu hình `sslmode=verify-full` và CA phù hợp. Email mặc định disabled và tích hợp ngoài yêu cầu cấu hình riêng. Giữ nội dung secrets ngoài Git, log, image và biến môi trường shell.

## Khởi chạy và bootstrap

```bash
dc() { docker compose -f compose.production.yaml --env-file .env.production "$@"; }
dc config --quiet
dc build backend frontend
dc run --rm migrate
dc up -d --wait
dc ps -a
```

Migration chạy thủ công trên service maintenance sau khi kiểm backup. Guard yêu cầu runtime production, `-x target=production -x confirm=aurameme_prod`, database/schema/role đúng và credential mount riêng. Cho phép `current` và `upgrade head`. Khôi phục từ backup theo runbook khi cần rollback schema. Startup app không tự chạy DDL.

Bootstrap một lần trong terminal quản trị tương tác sau migration:

```bash
dc exec backend python -m app.bootstrap_admin
```

Nhập username, email, tên và mật khẩu founder. CLI xác nhận đúng database/cụm xác nhận trước khi ghi, chỉ tạo founder theo chính sách founder hiện có, hash mật khẩu và ghi audit. CLI từ chối lần sau khi founder hoặc ADMIN đã tồn tại. Dữ liệu demo và catalog private cần một quy trình nhập được cấp quyền riêng.

## Kiểm vận hành

- `/health` kiểm process. `/ready` kiểm kết nối database production, schema public, quyền role và revision Alembic hiện tại. Readiness trả 503 khi database lỗi hoặc schema chưa sẵn sàng.
- Nginx giữ HTTPS và chỉ chuyển địa chỉ client do chính proxy thấy. Backend chỉ nhận forwarded headers từ IP cố định `172.29.17.2` của Nginx trong network edge. Kiểm subnet này chưa bị dùng trước khi triển khai. Giữ cổng backend riêng, HTTPS và đúng Host, origin và cookie Secure. Access log request target tắt để tránh ghi token xác minh trong URL.
- FastAPI chạy một Uvicorn worker/container. Rate limiter, pre-session và presence đang dùng bộ nhớ của một process. Sau restart, trình duyệt có thể cần lấy pre-session mới. Giữ phiên bản một replica cho đến khi thay state dùng chung có kiểm thử.
- Production Nginx phục vụ các stylesheet Tailwind build-time theo cấu hình Stitch gốc và asset tĩnh trong image. Google Fonts vẫn tải stylesheet/font ngoài khi trình duyệt truy cập.
- Volume media/catalog riêng bền qua restart. Sao lưu và thử recovery PostgreSQL, media và catalog cùng mốc. `dc stop` theo thời gian graceful của Compose. Khi lỗi, kiểm health và log đã lọc, giữ volume và bản backup, khởi động lại image đã xác nhận tương thích schema.

[Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) · [Tailwind v3 build-time](https://v3.tailwindcss.com/docs/installation)
