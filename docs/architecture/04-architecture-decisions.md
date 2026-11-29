# AuraMeme — System Architecture & Architecture Decision Records (ADRs)

**Baseline:** MVP v1.0.0 (`chore/official-release-v1`) · **Phân biệt rõ ràng:** Kiến trúc **As-Built** (đã triển khai tại MVP) và Hạ tầng **To-Be** (**`PLANNED / NOT DEPLOYED`** cho giai đoạn DevOps tiếp theo).

**Sơ đồ đính kèm:**
- Logical & Component Architecture (As-Built): [`04-system-architecture-00 - Logical Architecture.svg`](./04-system-architecture-00%20-%20Logical%20Architecture.svg) · [PNG](./04-system-architecture-00%20-%20Logical%20Architecture.drawio.png) · [PDF](./04-system-architecture-00%20-%20Logical%20Architecture.pdf)
- Local Runtime & Environments (As-Built): [`04-system-architecture-01 - Local Environments.svg`](./04-system-architecture-01%20-%20Local%20Environments.svg) · [PNG](./04-system-architecture-01%20-%20Local%20Environments.drawio.png) · [PDF](./04-system-architecture-01%20-%20Local%20Environments.pdf)
- To-Be Container & Hosting Architecture (**PLANNED / NOT DEPLOYED**): [`04-system-architecture-02 - AWS V1 Deployment.svg`](./04-system-architecture-02%20-%20AWS%20V1%20Deployment.svg) · [PNG](./04-system-architecture-02%20-%20AWS%20V1%20Deployment.drawio.png) · [PDF](./04-system-architecture-02%20-%20AWS%20V1%20Deployment.pdf)
- CI/CD & Delivery Operations: [`04-system-architecture-03 - Delivery and Operations.svg`](./04-system-architecture-03%20-%20Delivery%20and%20Operations.svg) · [PNG](./04-system-architecture-03%20-%20Delivery%20and%20Operations.drawio.png) · [PDF](./04-system-architecture-03%20-%20Delivery%20and%20Operations.pdf)

---

## 1. As-Built Architecture (Thực tế đã triển khai tại MVP v1.0.0)

```text
Browser (React 19 + Vite 7, JavaScript/JSX)
   │  HTTP + Cookie (am_session, HttpOnly, SameSite=Lax) + X-CSRF-Token
   ▼  Vite Dev Proxy (/api -> FastAPI)
FastAPI Modular Monolith (backend/app/main.py — 93 paths, 114 ops)
   ├── Auth & RBAC (Argon2id, Opaque Session, CSRF, Google GIS, SMTP)
   ├── Blog, Media & Social (Posts, Categories, Comments/Reply, Reactions, Follow)
   ├── Notifications (Personal Inbox, Moderation, System Announcements)
   ├── Aura & Vault V1 (Check-in 07:00 VN, CSPRNG Loot, Inventory, Equipment)
   ├── Premium Sandbox (PayPal Sandbox, VNPay Sandbox, ReportLab/Pillow PDF)
   └── Admin & Audit (2-Admin Invariant, Audit Logs, Contact Inbox)
   │                                  │
   │ SQLAlchemy 2.x + Alembic (0021)  │ Local Filesystem (Outside Webroot)
   ▼                                  ▼
PostgreSQL 17 (37 ORM tables)     Private Media Storage & Vault Assets
```

### 1.1 Các thành phần As-Built đã kiểm chứng
1. **Frontend (`frontend/`):** React 19 + Vite 7 viết bằng JavaScript/JSX; hỗ trợ song ngữ VI/EN, Dark/Light mode, Responsive; giao tiếp backend qua `/api/v1/*` dùng `credentials: 'include'` và CSRF token.
2. **Backend (`backend/app/`):** FastAPI modular monolith chạy trên Uvicorn; tách miền nghiệp vụ theo module (`auth.py`, `blog.py`, `comments.py`, `media.py`, `notifications.py`, `aura*.py`, `vault*.py`, `premium.py`, `admin_*.py`) trong một process.
3. **Database (`backend/alembic/`):** Một cơ sở dữ liệu PostgreSQL 17 duy nhất quản lý qua 21 revision Alembic (`0001` → `0021_comment_replies`); gồm 37 bảng ORM nghiệp vụ, `alembic_version`, và 6 PL/pgSQL trigger functions bảo vệ ledger/odds/equipment.
4. **Media & Assets:** Ảnh bài viết upload qua `POST /api/v1/media` (kiểm tra magic bytes, giới hạn 5 MiB, 12M px/frame, GIF 60 frames), lưu bytes ngoài webroot và phân phát qua `GET /api/v1/media/{id}` sau khi kiểm tra quyền hiển thị. Asset Bảo Khố được bảo vệ bởi `app/catalog_rights.py` (fail-closed).
5. **External Integrations (Sandbox / Dev):**
   - **Google Identity Services:** Xác thực ID Token JWT qua Google Tokeninfo API.
   - **SMTP Email Service:** Gửi email xác minh tài khoản, đặt lại mật khẩu và biên lai PDF.
   - **Payment Sandbox:** PayPal Sandbox (OAuth2 + Orders capture) & VNPay Sandbox / Simulated Card; **không** thu tiền thật.
