# AuraMeme — Frontend Sitemap (As-Built MVP v1.0.0)

**Nguồn đối chiếu:** [`frontend/src/main.jsx`](../../frontend/src/main.jsx), [`frontend/src/runtime.js`](../../frontend/src/runtime.js), [`frontend/src/auth-routing.js`](../../frontend/src/auth-routing.js).

> **Nguồn sơ đồ chuẩn (Canonical Source):** Mỗi sơ đồ sử dụng duy nhất tệp `.svg` vector có cấu trúc node/text/connector chỉnh sửa trực tiếp (bằng Inkscape, Figma, Adobe Illustrator hoặc VS Code), đồng bộ tự động sang bản xuất `.png` (2x DPI) và `.pdf` phục vụ in báo cáo.

## 1. Quy ước phân loại
- **Route hoàn chỉnh:** Đường dẫn URL thực tế trong `isKnownRoute(path)`.
- **Placeholder:** Route tồn tại nhưng hiển thị `MaintenancePage` (`/rank`).
- **Tab / Modal:** Thành phần UI nằm bên trong một route cha, **không** có URL độc lập.
- **Static Policy Pages:** `/privacy.html`, `/terms.html` phục vụ trực tiếp từ `frontend/public/` (hỗ trợ cả khi tắt JS).

---

## 2. Sitemap 1 — Public Routes ([SVG](./01-sitemap-public.svg) · [PNG](./01-sitemap-public.png) · [PDF](./01-sitemap-public.pdf))

| Route | Thành phần React | Quyền | Ghi chú |
|---|---|---|---|
| `/` | `user-home` / `guest-home` | Public | Trang chủ, Feed bài viết (`page_size=20`, Xem thêm), `Composer` đăng bài (User), Daily Check-in (`POST /api/v1/aura/check-in`), Shortcut danh mục. |
| `/explore` | `user-explore` / `guest-explore` | Public | Khám phá nhanh (**giới hạn cố định 6 bài trên UI** theo quyết định sản phẩm): Tìm kiếm (`?q=` bài viết & người dùng), lọc danh mục (`?category=`), sắp xếp (`new`/`hot`). |
| `/posts/:postId` | `PostDetailPage` | Public | Chi tiết bài viết (UUID), 6 reaction mặc định & Meme Reaction, `CommentSection` (bình luận & **reply một cấp**), `ShareButton`, `PostMenu` (Sửa/Xóa/Bookmark). |
| `/profile/:username`, `/u/:username` | `ProfilePage` | Public | Hồ sơ công khai: Avatar, Bio, Danh hiệu/Cảnh giới/Level, Membership badge, Heatmap hoạt động 53 tuần, Bộ sưu tập Meme/Background, Bài viết công khai (Xem thêm), nút Follow. |
| `/about` | `user-about` / `guest-about` | Public | Giới thiệu nền tảng, Đội ngũ phát triển, Card Mã nguồn mở (GitHub + MIT License). |
| `/rank` | `MaintenancePage` | Public | **Placeholder** (hiện màn hình bảo trì; Backend API `GET /api/v1/leaderboard` đã có). |
| `/login` | `login` (`LucianLoginForm`) | Guest-only | Đăng nhập tài khoản + Google Sign-In (`POST /api/v1/auth/google/login`, `/onboarding`, `/link`). Query `?pending_verification` mở `PendingVerificationScreen`. |
| `/register` | `register` (`LucianRegisterForm`) | Guest-only | Đăng ký tài khoản. Query `?pending_verification` mở `PendingVerificationScreen`. |
| `/forgot-password` | `ForgotPasswordPage` | Public | Gửi yêu cầu email đặt lại mật khẩu. |
| `/reset-password` | `ResetPasswordPage` | Public | Đặt lại mật khẩu mới theo token email. |
| `/verify-email` | `VerifyEmailPage` | Public | Xác minh token kích hoạt tài khoản hoặc gửi lại email xác minh. |
| `*` (Unknown / 404) | `ErrorPage (404)` | Public | Trang báo lỗi không tìm thấy đường dẫn. |

---

## 3. Sitemap 2 — Account Routes ([SVG](./01-sitemap-account.svg) · [PNG](./01-sitemap-account.png) · [PDF](./01-sitemap-account.pdf))

