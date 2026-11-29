# AuraMeme — Requirements, Business Analysis & Traceability Matrix

**Baseline:** `chore/official-release-v1` (MVP v1.0.0) · **Đối chiếu:** Đề tài số 5 — Website blog (Học phần Lập trình Web, PTIT) & Source Code thực tế.

---

## 1. Mục tiêu hệ thống & Phạm vi MVP

**AuraMeme** (*Meme. Connect. Elevate.*) là nền tảng blog cộng đồng meme kết hợp cơ chế gamification (Aura/EXP, Cảnh giới, Điểm danh, Bảo Khố) và gói hội viên mô phỏng (Premium Sandbox).

- **P0 — Core Blog (Yêu cầu bắt buộc Đề tài số 5):** Xác thực tài khoản (cookie `am_session` + CSRF), phân quyền RBAC (`USER`/`ADMIN`), quản lý hồ sơ & thông tin liên hệ, đăng/sửa/xóa bài viết kèm ảnh, phân loại theo danh mục, tìm kiếm/lọc/sắp xếp/phân trang, bình luận & reply **một cấp** (`parent_comment_id`, `reply_to_comment_id`), liên hệ, và trang quản trị (`/admin`, `/admin/contacts`).
- **P1 — AuraMeme Gamification (Mở rộng đặc trưng nhóm):** Hệ thống Aura/EXP & 10 Cảnh giới (Lv.1–Lv.100), Điểm danh hằng ngày (`POST /api/v1/aura/check-in`, +15 Aura gốc theo mốc `07:00 Asia/Ho_Chi_Minh`), **6 reaction mặc định** (`like`, `love`, `laugh`, `fire`, `sad`, `angry`) tách biệt với **Meme Reaction** (`reaction_type='meme'` sử dụng `meme_asset_id` đã sở hữu trong `user_inventory`), Follow, Bookmark (`PostBookmark`), Bảo Khố V1 (`POST /api/v1/vault/cases/{case_id}/open` cho 2 rương Background & Meme), Kho đồ & Trang bị (`UserInventory`, `UserEquipment`), Bảng xếp hạng (`GET /api/v1/leaderboard` sẵn sàng; giao diện `/rank` đang ở trạng thái placeholder `MaintenancePage`).
- **P2 — Chức năng nâng cao & Mở rộng:** Đăng nhập Google (`POST /api/v1/auth/google/login`, `/onboarding`, `/link`), xác minh email & đặt lại mật khẩu qua SMTP, Hộp thư thông báo cá nhân (`Notification.type`: `reaction`, `comment`, `moderation`, `announcement`, `follow`), Premium Sandbox (Aura Plus / Aura Prime qua VNPay Sandbox / PayPal Sandbox) & xuất biên lai PDF.

---

## 2. Tác nhân hệ thống (Actors)

