# Chạy AuraMeme bằng Docker Compose trên máy local

Cần Docker Engine với Linux containers, Docker Compose v2 và BuildKit. Các lệnh bên dưới chạy từ thư mục gốc của repository.

## Khởi động

1. Sao chép `.env.example` sang `.env`. Nếu đã có `.env` cho project này, giữ cấu hình hiện có.
2. Điền ba giá trị ngẫu nhiên độc lập, mỗi giá trị là 32 byte ở dạng 64 ký tự hex chữ thường. Chạy lệnh sau ba lần để sinh giá trị, rồi dán trực tiếp vào file trên máy.

   ```powershell
   $bytes = New-Object byte[] 32
   $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
   try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
   [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
   ```

3. Kiểm tra cấu hình, build image và đợi các service sẵn sàng.

   ```powershell
   docker compose config --quiet
   docker compose up -d --build --wait
   docker compose ps -a
   docker compose logs migrate
   ```

4. Mở [AuraMeme trên cổng 18080](http://127.0.0.1:18080). Nếu cổng đã được dùng, đặt `AURAMEME_HTTP_PORT` trong `.env` rồi mở URL tương ứng trên `127.0.0.1`. Giữ hostname này để origin khớp kiểm tra xác thực của backend.

## Kiến trúc và trạng thái dữ liệu

- Nginx chạy non-root, phục vụ bundle React/Vite, trả trang SPA cho route phía client và chuyển tiếp `/api` cùng `/health` đến FastAPI trên cùng origin. Nginx là service duy nhất publish cổng, giới hạn ở loopback.
- Backend chạy FastAPI/Uvicorn bằng UID 10001. PostgreSQL 17 dùng network nội bộ, với tài khoản ứng dụng riêng cho `aurameme_qa`. Ba named volume thuộc project `aurameme-d02-local` chứa PostgreSQL, media và catalog.
- Khi volume PostgreSQL mới khởi tạo, entrypoint chạy SQL tạo tài khoản ứng dụng. Sau khi database healthy, job `migrate` chạy `alembic -x target=qa upgrade head` với safeguard hiện có. Backend đợi job thoát mã 0, rồi frontend đợi healthcheck backend. Mỗi lần cập nhật schema cần kiểm tra bản sao lưu QA và log migration trước khi dùng stack.
- Stack bắt đầu với schema riêng. Tài khoản Owner, demo catalog private và volume ở project khác không được nhập. HTTP này dành cho local, email bị tắt và dịch vụ thanh toán/OAuth cần cấu hình riêng.
- `.env` được Git ignore và nằm ngoài build context. Người có quyền truy cập Docker daemon có thể đọc biến môi trường runtime. Dùng `docker compose config --quiet` khi chia sẻ kết quả xác minh cấu hình. Giữ các giá trị trong `.env` khi dùng lại volume. Thay biến mật khẩu không cập nhật credential đã lưu trong PostgreSQL.

## Vận hành

```powershell
docker compose ps -a
curl.exe -fsS http://127.0.0.1:18080/health
docker compose logs --tail 50 backend frontend
docker compose restart
docker compose stop
```

`docker compose up -d --wait` khởi động lại stack đã dừng. `docker compose down` gỡ container và network của project, mặc định giữ named volume. Lưu cả dữ liệu logic PostgreSQL lẫn các volume media/catalog nếu cần chuyển môi trường hoặc khôi phục. Trước khi duyệt triển khai staging, cấu hình TLS, secret, backup và quy trình rollback riêng.

Tài liệu tham chiếu gồm [thứ tự khởi động Compose](https://docs.docker.com/compose/how-tos/startup-order/) và [PostgreSQL Official Image](https://hub.docker.com/_/postgres).
