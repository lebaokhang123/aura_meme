# AuraMeme — Requirements, Business Analysis & Traceability Matrix

**Baseline:** `chore/official-release-v1` (MVP v1.0.0) · **Đối chiếu:** Đề tài số 5 — Website blog (Học phần Lập trình Web, PTIT) & Source Code thực tế.

---

## 1. Mục tiêu hệ thống & Phạm vi MVP

**AuraMeme** (*Meme. Connect. Elevate.*) là nền tảng blog cộng đồng meme kết hợp cơ chế gamification (Aura/EXP, Cảnh giới, Điểm danh, Bảo Khố) và gói hội viên mô phỏng (Premium Sandbox).

- **P0 — Core Blog (Yêu cầu môn học):** Xác thực tài khoản (cookie session + CSRF), phân quyền RBAC (`USER`/`ADMIN`), quản lý hồ sơ & thông tin liên hệ, đăng/sửa/xóa bài viết kèm ảnh, phân loại theo danh mục, tìm kiếm/lọc/sắp xếp/phân trang, bình luận/reply, liên hệ, và trang quản trị (`/admin`, `/admin/contacts`).
- **P1 — AuraMeme Gamification:** Hệ thống Aura/EXP & 10 Cảnh giới (Lv.1–Lv.100), Điểm danh hằng ngày (+15 Aura gốc theo mốc `07:00 Asia/Ho_Chi_Minh`), 6 loại Meme Reaction, Follow, Bookmark, Bảo Khố V1 (2 rương: Background 5 phẩm cấp, Meme 70 avatar), Kho đồ & Trang bị (Inventory/Equipment), Bảng xếp hạng (API sẵn sàng; giao diện `/rank` đang ở trạng thái bảo trì/placeholder).
- **P2 — Mở rộng & Tương tác nâng cao:** Đăng nhập Google (GIS ID Token), xác minh email & đặt lại mật khẩu qua SMTP, Hộp thư thông báo cá nhân & Thông báo hệ thống từ Admin, Premium Sandbox (Aura Plus / Aura Prime qua VNPay Sandbox / PayPal Sandbox) & xuất biên lai PDF.

---

## 2. Tác nhân hệ thống (Actors)

| Tác nhân | Loại | Mô tả & Phạm vi |
|---|---|---|
| **Guest** | Nội bộ (Chưa đăng nhập) | Xem `/`, `/explore`, `/about`, `/posts/:id`, `/u/:username`, `/profile/:username`; tìm kiếm, lọc, sắp xếp; đăng ký, đăng nhập, quên/đặt lại mật khẩu, xác minh email. |
| **User** | Nội bộ (Role `USER`) | Toàn bộ quyền Guest + đăng/sửa/xóa bài viết, upload ảnh, bình luận/reply, reaction, bookmark, follow, nhận thông báo, điểm danh, mở Bảo Khố, trang bị vật phẩm, gửi liên hệ `/contact`, quản lý hồ sơ/mật khẩu `/profile`, nâng cấp Premium Sandbox `/premium`. |
| **Admin** | Nội bộ (Role `ADMIN`) | Toàn bộ quyền User + truy cập `/admin`, `/admin/contacts`: quản lý người dùng (tạo USER, khóa/mở khóa/xóa mềm/khôi phục), kiểm duyệt bài viết & bình luận (ẩn/hiện/sửa/xóa), quản lý danh mục, quản lý vật phẩm Bảo Khố, gửi thông báo toàn hệ thống, xem nhật ký kiểm toán (`audit-logs`), tra cứu đơn Premium & hộp thư liên hệ. |
| **Founder (`KHANG_DEV_ID`)** | Thẩm quyền đặc biệt | Tài khoản Admin sáng lập bất biến (không thể bị sửa/khóa/xóa hoặc đổi role qua Admin API); là tài khoản duy nhất có quyền cấp/thu hồi role `ADMIN` hoặc quản lý tài khoản Admin thứ hai (`KIEN_DEV_ID`). |
| **Google Identity** | Tác nhân ngoài | Xác thực ID Token JWT từ Google Identity Services (`/api/v1/auth/google`). |
| **SMTP Email Service** | Tác nhân ngoài | Gửi email xác minh tài khoản, đặt lại mật khẩu và biên lai PDF Premium Sandbox. |
| **Payment Provider Sandbox** | Tác nhân ngoài | VNPay Sandbox & PayPal Sandbox xử lý giao dịch mô phỏng cho Aura Plus / Aura Prime (không thu tiền thật). |