| Tác nhân | Loại | Mô tả & Phạm vi |
|---|---|---|
| **Guest** | Nội bộ (Chưa đăng nhập) | Xem `/`, `/explore`, `/about`, `/posts/:id`, `/u/:username`, `/profile/:username`; tìm kiếm, lọc, sắp xếp; đăng ký, đăng nhập, quên/đặt lại mật khẩu, xác minh email. |
| **User** | Nội bộ (Role `USER`) | Toàn bộ quyền Guest + đăng/sửa/xóa bài viết, upload ảnh (`MediaUpload`), bình luận/reply 1 cấp, reaction mặc định & Meme Reaction, bookmark (`PostBookmark`), follow, nhận thông báo, điểm danh, mở Bảo Khố, trang bị vật phẩm, gửi liên hệ `/contact`, quản lý hồ sơ/mật khẩu `/profile`, nâng cấp Premium Sandbox `/premium`. |
| **Admin** | Nội bộ (Role `ADMIN`) | Toàn bộ quyền User + truy cập `/admin`, `/admin/contacts`: quản lý người dùng (tạo USER, khóa/mở khóa/xóa mềm/khôi phục trong 30 ngày), kiểm duyệt bài viết & bình luận (ẩn/hiện/sửa/xóa), quản lý danh mục, duyệt/ngừng lưu hành (`archive`)/khôi phục (`restore`) asset Bảo Khố, quản lý thông báo hệ thống, xem nhật ký kiểm toán (`AdminAuditLog`), tra cứu đơn Premium & hộp thư liên hệ. |
| **Founder (`KHANG_DEV_ID`)** | Thẩm quyền đặc biệt | Tài khoản Admin sáng lập bất biến (không thể bị sửa/khóa/xóa hoặc đổi role qua Admin API); là tài khoản duy nhất có quyền cấp/thu hồi role `ADMIN`, quản lý tài khoản Admin thứ hai (`KIEN_DEV_ID`), và thực hiện **xóa vĩnh viễn tombstone** vật phẩm đã ngừng lưu hành (`DELETE /api/v1/admin/assets/{asset_id}`). |
| **Google Identity** | Tác nhân ngoài | Xác thực ID Token JWT từ Google Identity Services (`/api/v1/auth/google/login`, `/onboarding`, `/link`). |
| **SMTP Email Service** | Tác nhân ngoài | Gửi email xác minh đăng ký (`AccountVerification`), đặt lại mật khẩu (`PasswordResetToken`) và biên lai PDF Premium Sandbox. |
| **Payment Provider Sandbox** | Tác nhân ngoài | VNPay Sandbox & PayPal Sandbox xử lý giao dịch mô phỏng cho Aura Plus / Aura Prime (không thu tiền thật). |

> **Lưu ý RBAC & Runtime Aura V1:**
> 1. **Aura Plus** và **Aura Prime** là **hạng hội viên (membership tier)** lưu tại `user_subscriptions` (`status`: `active`/`expired`/`cancelled`), **không phải** role RBAC.
> 2. Trong chính sách runtime hiện hành (`backend/app/aura_v1.py`), cờ **`multipliers_enabled = False`**. Dù định nghĩa gói (`premium_plans.py`) có metadata `boost_multiplier` (`2` / `3`) và bảng `aura_ledger` có sẵn cột `bonus_xp`, `multiplier_at_event`, **runtime Aura V1 hiện chưa nhân EXP ×2/×3** (`bonus_xp = 0`, `multiplier_at_event = 1`). Gói hội viên hiện mở khóa huy hiệu (badge), khung/hiệu ứng avatar và hiển thị quyền lợi hội viên, không cấp quyền quản trị và không nhân tỷ lệ mở rương.

---

## 3. Yêu cầu chức năng & Phi chức năng