6. **CI Pipeline (`.github/workflows/ci.yml`):** Tự động chạy trên PR/push vào `main`/`dev` với 3 job: `Backend non-DB (Windows)`, `Frontend build and unit`, và `Frontend browser regression` (Playwright Chromium).

---

## 2. To-Be Infrastructure (`PLANNED / NOT DEPLOYED`)

> **Trạng thái:** **PLANNED / NOT DEPLOYED.** Workspace hiện tại **chưa** có `Dockerfile`, `docker-compose.yml`, Reverse Proxy, hay hạ tầng Cloud/Hosting đang chạy. Không tuyên bố bất kỳ nhà cung cấp cloud nào (AWS, GCP, Render, Vercel...) đã triển khai hoặc đã chốt.

| Hạng mục To-Be | Thiết kế mục tiêu (Giai đoạn DevOps tiếp theo) | Trạng thái |
|---|---|---|
| **Containerization** | Đóng gói `frontend` (static build) và `backend` (FastAPI/Uvicorn) bằng `Dockerfile` và `docker-compose.yml` cho local/staging. | **PLANNED / NOT DEPLOYED** |
| **Container Registry** | Đẩy image có version tag từ CI lên Container Registry. | **PLANNED / NOT DEPLOYED** |
| **Reverse Proxy & HTTPS** | Reverse Proxy (ví dụ Nginx/Caddy) phục vụ static frontend, chuyển `/api` vào backend, cấp TLS/HTTPS và header bảo mật (`Secure` cookie). | **PLANNED / NOT DEPLOYED** |
| **Hosting & Cloud** | Triển khai lên môi trường hosting phù hợp (chưa chốt nhà cung cấp thay Owner). | **PLANNED / NOT DEPLOYED** |
| **DB & Media Persistence** | Persistent volume cho PostgreSQL, chiến lược backup định kỳ (`pg_dump`/snapshot) và lưu trữ media bền vững (volume hoặc object storage). | **PLANNED / NOT DEPLOYED** |
| **Secrets & Monitoring** | Quản lý secrets qua environment/secret manager (không commit `.env`), health check, log tập trung và cảnh báo lỗi 5xx. | **PLANNED / NOT DEPLOYED** |

---

## 3. Architecture Decision Records (ADRs)

| ADR ID | Quyết định | Trạng thái | Tóm tắt lý do |
|---|---|---|---|
| **ADR-01** | FastAPI Modular Monolith + Single PostgreSQL | **Accepted** | Đảm bảo transaction ACID giữa Blog, Aura, Vault, Audit và đơn giản hóa vận hành đồ án/MVP. |
| **ADR-02** | React 19 + Vite 7 (JavaScript/JSX) | **Accepted (Superseded TypeScript)** | Giữ trực tiếp kiến trúc UI JSX gọn nhẹ đã kiểm chứng qua 104 unit tests và Playwright regression. |
| **ADR-03** | Opaque HttpOnly Cookie + Double-submit CSRF + Origin Check | **Accepted** | Tránh lộ token qua `localStorage`/XSS, bảo vệ toàn bộ mutation ngay cả với pre-session Guest. |
| **ADR-04** | Private Media Storage Outside Webroot | **Accepted** | Ảnh upload không gắn static mount công khai; mọi lượt đọc đi qua `GET /media/{id}` kiểm tra quyền hiển thị. |
| **ADR-05** | 2-Admin Invariant (`KHANG_DEV_ID` + `KIEN_DEV_ID`) | **Accepted** | Bảo vệ tài khoản Founder bất biến và giới hạn tối đa 2 Admin theo quy tắc nghiệp vụ dự án. |
| **ADR-06** | Thay thế PyMuPDF (AGPL-3.0) bằng ReportLab + Pillow | **Accepted** | Đảm bảo tương thích giấy phép **MIT License** (`Copyright (c) 2026 lebaokhang123`) khi phát hành mã nguồn mở. |
| **ADR-07** | Đóng gói Docker, Reverse Proxy & Hosting công khai | **Planned** | Thực hiện ở giai đoạn DevOps tiếp theo sau khi hoàn tất release v1.0.0. |