> **Lưu ý phân quyền:** **Aura Plus** và **Aura Prime** là **hạng hội viên (membership tier)** lưu tại `user_subscriptions`, **không phải** role RBAC. Gói hội viên chỉ tăng hệ số thưởng EXP xã hội (×2 / ×3), hiển thị badge và mở khóa giao diện/đặc quyền tương ứng, không cấp quyền quản trị và không nhân tỷ lệ mở rương Bảo Khố.

---

## 3. Yêu cầu chức năng & Phi chức năng

### 3.1 Yêu cầu chức năng chính
1. **Xác thực & Tài khoản:** Đăng ký (yêu cầu xác minh email 32-byte token), đăng nhập mật khẩu (Argon2id) hoặc Google OAuth, quên/đặt lại mật khẩu qua email, đăng xuất thu hồi session.
2. **Hồ sơ & Danh tính:** Xem/cập nhật `display_name`, `bio`, `birth_year`, `address`, `phone`, đổi mật khẩu (thu hồi session khác trong cùng transaction), xem public profile & heatmap hoạt động 53 tuần (`Asia/Ho_Chi_Minh`), follow/unfollow.
3. **Blog & Tương tác:** CRUD bài viết (kèm tối đa 1 ảnh JPG/PNG/WebP/GIF), phân loại theo danh mục, tìm kiếm không dấu theo tiêu đề/nội dung/tác giả/danh mục, lọc & sắp xếp (`created_desc`, `created_asc`, `title_asc`, `reaction_desc`), phân trang, bình luận/reply đa cấp, 6 loại Meme Reaction, bookmark.
4. **Thông báo & Liên hệ:** Hộp thư thông báo cá nhân (social, follow, kiểm duyệt, thông báo hệ thống), đánh dấu đã đọc/xóa; gửi biểu mẫu liên hệ (`/contact`) và xử lý hộp thư liên hệ tại `/admin/contacts`.
5. **Gamification (Aura & Bảo Khố):** Điểm danh hằng ngày (+15 Aura gốc), tích lũy EXP & thăng cấp Lv.1–Lv.100, mở 2 rương Bảo Khố (Background & Meme) theo bảng tỷ lệ cố định phía server, kho đồ & trang bị avatar/background.
6. **Premium Sandbox:** Mua gói Aura Plus (`5 USD / 30 ngày`) hoặc Aura Prime (`50 USD / 365 ngày`) qua VNPay Sandbox hoặc PayPal Sandbox, xem lịch sử đơn hàng và tải biên lai PDF A4.
7. **Quản trị hệ thống:** Quản lý tài khoản, danh mục, kiểm duyệt bài viết/bình luận, quản lý asset Bảo Khố, phát thông báo hệ thống, xem Audit Log.

### 3.2 Yêu cầu phi chức năng
- **Bảo mật:** Cookie `am_session` opaque `HttpOnly`, `SameSite=Lax` (`Secure` trên HTTPS); CSRF double-submit token + kiểm tra `Origin`/`Referer` cho mọi mutation; Argon2id password hashing; upload ảnh kiểm tra magic bytes + decode pixel/frame limit (`5 MiB`, `12M px/frame`, GIF `60 frames`), lưu bytes ngoài webroot; server-side authorization trên mọi endpoint.
- **Toàn vẹn dữ liệu:** Transaction boundary chặt chẽ, `SELECT ... FOR UPDATE` chống race condition (điểm danh, mở rương, thanh toán, khóa tài khoản), `Idempotency-Key` cho mở rương, 6 PL/pgSQL trigger bảo vệ tính bất biến của ledger/odds/equipment.
- **Hiệu năng & Trải nghiệm:** Batch lookup tránh N+1 query (feed, comments, notifications), phân trang chuẩn (`page`, `page_size <= 100`), hỗ trợ song ngữ VI/EN, giao diện Dark/Light và responsive desktop/mobile.