### 3.1 Yêu cầu chức năng chính
1. **Xác thực & Tài khoản:** Đăng ký (khi bật SMTP lưu chờ tại `account_verifications`, gửi token 32-byte; chỉ tạo `users` + `profiles` + `user_roles(USER)` + `user_progress` khi `POST /api/v1/auth/verify-email` thành công), đăng nhập mật khẩu (Argon2id) hoặc Google OAuth (`UserOAuthIdentity`), quên/đặt lại mật khẩu, đăng xuất thu hồi `AuthSession`.
2. **Hồ sơ & Danh tính:** Xem/cập nhật `display_name`, `bio`, `birth_year`, `address`, `phone` (`GET/PATCH /api/v1/users/me`), đổi mật khẩu (`PUT /api/v1/users/me/password`, thu hồi session khác trong cùng transaction), xem public profile & heatmap hoạt động 53 tuần (`Asia/Ho_Chi_Minh`), follow/unfollow (`POST/DELETE /api/v1/users/{username}/follow`).
3. **Blog & Tương tác:** CRUD bài viết kèm tối đa 1 ảnh (`MediaUpload`), phân loại theo danh mục, tìm kiếm không dấu theo tiêu đề/nội dung/tác giả/danh mục, lọc & sắp xếp (`created_desc`, `created_asc`, `title_asc`, `reaction_desc`), phân trang; bình luận & reply **một cấp** (`parent_comment_id` trỏ comment gốc, `reply_to_comment_id` & `reply_to_user_id` ghi nhận mục tiêu trả lời); **6 reaction mặc định** (`like`, `love`, `laugh`, `fire`, `sad`, `angry`) và **Meme Reaction** (`reaction_type='meme'` kèm `meme_asset_id` đã sở hữu); bookmark (`PostBookmark`).
4. **Thông báo & Liên hệ:** Hộp thư thông báo cá nhân (`Notification` với `type` thuộc `reaction`, `comment`, `moderation`, `announcement`, `follow`), đánh dấu đã đọc/xóa; gửi liên hệ (`POST /api/v1/contact`) và xử lý tại `/admin` (subtab `contacts`) hoặc `/admin/contacts`.
5. **Gamification (Aura & Bảo Khố):** Điểm danh hằng ngày (`POST /api/v1/aura/check-in`, +15 Aura gốc), xem tiến trình (`GET /api/v1/aura/progress`, Lv.1–Lv.100), mở rương Bảo Khố (`POST /api/v1/vault/cases/{case_id}/open`), kho đồ (`GET /api/v1/inventory/me`) & trang bị (`PUT /api/v1/inventory/equipment/{slot_kind}`).
6. **Premium Sandbox:** Mua gói Aura Plus (`5 USD / 30 ngày`) hoặc Aura Prime (`50 USD / 365 ngày`) qua PayPal Sandbox (`/init-paypal`, `/capture`, `/paypal/webhook`) hoặc VNPay Sandbox / Simulated (`/simulate`); `SubscriptionOrder.status` thuộc `pending`/`success`/`failed`/`cancelled`/`expired` (PayPal `COMPLETED` được ánh xạ sang `status='success'` kèm `completed_at`); xuất biên lai PDF A4 client-side trên `/premium/history`, gửi email PDF qua ReportLab và xem/tải PDF quản trị tại `GET /api/v1/admin/orders/{order_id}/receipt.pdf`.
7. **Quản trị & Vòng đời Asset:** Quản lý tài khoản, danh mục, kiểm duyệt bài viết/bình luận, phát/thu hồi thông báo hệ thống, xem `AdminAuditLog`. Vòng đời `AssetItem` phân biệt rõ: `pending` → `approve` (`active=True`) / `reject`; `active` → `archive` (`active=False`, ngừng lưu hành) ↔ `restore` (`action='approve'`); và từ `archived` → **`permanent-delete` tombstone** (`DELETE /api/v1/admin/assets/{asset_id}`, chỉ Founder, đặt `deleted_at != NULL`, **không thể khôi phục** nhưng giữ nguyên khóa ngoại cho `user_inventory` đã cấp).

### 3.2 Yêu cầu phi chức năng
- **Bảo mật:** Cookie `am_session` opaque `HttpOnly`, `SameSite=Lax` (`Secure` trên HTTPS); CSRF token + kiểm tra `Origin`/`Referer` cho mọi mutation; Argon2id; upload ảnh kiểm tra magic bytes + giới hạn `5 MiB`, `12M px/frame`, GIF `60 frames`, lưu ngoài webroot; server-side authorization.
- **Toàn vẹn dữ liệu:** Transaction boundary + `SELECT ... FOR UPDATE`, `Idempotency-Key` (`case_opens.request_key`), 6 PL/pgSQL trigger functions bảo vệ tính bất biến của ledger, odds, opening, meme reaction và equipment.

---

## 4. Ma trận Truy xuất Yêu cầu (Requirements Traceability Matrix — Đề tài số 5)

### 4.1 Bảng tổng hợp đối chiếu yêu cầu

