# AuraMeme — Frontend Sitemap (As-Built MVP v1.0.0)

**Nguồn đối chiếu:** [`frontend/src/main.jsx`](../../frontend/src/main.jsx), [`frontend/src/runtime.js`](../../frontend/src/runtime.js), [`frontend/src/auth-routing.js`](../../frontend/src/auth-routing.js).

## 1. Quy ước phân loại
- **Route hoàn chỉnh:** Đường dẫn URL thực tế trong `isKnownRoute(path)`.
- **Placeholder:** Route tồn tại nhưng hiển thị `MaintenancePage` (`/rank`).
- **Tab / Modal:** Thành phần UI nằm bên trong một route cha, **không** có URL độc lập.
- **Static Policy Pages:** `/privacy.html`, `/terms.html` phục vụ trực tiếp từ `frontend/public/` (hỗ trợ cả khi tắt JS).

---

## 2. Sitemap 1 — Public Routes ([`01-sitemap-public.svg`](./01-sitemap-public.svg) · [PNG](./01-sitemap-public.drawio.png))

| Route | Thành phần React | Quyền | Ghi chú |
|---|---|---|---|
| `/` | `user-home` / `guest-home` | Public | Trang chủ, Feed bài viết, Composer đăng bài (User), Daily Check-in card, Shortcut danh mục. |
| `/explore` | `user-explore` / `guest-explore` | Public | Khám phá bài viết: Tìm kiếm (`?q=`), lọc danh mục (`?category=`), sắp xếp (`created_desc`, `created_asc`, `title_asc`, `reaction_desc`), phân trang. |
| `/posts/:postId` | `PostDetailPage` | Public | Chi tiết bài viết (UUID), Meme Reactions, `CommentSection` (bình luận & reply), `ShareButton`, `PostMenu` (Sửa/Xóa/Bookmark). |
| `/profile/:username`, `/u/:username` | `ProfilePage` | Public | Hồ sơ công khai: Avatar, Bio, Danh hiệu/Cảnh giới/Level, Membership badge, Heatmap hoạt động 53 tuần, Bài viết & Bình luận công khai, nút Follow. |
| `/about` | `user-about` / `guest-about` | Public | Giới thiệu nền tảng, Đội ngũ phát triển, Card Mã nguồn mở (GitHub + MIT License). |
| `/rank` | `MaintenancePage` | Public | **Placeholder** (hiện màn hình bảo trì; Backend API `/api/v1/aura/leaderboard` đã có). |
| `/login` | `login` (`LucianLoginForm`) | Guest-only | Đăng nhập tài khoản + Google Sign-In (`LucianGoogleButton`). Query `?pending_verification` mở `PendingVerificationScreen`. |
| `/register` | `register` (`LucianRegisterForm`) | Guest-only | Đăng ký tài khoản. Query `?pending_verification` mở `PendingVerificationScreen`. |
| `/forgot-password` | `ForgotPasswordPage` | Public | Gửi yêu cầu email đặt lại mật khẩu. |
| `/reset-password` | `ResetPasswordPage` | Public | Đặt lại mật khẩu mới theo token email. |
| `/verify-email` | `VerifyEmailPage` | Public | Xác minh token kích hoạt tài khoản hoặc gửi lại email xác minh. |
| `*` (Unknown / 404) | `ErrorPage (404)` | Public | Trang báo lỗi không tìm thấy đường dẫn. |

---

## 3. Sitemap 2 — Account Routes ([`01-sitemap-account.svg`](./01-sitemap-account.svg) · [PNG](./01-sitemap-account.drawio.png))

Tất cả route dưới đây nằm trong `PROTECTED_PATHS` (`auth-routing.js`); Guest sẽ bị redirect sang `/login?next=...`.

| Route | Thành phần React | Tab / Modal nội bộ |
|---|---|---|
| `/profile` | `ProfilePage` | **Tab:** Bài viết, Bình luận, Đã lưu (Bookmarks), Kho đồ (Inventory) · **Modal:** Chỉnh sửa hồ sơ (`display_name`, `bio`, `birth_year`, `address`, `phone`), Đổi mật khẩu. |
| `/vault` | `VaultPage` | **Tab:** Rương Background, Rương Meme, Kho đồ & Trang bị (Avatar/Background), Chi tiết tỷ lệ rơi (Odds). |
| `/contact` | `ContactPage` | Form gửi liên hệ tới Quản trị viên (`subject`, `message`). |
| `/premium` | `PremiumPage` | Bảng so sánh gói Free, Aura Plus (`5 USD/30d`), Aura Prime (`50 USD/365d`). |
| `/premium/checkout` | `PremiumCheckoutPage` | Chọn cổng thanh toán **PayPal Sandbox** hoặc **VNPay Sandbox** (`PaymentModal081`). |
| `/premium/history` | `PaymentHistoryPage` | Danh sách đơn hàng cá nhân (filter/search/pagination), nút Resume pending & tải Biên lai PDF A4. |
| *(Global Header)* | `NotificationsDropdown` | **Dropdown trên Header (`SiteShell`):** Hộp thư thông báo cá nhân (Social, Follow, Moderation, System Announcement), đánh dấu đã đọc & xóa. |

---

## 4. Sitemap 3 — Admin Routes ([`01-sitemap-admin.svg`](./01-sitemap-admin.svg) · [PNG](./01-sitemap-admin.drawio.png))

Yêu cầu `canAdmin(user)` (`ADMIN` role); tài khoản thường truy cập sẽ nhận `ErrorPage (404)`.

| Route | Thành phần React | Tab / Modal nội bộ |
|---|---|---|
| `/admin` | `AdminPage` | **Các Tab/Subtab:** `overview` (Tổng quan trực tuyến), `users` (Người dùng + Modal tạo USER / phân quyền role / khóa-mở-xóa-khôi phục), `posts` (Bài viết — ẩn/hiện/sửa/xóa + lý do), `comments` (Bình luận — ẩn/hiện/xóa), `categories` (Danh mục — tạo/sửa/ẩn), `assets` (Kho Asset Bảo Khố & vòng đời), `announcements` (Thông báo hệ thống — tạo/phát/thu hồi), `premium` (Tra cứu đơn Premium & xem trước PDF), `audit-logs` (Nhật ký kiểm toán). |
| `/admin/contacts` | `ContactInbox` | Danh sách tin nhắn liên hệ từ người dùng, tìm kiếm, lọc trạng thái, đánh dấu đã xử lý (`resolved`). |