---

## 4. Ma trận chức năng, quyền hạn & Quy tắc nghiệp vụ

| Nhóm chức năng | Guest | User | Admin | Founder | Quy tắc nghiệp vụ cốt lõi |
|---|---:|---:|---:|---:|---|
| Xem bài viết, tìm kiếm, lọc, public profile | ✓ | ✓ | ✓ | ✓ | Chỉ trả bài `published`, danh mục `active`, tác giả `active`. |
| Đăng/sửa/xóa bài viết, bình luận, reaction, follow | ✗ | ✓ | ✓ | ✓ | Chỉ chủ sở hữu sửa/xóa nội dung của mình; bài `hidden`/`deleted` không được sửa. |
| Cập nhật hồ sơ (`birth_year`, `address`, `phone`), đổi mật khẩu | ✗ | ✓ | ✓ | ✓ | `birth_year` trong `[1900..năm hiện tại]`; đổi mật khẩu thu hồi toàn bộ session khác. |
| Gửi liên hệ (`/contact`) | ✗ | ✓ | ✓ | ✓ | Yêu cầu session `active` và CSRF token hợp lệ. |
| Điểm danh, mở Bảo Khố, trang bị vật phẩm | ✗ | ✓ | ✓ | ✓ | Điểm danh theo mốc `07:00 Asia/Ho_Chi_Minh`; mở rương +2 EXP (tối đa 100 lượt/ngày). |
| Thanh toán Premium Sandbox & tải biên lai PDF | ✗ | ✓ | ✓ | ✓ | Đơn `pending` có hạn 1 giờ; cộng thời hạn chỉ 1 lần sau đối soát server. |
| Quản lý danh mục, kiểm duyệt bài/comment, xóa/khôi phục USER | ✗ | ✗ | ✓ | ✓ | Mọi thao tác ghi `admin_audit_logs`; khôi phục tài khoản xóa mềm trong 30 ngày. |
| Quản lý role `ADMIN` & tài khoản Admin thứ 2 | ✗ | ✗ | Giới hạn | ✓ | Bất biến **tối đa 2 Admin** (`KHANG_DEV_ID` + `KIEN_DEV_ID`); cấm tạo Admin thứ 3. |

---

## 5. Ma trận truy xuất nguồn gốc yêu cầu (Requirements Traceability Matrix — Đề tài số 5)