| Req ID | Nhóm yêu cầu | Yêu cầu giảng viên / Hạng mục | Actor | Route / UI | Backend API | Evidence / Test chứng minh nghiệp vụ | Status |
|---|---|---|---|---|---|---|---|
| **REQ-01** | Bắt buộc Đề tài 5 | Hiển thị danh sách các bài viết | Guest, User | `/`, `/explore` (`DemoFeed`, `PostCard`) | `GET /api/v1/posts` | `test_blog.py`, `test_social_feed.py`, `feed-logic.test.mjs` | **Implemented** |
| **REQ-02** | Bắt buộc Đề tài 5 | Phân loại bài viết theo danh mục | Guest, User | `/`, `/explore` (`CategoryList`, `PostCategory`) | `GET /api/v1/categories`, `GET /api/v1/posts?category=` | `test_blog.py`, `test_list_controls.py::test_category_name_sort_search_and_public_filter` | **Implemented** |
| **REQ-03** | Bắt buộc Đề tài 5 | Tìm kiếm bài viết theo tiêu đề và nội dung bài viết | Guest, User | `/`, `/explore` (thanh tìm kiếm `?q=`) | `GET /api/v1/posts?search=` (`Post.title`, `Post.content`, tác giả, danh mục — chuẩn hóa không dấu) | `test_h06_notification_search.py`, `test_list_controls.py::test_own_and_admin_posts_search_category_sort_and_page` | **Implemented** |
| **REQ-04** | Bắt buộc Đề tài 5 | Đăng ký / đăng nhập tài khoản và để lại bình luận dưới bài viết | Guest, User | `/register`, `/login`, `/posts/:id` (`CommentSection`) | `POST /api/v1/auth/register`, `/verify-email`, `/login`, `POST /api/v1/posts/{post_id}/comments` | `test_auth.py`, `test_comments.py`, `test_h07_social_polish.py` | **Implemented** |
| **REQ-05** | Bắt buộc Đề tài 5 | Xem và cập nhật thông tin liên hệ (tên, năm sinh, địa chỉ, sđt) | User | `/profile` (`ProfilePage`, `profile-edit.jsx`) | `GET /api/v1/users/me`, `PATCH /api/v1/users/me` (`display_name`, `birth_year`, `address`, `phone`, `bio`) | `test_account.py::test_private_me_route_fields_and_sliding_expiry`, `test_patch_nullable_omitted_and_owner_only`, `checkpoint2-profile.test.mjs` | **Implemented** |
| **REQ-06** | Bắt buộc Đề tài 5 | Hỗ trợ người dùng thay đổi mật khẩu | User | `/profile` (Đổi mật khẩu), `/reset-password` | `PUT /api/v1/users/me/password`, `POST /api/v1/auth/reset-password` | `test_account.py::test_password_change_preserves_current_and_revokes_other`, `test_task7_google_email_reset.py` | **Implemented** |
| **REQ-07** | Bắt buộc Đề tài 5 | Tất cả màn hình danh sách (User & Admin) đều có phân trang, tìm kiếm, sorting và filter | Guest, User, Admin | `/`, `/explore`, `/posts/:id`, `/profile`, `/vault`, `/premium/history`, `/admin`, `/admin/contacts` | `GET /api/v1/posts`, `/admin/users`, `/admin/posts`, `/admin/categories`, `/admin/contacts`, `/admin/audit-logs`, ... | `test_list_controls.py::test_all_assignment_lists_have_query_controls`, `test_admin_users_role_filter_and_sort`, `h06-notifications-admin.test.mjs` | **Partial** *(Xem bảng chi tiết Mục 4.2 bên dưới)* |
| **REQ-08** | Bắt buộc Đề tài 5 | Chức năng đăng nhập dành cho quản trị viên | Admin | `/login` + guard `/admin` (`canAdmin`) | `POST /api/v1/auth/login` + `require_role("ADMIN")` | `test_auth.py`, `test_account.py::test_rbac_dependency_with_real_database`, `admin-api.test.mjs` | **Implemented** |
| **REQ-09** | Bắt buộc Đề tài 5 | Admin quản lý danh sách tài khoản (xem, khóa/active, xóa, sửa thông tin) | Admin | `/admin` (tab `users`) | `GET/POST /api/v1/admin/users`, `PATCH /api/v1/admin/users/{user_id}` (`email`, `status`, `display_name`), `DELETE`, `POST /restore` | `test_admin_users.py`, `test_admin_users_concurrency.py` | **Partial** *(Không sửa `birth_year`, `address`, `phone` của user khác qua Admin API)* |
| **REQ-10** | Bắt buộc Đề tài 5 | Admin quản lý danh sách bài viết (thêm, sửa, xóa, ẩn, hiện) | Admin | `/admin` (tab `posts` — ẩn/hiện/sửa/xóa), `/` (`Composer` thêm bài) | `GET /api/v1/admin/posts`, `PATCH/DELETE /api/v1/admin/posts/{post_id}`, `POST /api/v1/posts` | `test_admin_posts.py`, `test_admin_posts_concurrency.py` | **Partial** *(`/admin` kiểm duyệt ẩn/hiện/sửa/xóa; thêm bài mới qua `Composer` trên `/`)* |
| **REQ-11** | Bắt buộc Đề tài 5 | Admin quản lý danh sách các danh mục bài viết | Admin | `/admin` (subtab `categories`) | `GET/POST /api/v1/admin/categories`, `PATCH/DELETE /api/v1/admin/categories/{category_id}` | `test_blog.py`, `test_list_controls.py::test_category_name_sort_search_and_public_filter` | **Implemented** |
| **REQ-12** | Bắt buộc Đề tài 5 | Quản lý tài khoản quản trị viên (thêm mới, xóa, cập nhật mật khẩu) & Quản lý role | Admin, Founder | `/admin` (tab `users` — modal vai trò) | `POST /api/v1/admin/users`, `PUT /api/v1/admin/users/{user_id}/roles`, `DELETE /api/v1/admin/users/{user_id}` | `test_admin_roles.py::test_role_put_replaces_deduplicates_and_audits`, `test_role_put_keeps_last_active_admin` | **Partial** *(Bất biến tối đa 2 Admin; cấm tạo Admin thứ 3; không có API đổi mật khẩu Admin khác; role cố định `USER`/`ADMIN`)* |
| **REQ-13** | Bắt buộc Đề tài 5 | Trang chủ giới thiệu dịch vụ & Giới thiệu đội ngũ | Guest, User | `/`, `/about` | Static/React SPA + `GET /api/v1/posts` | `h03-routing.test.mjs` | **Implemented** |
| **REQ-14** | Bắt buộc Đề tài 5 | Trang Liên hệ & Hộp thư liên hệ | User, Admin | `/contact`, `/admin` (subtab `contacts`), `/admin/contacts` | `POST /api/v1/contact`, `GET/PATCH /api/v1/admin/contacts` | `test_contact.py`, `test_contact_concurrency.py` | **Implemented** |
| **REQ-15** | Nâng cao Đề tài 5 | Gửi mail (xác minh đăng ký, quên mật khẩu, đính kèm biên lai PDF) | Guest, User | `/register`, `/verify-email`, `/forgot-password`, `/premium/checkout` | `email_service.py`, `receipt_pdf.py` | `test_checkpoint4_smtp_e2e.py`, `test_h03_email_mime.py` | **Implemented** |
| **REQ-16** | Nâng cao Đề tài 5 (+1) | Premium -> Thanh toán (Sandbox) | User, Admin | `/premium`, `/premium/checkout`, `/premium/history`, `/admin` (`orders`) | `POST/GET /api/v1/premium/orders`, `/init-paypal`, `/capture`, `/simulate`, `/admin/orders/{id}/receipt.pdf` | `test_premium_sandbox.py`, `test_paypal_sandbox.py`, `test_payment_hotfix.py`, `receipt-pdf.test.mjs` | **Implemented** *(Sandbox)* |
| **REQ-17** | Mở rộng AuraMeme *(Không bắt buộc trong Đề tài 5)* | Bảng xếp hạng Aura (`/rank`) | Guest, User | `/rank` (`MaintenancePage` placeholder) | `GET /api/v1/leaderboard` (API đã triển khai) | `test_aura_reads.py`, `main.jsx` | **Partial** *(API sẵn sàng; UI `/rank` để placeholder bảo trì theo phạm vi MVP)* |
| **REQ-18** | Bắt buộc Đề tài 5 (CLO2 / +2) | Đóng gói chạy trên Docker và triển khai trên Hosting | DevOps | Chưa có `Dockerfile` / `docker-compose.yml` | Chưa triển khai | Kiểm tra cây thư mục repository | **Planned** *(Not implemented tại MVP v1.0.0 — chuyển sang phase DevOps)* |