Tất cả route dưới đây nằm trong `PROTECTED_PATHS` (`auth-routing.js`); Guest sẽ bị redirect sang `/login?next=...`.

| Route | Thành phần React | Thành phần / Modal nội bộ |
|---|---|---|
| `/profile` | `ProfilePage` | Hồ sơ cá nhân: Thống kê Bài viết/Bình luận/Followers, Tiến trình Aura (`GET /api/v1/aura/progress`), Bộ sưu tập Meme & Background sở hữu, Heatmap 53 tuần, Danh sách bài viết công khai · **Panel/Modal:** Chỉnh sửa hồ sơ (`display_name`, `bio`, `birth_year`, `address`, `phone`) & Đổi mật khẩu (`PUT /api/v1/users/me/password`). |
| `/vault` | `VaultPage` | Bảo Khố V1 (`POST /api/v1/vault/cases/{case_id}/open`): Chuyển đổi Rương Meme / Rương Background, chế độ xem `catalog` / `inventory` (`/inventory/me`), modal Tỷ lệ rơi (Odds) & Trang bị (`PUT /api/v1/inventory/equipment/{slot_kind}`). |
| `/contact` | `ContactPage` | Form gửi liên hệ tới Quản trị viên (`POST /api/v1/contact`). |
| `/premium` | `PremiumPage` | Bảng gói Free, Aura Plus (`5 USD/30d`), Aura Prime (`50 USD/365d`). |
| `/premium/checkout` | `PremiumCheckoutPage` | Chọn phương thức **PayPal Sandbox** (`/init-paypal`, `/capture`) hoặc **VNPay Sandbox / Thẻ mô phỏng** (`/simulate`, `PaymentModal081`). |
| `/premium/history` | `PaymentHistoryPage` | Danh sách đơn hàng cá nhân (`GET /api/v1/premium/orders`: filter `status`, search `q`, pagination), nút Resume pending (< 1 giờ) & tạo Biên lai PDF A4 client-side (`receipt-pdf.js`). |
| *(Global Header)* | `NotificationsDropdown` | **Dropdown trên Header (`SiteShell`):** Hộp thư thông báo cá nhân (`type`: `reaction`, `comment`, `moderation`, `announcement`, `follow`), đánh dấu đã đọc & xóa. |

---

## 4. Sitemap 3 — Admin Routes ([SVG](./01-sitemap-admin.svg) · [PNG](./01-sitemap-admin.png) · [PDF](./01-sitemap-admin.pdf))

Yêu cầu `canAdmin(user)` (`ADMIN` role); tài khoản không đủ quyền tại `/admin` hoặc `/admin/contacts` trên `main.jsx` sẽ nhận `ErrorPage (404)`.

| Route | Thành phần React | Hệ thống Tab / Subtab & Modal nội bộ |
|---|---|---|
| `/admin` | `AdminPage` | **6 Tab chính (`sections`) / 10 Subtab (`resource`):**<br>• `overview`: Thống kê thành viên & khách trực tuyến (cửa sổ 90s, `/api/v1/admin/presence`).<br>• `users`: Danh sách user + Modal tạo `USER`, phân quyền role (`PUT /admin/users/{id}/roles`), khóa/mở/xóa mềm/khôi phục (30 ngày).<br>• `content` → `posts`, `comments`, `categories`: Kiểm duyệt bài viết/bình luận (ẩn/hiện/sửa/xóa + lý do), CRUD danh mục.<br>• `contacts` → `contacts`: Triage tin nhắn liên hệ (`new` / `in_review` / `resolved`).<br>• `moderation` → `audit-logs`, `assets`, `orders`: Nhật ký kiểm toán; duyệt/ngừng lưu hành (`archive`)/khôi phục (`restore`)/xóa vĩnh viễn tombstone (`assets`); tra cứu đơn hội viên & xem trước PDF (`GET /admin/orders/{id}/receipt.pdf`).<br>• `notifications` → `announcements`: Soạn nháp, phát và thu hồi thông báo hệ thống. |
| `/admin/contacts` | `ContactInbox` | Route riêng xem danh sách liên hệ có phân trang và cập nhật trạng thái (`new` / `in_review` / `resolved`). |