| Requirement ID | Yêu cầu giảng viên (Đề tài số 5) | Actor | Route / UI | Backend API | Evidence / Test | Status |
|---|---|---|---|---|---|---|
| **REQ-01** | Hiển thị danh sách các bài viết | Guest, User | `/`, `/explore` (`DemoFeed`, `PostCard`) | `GET /api/v1/posts` | `test_blog.py`, `test_social_feed.py`, `feed-logic.test.mjs` | **Implemented** |
| **REQ-02** | Phân loại bài viết theo danh mục | Guest, User | `/explore`, `/`, `PostCategory` | `GET /api/v1/categories`, `GET /api/v1/posts?category=` | `test_blog.py` | **Implemented** |
| **REQ-03** | Tìm kiếm bài viết theo tiêu đề và nội dung bài viết | Guest, User | `/explore` (thanh tìm kiếm) | `GET /api/v1/posts?search=` (`Post.title`, `Post.content`, tác giả, danh mục — hỗ trợ không dấu) | `test_blog.py`, `test_h06_notification_search.py` | **Implemented** |
| **REQ-04** | Đăng ký / đăng nhập tài khoản để thêm bình luận dưới mỗi bài viết | Guest, User | `/register`, `/login`, `/posts/:id` (`CommentSection`) | `POST /api/v1/auth/register`, `/login`, `POST /api/v1/posts/{id}/comments` | `test_auth.py`, `test_comments.py`, `test_h07_social_polish.py` | **Implemented** |
| **REQ-05** | Xem và cập nhật thông tin liên hệ (tên, năm sinh, địa chỉ, sđt) | User | `/profile` (`ProfilePage`, `profile-edit.jsx`) | `GET /api/v1/users/me`, `PATCH /api/v1/users/me` (`display_name`, `birth_year`, `address`, `phone`) | `test_account.py`, `checkpoint2-profile.test.mjs` | **Implemented** |
| **REQ-06** | Hỗ trợ người dùng thay đổi mật khẩu | User | `/profile` (tab/modal Đổi mật khẩu), `/reset-password` | `PUT /api/v1/users/me/password`, `POST /api/v1/auth/reset-password` | `test_account.py`, `test_task7_google_email_reset.py` | **Implemented** |
| **REQ-07** | Phân trang, tìm kiếm, sorting, filter trên danh sách bài viết & danh sách người dùng/admin | Guest, User, Admin | `/explore`, `/admin`, `/admin/contacts` | `GET /api/v1/posts`, `/admin/users`, `/admin/posts`, `/admin/categories`, `/admin/contacts`, `/admin/audit-logs`, `/admin/announcements` (`page`, `page_size`, `search`, `sort`, `status`/`category`/`date`) | `test_list_controls.py`, `test_admin_users.py`, `test_admin_posts.py`, `test_contact.py` | **Implemented** |
| **REQ-08** | Chức năng đăng nhập dành cho quản trị viên | Admin | `/login` + guard `/admin` (`canAdmin`) | `POST /api/v1/auth/login` + `require_role("ADMIN")` | `test_auth.py`, `test_admin_workspace.py`, `admin-api.test.mjs` | **Implemented** |
| **REQ-09** | Admin quản lý danh sách tài khoản (xem, khóa/active, xóa, sửa thông tin) | Admin | `/admin` (tab Người dùng) | `GET /api/v1/admin/users`, `POST`, `PATCH` (`email`, `status`, `display_name`), `DELETE`, `POST /restore` | `test_admin_users.py`, `test_admin_users_concurrency.py` | **Partial** *(Không sửa được `birth_year`, `address`, `phone` của user khác qua Admin API)* |
| **REQ-10** | Admin quản lý danh sách bài viết (thêm, sửa, xóa, ẩn, hiện) | Admin | `/admin` (tab Bài viết — ẩn/hiện/sửa/xóa), `/` (Composer thêm bài) | `GET /api/v1/admin/posts`, `PATCH /api/v1/admin/posts/{id}`, `DELETE /api/v1/admin/posts/{id}`, `POST /api/v1/posts` | `test_admin_posts.py`, `test_admin_posts_concurrency.py` | **Partial** *(`/admin` kiểm duyệt ẩn/hiện/sửa/xóa; tạo bài mới thực hiện qua Composer trên `/`)* |
| **REQ-11** | Admin quản lý danh sách danh mục bài viết | Admin | `/admin` (tab Danh mục) | `GET/POST /api/v1/admin/categories`, `PATCH/DELETE /api/v1/admin/categories/{id}` | `test_blog.py`, `test_admin_workspace.py` | **Implemented** |
| **REQ-12** | Quản lý tài khoản quản trị viên (thêm mới, xóa, cập nhật mật khẩu) & Quản lý role | Admin, Founder | `/admin` (tab Người dùng — gán role) | `POST /api/v1/admin/users`, `PUT /api/v1/admin/users/{id}/roles`, `DELETE /api/v1/admin/users/{id}` | `test_admin_roles.py`, `test_admin_users.py` | **Partial** *(Bất biến tối đa 2 Admin; không tạo Admin thứ 3; không có API đổi mật khẩu Admin khác; role cố định `USER`/`ADMIN`)* |
| **REQ-13** | Trang chủ giới thiệu dịch vụ & Giới thiệu đội ngũ | Guest, User | `/`, `/about` | Static/React + `GET /api/v1/posts` | `h03-routing.test.mjs`, `npm run build` | **Implemented** |
| **REQ-14** | Trang Liên hệ & Hộp thư liên hệ | User, Admin | `/contact`, `/admin/contacts` | `POST /api/v1/contact`, `GET/PATCH /api/v1/admin/contacts` | `test_contact.py`, `test_contact_concurrency.py` | **Implemented** |
| **REQ-15** | Chức năng nâng cao: Gửi mail (SMTP) | Guest, User | `/register`, `/verify-email`, `/forgot-password`, `/premium/checkout` | `email_service.py` (xác minh email, reset password, đính kèm PDF biên lai) | `test_checkpoint4_smtp_e2e.py`, `test_h03_email_mime.py` | **Implemented** |
| **REQ-16** | Chức năng nâng cao: Premium -> Thanh toán | User, Admin | `/premium`, `/premium/checkout`, `/premium/history`, `/admin` | `POST /api/v1/premium/orders`, `/paypal/init`, `/paypal/capture`, `/simulate`, `/receipt-pdf` | `test_premium_sandbox.py`, `test_paypal_sandbox.py`, `test_payment_hotfix.py` | **Implemented (Sandbox)** |
| **REQ-17** | Giao diện bảng xếp hạng (`/rank`) | Guest, User | `/rank` (`MaintenancePage`) | `GET /api/v1/aura/leaderboard` (API sẵn sàng) | `main.jsx`, `test_aura_reads.py` | **Partial** *(Backend API có sẵn; UI `/rank` đang ở trạng thái placeholder bảo trì)* |
| **REQ-18** | Đóng gói Docker & Triển khai Hosting | DevOps | Chưa có `Dockerfile` / `docker-compose.yml` | Chưa triển khai | Kiểm tra workspace | **Not implemented (Planned)** *(Thuộc giai đoạn DevOps tiếp theo)* |