### 4.2 Thống kê chính xác trạng thái yêu cầu
- **Tổng số hạng mục theo dõi (`REQ-01` → `REQ-18`):** **18 hạng mục**
  - **Implemented:** **12 / 18** (`REQ-01`, `REQ-02`, `REQ-03`, `REQ-04`, `REQ-05`, `REQ-06`, `REQ-08`, `REQ-11`, `REQ-13`, `REQ-14`, `REQ-15`, `REQ-16`).
  - **Partial:** **5 / 18** (`REQ-07`, `REQ-09`, `REQ-10`, `REQ-12`, `REQ-17`).
  - **Planned (Not implemented):** **1 / 18** (`REQ-18`).
- **Tách riêng theo phạm vi Đề tài số 5 của giảng viên (17 hạng mục thuộc đề bài, không tính `REQ-17` mở rộng):**
  - Nhóm bắt buộc (`15` mục): **10 Implemented**, **4 Partial** (`REQ-07`, `REQ-09`, `REQ-10`, `REQ-12`), **1 Planned** (`REQ-18`).
  - Nhóm nâng cao cộng điểm (`2` mục — `REQ-15` Email, `REQ-16` Premium Sandbox): **2 / 2 Implemented**.

### 4.3 Chi tiết đối chiếu `REQ-07` trên từng màn hình danh sách thực tế

