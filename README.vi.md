<p align="center">
  <img src="frontend/public/assets/brand/symbol-dark-2048.png" alt="AuraMeme" width="100" />
</p>
<h1 align="center">AuraMeme</h1>
<p align="center"><em>Meme. Connect. Elevate.</em></p>
<p align="center">Nền tảng mạng xã hội mã nguồn mở kết hợp văn hóa meme, cộng đồng và phát triển bản sắc cá nhân.</p>
<p align="center">
  <a href="https://github.com/lebaokhang123/aura_meme/actions"><img src="https://img.shields.io/github/actions/workflow/status/lebaokhang123/aura_meme/ci.yml?branch=main&amp;style=flat-square&amp;label=CI" alt="CI" /></a>
  <a href="https://github.com/lebaokhang123/aura_meme/releases"><img src="https://img.shields.io/github/v/release/lebaokhang123/aura_meme?style=flat-square&amp;color=8b5cf6" alt="Release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-8b5cf6?style=flat-square" alt="MIT License" /></a>
</p>
<p align="center"><a href="README.md">English</a> · <strong>Tiếng Việt</strong></p>
<p align="center"><img src="docs/showcase/hero.webp" alt="AuraMeme product showcase — Home, Vault, Explore and mobile profile" width="100%" /></p>

---

## Giới thiệu

**AuraMeme** kết hợp mạng xã hội, văn hóa meme và hệ thống phát triển bản sắc cá nhân. Khám phá nội dung, kết nối cộng đồng và cá nhân hóa hồ sơ thông qua Bá Khí và Bảo Khố.

| Mạng xã hội & cộng đồng | Bá Khí & tiến trình |
| --- | --- |
| Trang chủ, Khám phá, tìm kiếm và lưu bài | Điểm danh, EXP và 100 cấp độ |
| Đăng bài, bình luận đối đáp và Meme Reaction | 10 cảnh giới và phẩm cấp vật phẩm D–S |
| Hồ sơ, theo dõi và thông báo | Bảo Khố, kho đồ và cá nhân hóa hồ sơ |
| Bảo mật tài khoản và quản trị kiểm duyệt | Aura Plus và Aura Prime (thanh toán sandbox) |

### Công nghệ

<p>
  <img src="https://img.shields.io/badge/React-20232A?style=flat-square&amp;logo=react" alt="React" />
  <img src="https://img.shields.io/badge/Vite-20232A?style=flat-square&amp;logo=vite" alt="Vite" />
  <img src="https://img.shields.io/badge/FastAPI-20232A?style=flat-square&amp;logo=fastapi" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-20232A?style=flat-square&amp;logo=postgresql" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/SQLAlchemy-20232A?style=flat-square&amp;logo=sqlalchemy" alt="SQLAlchemy" />
  <img src="https://img.shields.io/badge/Alembic-20232A?style=flat-square&amp;logo=alembic" alt="Alembic" />
  <img src="https://img.shields.io/badge/Pytest-20232A?style=flat-square&amp;logo=pytest" alt="Pytest" />
  <img src="https://img.shields.io/badge/Playwright-20232A?style=flat-square&amp;logo=playwright" alt="Playwright" />
  <img src="https://img.shields.io/badge/GitHub%20Actions-20232A?style=flat-square&amp;logo=githubactions" alt="GitHub%20Actions" />
</p>

Frontend React + Vite, REST API FastAPI và cơ sở dữ liệu PostgreSQL. Hệ thống sử dụng xác thực phiên, bảo vệ CSRF, phân quyền theo vai trò và kiểm thử hồi quy tự động.

[Kiến trúc](docs/architecture/04-architecture-decisions.md) · [Cơ sở dữ liệu](docs/design/03-database-design.md) · [API](docs/api/05-api-design.md) · [OpenAPI](docs/api/05-openapi.yaml)

## Thành viên thực hiện