---

## 6. Danh sách khoảng trống học thuật (Academic Gap List)

1. **Docker & Hosting (`REQ-18` — Ảnh hưởng cao tới CLO2 & điểm thưởng +2):** Chưa có `Dockerfile`, `docker-compose.yml` hay hạ tầng hosting công khai; dự kiến thực hiện ngay sau khi hoàn tất release v1.0.0 ở giai đoạn DevOps.
2. **Sửa đầy đủ thông tin liên hệ user & quản lý tài khoản Admin (`REQ-09`, `REQ-12` — Ảnh hưởng trung bình):** `PATCH /api/v1/admin/users/{id}` chỉ sửa `email`, `status`, `display_name` (chưa sửa `birth_year`, `address`, `phone` của user khác). Hệ thống áp dụng bất biến tối đa 2 Admin (`KHANG_DEV_ID` + `KIEN_DEV_ID`) và không có API cho phép Admin này đổi mật khẩu Admin khác hoặc tạo role tùy chỉnh ngoài `USER`/`ADMIN`.
3. **Thêm bài viết trực tiếp trong `/admin` (`REQ-10` — Ảnh hưởng thấp):** Admin thêm bài qua Composer ngoài Feed (`POST /api/v1/posts`), còn màn hình `/admin` tập trung kiểm duyệt (`ẩn`, `hiện`, `sửa`, `xóa`).
4. **Màn hình `/rank` (`REQ-17` — Ảnh hưởng thấp, ngoài phạm vi bắt buộc Đề tài 5):** API leaderboard đã có nhưng route `/rank` hiện hiển thị `MaintenancePage` theo thiết kế MVP.