| Màn hình danh sách | Endpoint Backend | Phân trang (Pagination) | Tìm kiếm (Search) | Sắp xếp (Sorting) | Lọc (Filter) | Đánh giá |
|---|---|---|---|---|---|---|
| `/` (Home Feed) | `GET /api/v1/posts` | **Có** (`page_size=20`, Xem thêm) | **Có** (`?q=`) | **Có** (`new`/`hot`) | **Có** (`?category=`) | Đủ 4/4 trên UI & API |
| `/explore` (Khám phá) | `GET /api/v1/posts` | API có; **UI giới hạn cố định 6 bài** *(quyết định sản phẩm)* | **Có** (`?q=` bài & user) | **Có** (`new`/`hot`) | **Có** (`?category=`) | Quyết định sản phẩm ẩn phân trang trên UI |
| `/posts/:id` (Bình luận) | `GET /api/v1/posts/{id}/comments` | **Có** (Xem thêm comment & reply) | API có (`search`); **UI không có** | **Có** (`created_asc`, `created_desc`, `reaction_desc`) | API có (`author`); **UI không có** | UI có Pagination + Sort (2/4) |
| `/profile`, `/u/:username` (Bài viết user) | `GET /api/v1/posts?author=` | **Có** (Xem thêm bài viết) | API có; **UI không có** | API có; **UI cố định mới nhất** | API có; **UI không có** | UI chỉ bật Pagination (1/4) |
| `/vault` (Catalog / Kho đồ) | `GET /api/v1/catalog`, `/inventory/me` | **Có** (`page_size=15`) | **Có** (ở tab Catalog `q`) | **Không có** (cố định) | **Có** (`kind`, `rarity` ở Catalog) | Catalog đủ 3/4, Inventory 2/4 |
| `/premium/history` | `GET /api/v1/premium/orders` | **Có** (`page`, `limit`) | **Có** (`q` mã đơn) | Cố định `created_at DESC` | **Có** (`status`) | Đủ 3/4 (thiếu đổi chiều Sort) |
| `/admin` — tab `posts` | `GET /api/v1/admin/posts` | **Có** (`page_size=10`) | **Có** (`search`) | **Có** (`created_desc`/`created_asc`; API có thêm `title_asc`) | **Có** (`status`, `date_from`, `date_to`; API có thêm `category`) | **Đủ 4/4 trên UI & API** |
| `/admin` — tab `users` | `GET /api/v1/admin/users` | **Có** | **Có** | **API có (`sort`); UI không có** | **Có** (`status`, `role`) | API đủ 4/4; UI 3/4 |
| `/admin` — subtab `categories` | `GET /api/v1/admin/categories` | **Có** | **Có** | **API có (`sort`); UI không có** | **Có** (`status`) | API đủ 4/4; UI 3/4 |
| `/admin` — subtab `contacts` | `GET /api/v1/admin/contacts` | **Có** | **Có** | **API có (`sort`); UI không có** | **Có** (`status`) | API đủ 4/4; UI 3/4 *(Route riêng `/admin/contacts` chỉ có Pagination)* |
| `/admin` — subtab `audit-logs` | `GET /api/v1/admin/audit-logs` | **Có** | **Có** | **API có (`sort`); UI không có** | **API có (`action`, `target_type`, `actor_id`); UI không có** | API đủ 4/4; UI 2/4 |
| `/admin` — subtabs `comments`, `assets`, `orders`, `announcements` | `GET /api/v1/admin/{resource}` | **Có** | **Có** | Cố định `created_at DESC` | **Có** (`status` / `lifecycle_status`, `kind`, `rarity`) | Đủ 3/4 (thiếu Sort tùy chọn) |