| Thành viên | Vai trò |
| --- | --- |
| [Lê Bảo Khang](https://github.com/lebaokhang123) | Trưởng nhóm / Phát triển hệ thống |
| [Phan Trung Kiên](https://github.com/phTrKi3n) | Thành viên / Phát triển hệ thống |

## Phiên bản và triển khai

[**Live Demo**](https://aurameme-showcase-v110.eastasia.cloudapp.azure.com) · Chạy theo nhu cầu. Website có thể offline khi VM đã deallocate. [Hướng dẫn vận hành Azure](docs/docker-azure.md)

v1.1.0 bổ sung Docker Compose và môi trường nghiệm thu HTTPS cô lập. Website hỗ trợ chạy local hoặc Homelab riêng. Xem [ghi chú phiên bản, kiến trúc và cách khôi phục](docs/releases/v1.1.0.md) và [các phiên bản đã phát hành trên GitHub](https://github.com/lebaokhang123/aura_meme/releases).

## Cài đặt và khởi chạy

Để chạy stack cục bộ cô lập qua Docker Desktop hoặc Docker Engine, xem [hướng dẫn Docker Compose](docs/docker-local.md).
Xem [hướng dẫn production readiness](docs/docker-production.md) để cấu hình HTTPS, role database riêng và runtime secret.

### Chạy trực tiếp để phát triển

**Yêu cầu:** Node.js 22.12+ · Python 3.12+ · PostgreSQL 15+. Các lệnh bên dưới sử dụng Windows PowerShell và PostgreSQL local.

### 1. Tải mã nguồn

```powershell
git clone https://github.com/lebaokhang123/aura_meme.git
cd aura_meme
```

Hoặc giải nén bản mã nguồn đã phát hành tại [Releases](https://github.com/lebaokhang123/aura_meme/releases). Bản archive không chứa launcher phát triển; hướng dẫn thủ công dưới đây không phụ thuộc chúng.

### 2. Chuẩn bị PostgreSQL

Tạo cơ sở dữ liệu local tên `aurameme_qa` và một tài khoản PostgreSQL riêng có mật khẩu, có quyền tạo đối tượng trong schema public. Dùng database mới, không dùng database demo hoặc production đang tồn tại.

### 3. Cài đặt và chạy backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps

$env:DATABASE_URL = "postgresql+psycopg://YOUR_USER:YOUR_PASSWORD@127.0.0.1:5432/aurameme_qa"
$env:AUTH_SIGNING_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
$env:AUTH_ENVIRONMENT = "development"
$env:AUTH_ALLOWED_ORIGINS = '["http://127.0.0.1:5173","http://localhost:5173"]'
$env:EMAIL_MODE = "disabled"
$env:EMAIL_VERIFICATION_REQUIRED = "false"

.\.venv\Scripts\alembic.exe -x target=qa upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Thay thông tin kết nối database và URL-encode ký tự đặc biệt. Cấu hình này chỉ dành cho phát triển local. Bảo mật thông tin bí mật; tham khảo [`backend/.env.example`](backend/.env.example). Runtime này cần chỉ định rõ target `qa`.

### 4. Khởi chạy frontend

Mở một cửa sổ PowerShell thứ hai tại thư mục gốc dự án:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Mở [http://127.0.0.1:5173](http://127.0.0.1:5173). Kiểm tra backend: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

> [!NOTE]
> Database mới chưa có catalog demo riêng, bài đăng, danh mục hay tài khoản quản trị. Có thể xem giao diện khách và đăng ký/đăng nhập local; Aura và Bảo Khố đầy đủ cần cấu hình chính sách và catalog đã được duyệt. Trang Xếp hạng hiện vẫn là giao diện placeholder của MVP. Google Login, SMTP và tích hợp thanh toán ngoài cần cấu hình riêng.

### Kiểm thử

Trong `frontend/`, chạy `npm run build` và `node --test tests/*.test.mjs`. Trong `backend/`, dùng môi trường ảo và chạy `pytest -m "not integration" -q`. Kiểm thử tích hợp database cần database test cô lập, tuyệt đối không trỏ tới demo hoặc production.

## Lời cảm ơn và giấy phép

Xin chân thành cảm ơn Quý Thầy Cô, các cố vấn kỹ thuật, bạn bè và mọi người đã đóng góp ý kiến trong quá trình phát triển. AuraMeme khởi đầu từ đồ án Lập trình Web và hướng đến phát triển cùng cộng đồng mã nguồn mở.

Mã nguồn do dự án có quyền cấp phép được phát hành theo [MIT License](LICENSE). Media, thương hiệu và tài nguyên bên thứ ba có phạm vi quyền sử dụng riêng, không mặc nhiên thuộc MIT. Xem [nguồn tài nguyên](frontend/ASSET_SOURCES.md) và [thông báo bên thứ ba](frontend/public/third-party-notices.txt).

<p align="center"><sub>Copyright (c) 2026 lebaokhang123</sub></p>