---

## 5. Danh sách khoảng trống học thuật (Academic Gap List)

1. **Docker & Hosting (`REQ-18` — Ảnh hưởng cao tới CLO2 & điểm thưởng +2):** Chưa có `Dockerfile`, `docker-compose.yml` hay hạ tầng hosting công khai tại mốc v1.0.0; sẽ thực hiện trong giai đoạn DevOps ngay tiếp theo.
2. **Đầy đủ 4 bộ điều khiển danh sách trên mọi màn hình UI (`REQ-07` — Ảnh hưởng trung bình):** Dù các API danh sách cốt lõi của đề bài (`/posts`, `/categories`, `/admin/users`, `/admin/posts`, `/admin/categories`, `/admin/contacts`, `/admin/audit-logs`) đều đã hỗ trợ đủ `page`, `search`, `sort`, `filter` (được kiểm chứng bởi `test_list_controls.py::test_all_assignment_lists_have_query_controls`), trên giao diện UI chỉ `/` (Home) và `/admin` (`posts`) hiển thị đủ cả 4 điều khiển; `/explore` chủ động giới hạn 6 bài theo thiết kế sản phẩm, còn một số subtab quản trị (`users`, `categories`, `contacts`, `audit-logs`) chưa render dropdown `sort` trên UI.
3. **Sửa thông tin liên hệ user & quản lý tài khoản Admin (`REQ-09`, `REQ-12` — Ảnh hưởng trung bình):** `PATCH /api/v1/admin/users/{user_id}` chỉ sửa `email`, `status`, `display_name` (không sửa `birth_year`, `address`, `phone` của user khác). Hệ thống áp dụng bất biến tối đa 2 Admin (`KHANG_DEV_ID` + `KIEN_DEV_ID`), cấm tạo Admin thứ 3, không có API để Admin đổi mật khẩu Admin khác và không tạo role tùy chỉnh ngoài `USER`/`ADMIN`.
4. **Thêm bài viết trực tiếp trong `/admin` (`REQ-10` — Ảnh hưởng thấp):** Admin đăng bài qua `Composer` trên `/` (`POST /api/v1/posts`), còn màn hình `/admin` tập trung kiểm duyệt (`ẩn`, `hiện`, `sửa`, `xóa`).
5. **Giao diện `/rank` (`REQ-17` — Không ảnh hưởng yêu cầu bắt buộc Đề tài 5):** Là tính năng mở rộng gamification do nhóm tự bổ sung; API `GET /api/v1/leaderboard` đã hoạt động nhưng UI `/rank` giữ ở trạng thái `MaintenancePage` trong phạm vi MVP.
