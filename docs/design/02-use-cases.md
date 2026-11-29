# AuraMeme — Use Case Specifications (UML 2.5)

**Sơ đồ đính kèm (Canonical `.svg` + `.png` + `.pdf`):**
- Guest: [`02-usecase-guest.svg`](./02-usecase-guest.svg) · [PNG](./02-usecase-guest.png) · [PDF](./02-usecase-guest.pdf)
- User: [`02-usecase-user.svg`](./02-usecase-user.svg) · [PNG](./02-usecase-user.png) · [PDF](./02-usecase-user.pdf)
- Admin: [`02-usecase-admin.svg`](./02-usecase-admin.svg) · [PNG](./02-usecase-admin.png) · [PDF](./02-usecase-admin.pdf)

> **Quy ước UML & Chỉnh sửa sơ đồ:** Tệp `.svg` là nguồn vector chuẩn duy nhất (chỉnh sửa bằng Inkscape, Figma, Illustrator hoặc VS Code; xuất `.png` 2x DPI và `.pdf` in ấn). Quan hệ `<<include>>` chỉ dùng khi use case cơ sở **bắt buộc** gọi use case con; `<<extend>>` chỉ dùng cho nhánh **tùy chọn/điều kiện**.

---

## 1. Danh mục Use Case trọng tâm

### UC-01: Đăng ký & Xác minh Email
- **Mục tiêu:** Cho phép Guest tạo tài khoản mới (`USER`) và kích hoạt qua liên kết email.
- **Actor chính:** Guest · **Actor phụ:** SMTP Email Service.
- **Trigger:** Người dùng điền form tại `/register` và nhấn Đăng ký.
- **Tiền điều kiện:** Email/username chưa tồn tại trong `users` hoặc `account_verifications` còn hạn; mật khẩu ≥ 12 ký tự.
- **Hậu điều kiện:** Khi bật xác minh SMTP, `POST /api/v1/auth/register` lưu bản ghi chờ tại `account_verifications` (`AccountVerification`, hạn 24h) và gửi email; sau khi `POST /api/v1/auth/verify-email` thành công mới đánh dấu `verified_at` và khởi tạo `users` (`status='active'`), `profiles`, `user_roles(USER)` cùng `user_progress`.
- **Luồng chính:** 1. Lấy CSRF token (`GET /api/v1/auth/csrf`). 2. Gửi `POST /api/v1/auth/register`. 3. Backend validate, hash mật khẩu Argon2id, lưu `AccountVerification` và gửi email qua `email_service.py`. 4. Người dùng mở `/verify-email?token=...` → `POST /api/v1/auth/verify-email`. 5. Hệ thống tạo `User` + `Profile` + `UserRole(USER)` + `UserProgress` và chuyển hướng `/login?verified=1`.
- **Luồng thay thế:** Yêu cầu gửi lại email xác minh (`POST /api/v1/auth/resend-verification`); ở môi trường dev/test tắt bắt buộc SMTP thì `register` tạo thẳng `User`.
- **Ngoại lệ:** Email/username trùng (409), token hết hạn/không hợp lệ (400/404), vượt rate-limit/cooldown 30s (429).
- **Quy tắc nghiệp vụ & Bảo mật:** Không nhận role từ client; token lưu dạng hash SHA-256 (`token_hash`); cấm tạo `ADMIN` qua đăng ký công khai.
- **API & Test:** `POST /api/v1/auth/register`, `POST /api/v1/auth/verify-email`, `POST /api/v1/auth/resend-verification` · `test_auth.py`, `test_task7_google_email_reset.py`.

### UC-02: Đăng nhập, Google OAuth & Quên/Đặt lại mật khẩu
- **Mục tiêu:** Xác thực người dùng và cấp phiên `AuthSession` (`am_session`) an toàn.
- **Actor chính:** Guest · **Actor phụ:** Google Identity, SMTP Email Service.
- **Trigger:** Người dùng gửi form tại `/login`, nhấn Google Sign-In, hoặc dùng `/forgot-password`.
- **Tiền điều kiện:** Tài khoản tồn tại ở trạng thái `active`.
- **Hậu điều kiện:** Cookie `am_session` (`HttpOnly`, `SameSite=Lax`) được thiết lập; bản ghi `auth_sessions` (`AuthSession`) được lưu DB.
- **Luồng chính:** 1. Người dùng nhập username/email + mật khẩu (`POST /api/v1/auth/login`). 2. Backend kiểm tra Argon2id, trạng thái tài khoản, tạo `AuthSession` (idle 30 phút, absolute 12 giờ) và trả `Set-Cookie`.
- **Luồng thay thế:** (a) Google Login: GIS lấy cấu hình từ `GET /api/v1/auth/google/config` → gửi ID Token tới `POST /api/v1/auth/google/login` (nếu user mới mở modal onboarding → `POST /api/v1/auth/google/onboarding`, hoặc liên kết tài khoản qua `POST /api/v1/auth/google/link`) → lưu `user_oauth_identities` (`UserOAuthIdentity`, role `USER`) → cấp session. (b) Quên mật khẩu: `POST /api/v1/auth/forgot-password` tạo `PasswordResetToken` và gửi link → `/reset-password` gọi `POST /api/v1/auth/reset-password` và thu hồi toàn bộ `auth_sessions` cũ.
- **Ngoại lệ:** Sai mật khẩu (401), tài khoản bị khóa/xóa (403), vượt rate-limit (429).
- **API & Test:** `POST /api/v1/auth/login`, `/google/login`, `/google/onboarding`, `/google/link`, `/forgot-password`, `/reset-password` · `test_auth.py`, `test_checkpoint1_google_auth.py`.

### UC-03: Quản lý Hồ sơ & Đổi mật khẩu
- **Mục tiêu:** Cho phép User xem/cập nhật thông tin liên hệ (`display_name`, `bio`, `birth_year`, `address`, `phone`) và đổi mật khẩu.
- **Actor chính:** User.
- **Trigger:** User mở `/profile`, chọn Chỉnh sửa hồ sơ hoặc Đổi mật khẩu.
- **Tiền điều kiện:** Đã đăng nhập (`am_session` hợp lệ) và có CSRF token.
- **Hậu điều kiện:** Bảng `profiles` cập nhật thông tin liên hệ; nếu đổi mật khẩu, `password_hash` đổi và mọi phiên `auth_sessions` khác bị thu hồi trong cùng transaction.
- **Luồng chính:** 1. Gọi `PATCH /api/v1/users/me` với các trường cho phép (`display_name`, `bio`, `birth_year`, `address`, `phone`). 2. Đổi mật khẩu qua `PUT /api/v1/users/me/password` (yêu cầu `current_password` + `new_password`).
- **Ngoại lệ:** `birth_year` vượt năm hiện tại hoặc `< 1900` (422), sai mật khẩu hiện tại (403).
- **API & Test:** `GET/PATCH /api/v1/users/me`, `PUT /api/v1/users/me/password` · `test_account.py`, `test_account_concurrency.py`.

### UC-04: Tìm kiếm, Lọc & Xem Danh sách Bài viết
- **Mục tiêu:** Cho phép Guest/User duyệt, tìm kiếm theo tiêu đề/nội dung, lọc theo danh mục/tác giả, sắp xếp và phân trang bài viết.
- **Actor chính:** Guest, User.
- **Trigger:** Truy cập `/`, `/explore` hoặc nhập từ khóa/chọn bộ lọc.
- **Tiền điều kiện:** Không yêu cầu đăng nhập.
- **Hậu điều kiện:** Hiển thị danh sách bài viết công khai kèm metadata `{page, page_size, total, total_pages}` (trên `/` dùng `page_size=20` có Xem thêm; trên `/explore` giới hạn cố định 6 bài theo quyết định sản phẩm).
- **Luồng chính:** 1. Gọi `GET /api/v1/posts?search=&category=&author=&sort=&page=&page_size=`. 2. Backend chuẩn hóa từ khóa không dấu (`search_text`), đối chiếu `Post.title`, `Post.content`, `User.username`, `Profile.display_name`, `Category.name`/`slug`. 3. Chỉ trả bài `published`, danh mục `active`, tác giả `active`.
- **Ngoại lệ:** Query chứa ký tự null hoặc tham số sai định dạng (422).
- **API & Test:** `GET /api/v1/posts`, `GET /api/v1/categories` · `test_blog.py`, `test_list_controls.py`, `test_h06_notification_search.py`.

### UC-05: Đăng, Sửa, Xóa Bài viết & Upload Ảnh
- **Mục tiêu:** Cho phép User tạo bài blog mới (tùy chọn kèm 1 ảnh), chỉnh sửa hoặc xóa mềm bài viết của chính mình.
- **Actor chính:** User.
- **Trigger:** Nhấn Tạo bài viết trên `/` hoặc Sửa/Xóa trên `PostCard` / `PostDetailPage`.
- **Tiền điều kiện:** Đã đăng nhập, danh mục đích ở trạng thái `active`.
- **Hậu điều kiện:** Bản ghi `posts` được tạo/cập nhật/soft-delete (`deleted`); nếu có ảnh, file lưu tại private media storage và gắn `media_uploads` (`MediaUpload`, `status='ready'`); ghi nhận Aura EXP xã hội theo quy tắc ngày (tối đa 135 EXP/ngày).
- **Luồng chính:** 1. *(Nếu có ảnh `<<extend>>`)* Upload qua `POST /api/v1/media` (kiểm tra magic bytes, ≤ 5 MiB, ≤ 12M px/frame, GIF ≤ 60 frames). 2. Gửi `POST /api/v1/posts` (hoặc `PATCH`/`DELETE /api/v1/posts/{post_id}`).
- **Ngoại lệ:** Ảnh sai định dạng/vượt dung lượng (422), sửa bài người khác hoặc bài đã bị ẩn/xóa (403/404).
- **API & Test:** `POST /api/v1/media`, `POST/PATCH/DELETE /api/v1/posts` · `test_blog.py`, `test_media.py`, `test_own_posts.py`.

### UC-06: Bình luận, Reply một cấp, Reaction, Bookmark & Follow
- **Mục tiêu:** Cho phép User bình luận, trả lời bình luận theo mô hình một cấp, thả reaction (mặc định hoặc Meme Reaction sở hữu), lưu bài viết và theo dõi người dùng.
- **Actor chính:** User.
- **Trigger:** Tương tác dưới bài viết tại `/posts/:id`, Feed hoặc trang Profile.
- **Tiền điều kiện:** Đã đăng nhập, bài viết đang `published` (hoặc tài khoản đích `active` khi follow).
- **Hậu điều kiện:**
  - `Comment`: reply được gắn phẳng **một cấp** dưới bình luận gốc (`parent_comment_id` luôn trỏ root comment, `reply_to_comment_id` & `reply_to_user_id` lưu mục tiêu được trả lời; ràng buộc `(parent_comment_id IS NULL) = (reply_to_comment_id IS NULL)`).
  - `PostReaction` / `CommentReaction`: hỗ trợ **6 reaction mặc định** (`like`, `love`, `laugh`, `fire`, `sad`, `angry` với `meme_asset_id IS NULL`) và **Meme Reaction** (`reaction_type='meme'` bắt buộc có `meme_asset_id` thuộc kho `user_inventory` của chính user, bảo vệ bởi trigger `aurameme_meme_reaction_guard`).
  - `PostBookmark` & `UserFollow`: lưu bài hoặc theo dõi user; tạo `Notification` (`type` thuộc `comment`, `reaction`, `follow`) trong cùng transaction (bỏ qua self-interaction).
- **API & Test:** `POST /api/v1/posts/{post_id}/comments`, `GET /api/v1/comments/{comment_id}/replies`, `PUT/DELETE /api/v1/posts/{post_id}/reactions`, `PUT/DELETE /api/v1/comments/{comment_id}/reactions`, `PUT/DELETE /api/v1/posts/{post_id}/bookmark`, `POST/DELETE /api/v1/users/{username}/follow` · `test_comments.py`, `test_interactions.py`, `test_owned_meme_reactions.py`, `test_h07_social_polish.py`.

### UC-07: Điểm danh & Theo dõi Tiến trình Aura / Cảnh giới
- **Mục tiêu:** Cho phép User điểm danh hằng ngày để nhận +15 Aura gốc và xem tiến trình Cảnh giới (Lv.1–Lv.100).
- **Actor chính:** User.
- **Trigger:** Nhấn nút Điểm danh trên `/` hoặc xem tiến trình tại `/profile`.
- **Tiền điều kiện:** Đã đăng nhập.
- **Hậu điều kiện:** Tạo bản ghi `daily_checkins` theo `(user_id, effective_day)` (mốc `07:00 Asia/Ho_Chi_Minh`), ghi `aura_ledger` (`base_xp=15`, `bonus_xp=0` do `multipliers_enabled=False`), cập nhật `user_progress`.
- **Luồng chính:** 1. Gọi `POST /api/v1/aura/check-in`. 2. Backend khóa tiến trình user, tính `effective_day`, cấp +15 Aura gốc (idempotent: nếu đã điểm danh trong ngày trả trạng thái đã nhận với delta = 0). 3. Đọc tiến trình qua `GET /api/v1/aura/progress`.
- **API & Test:** `POST /api/v1/aura/check-in`, `GET /api/v1/aura/progress`, `GET /api/v1/leaderboard` · `test_checkin.py`, `test_aura_v1_runtime.py`, `test_aura_v1_policy.py`.

### UC-08: Mở Bảo Khố, Kho đồ & Trang bị
- **Mục tiêu:** Cho phép User mở 2 rương Bảo Khố miễn phí (Background / Meme) và trang bị vật phẩm nhận được.
- **Actor chính:** User.
- **Trigger:** Nhấn Mở rương tại `/vault` hoặc chọn Trang bị trong Kho đồ.
- **Tiền điều kiện:** Đã đăng nhập, gửi kèm header `Idempotency-Key` hợp lệ.
- **Hậu điều kiện:** Tạo `case_opens` (`request_key`), `inventory_grants`, tăng `user_inventory.quantity`, cộng +2 EXP (tối đa 100 lượt có thưởng/ngày = 200 EXP/ngày, độc lập trần Social); hoặc cập nhật `user_equipment` (`avatar` / `background`).
- **Luồng chính:** 1. Lấy danh sách rương từ `GET /api/v1/vault/cases`, sau đó gọi `POST /api/v1/vault/cases/{case_id}/open` kèm `Idempotency-Key`. 2. Backend dùng CSPRNG quay theo bảng tỷ lệ cố định (`D=68.9%, C=20%, B=10%, A=1%, S=0.1%`) trong transaction, cấp vật phẩm & EXP. 3. Trang bị qua `PUT /api/v1/inventory/equipment/{slot_kind}`.
- **API & Test:** `GET /api/v1/vault/cases`, `POST /api/v1/vault/cases/{case_id}/open`, `GET /api/v1/inventory/me`, `PUT /api/v1/inventory/equipment/{slot_kind}` · `test_vault_open.py`, `test_inventory.py`, `test_vault_exp_award.py`.

### UC-09: Thanh toán Premium Sandbox & Biên lai PDF
- **Mục tiêu:** Cho phép User nâng cấp Aura Plus / Aura Prime qua cổng Sandbox và nhận/tải biên lai PDF A4.
- **Actor chính:** User · **Actor phụ:** Payment Provider Sandbox (PayPal / VNPay), SMTP Email Service.
- **Trigger:** Chọn gói tại `/premium`, thanh toán tại `/premium/checkout` hoặc xem `/premium/history`.
- **Tiền điều kiện:** Đã đăng nhập.
- **Hậu điều kiện:** Tạo `subscription_orders` (`status='pending'`, hạn 1 giờ); sau khi đối soát thành công (ví dụ PayPal trả `COMPLETED`), đơn chuyển sang **`status='success'`** (ghi `completed_at`), `user_subscriptions` chuyển `status='active'` và cộng hạn (+30 ngày hoặc +365 ngày) đúng 1 lần; gửi email đính kèm PDF (ReportLab) và cho phép tải PDF trên `/premium/history` (`receipt-pdf.js`).
- **Luồng chính:** 1. `POST /api/v1/premium/orders` tạo/tái sử dụng đơn `pending`. 2. Khởi tạo & đối soát PayPal Sandbox (`POST /api/v1/premium/orders/{order_code}/init-paypal`, `/capture`, hoặc `/paypal/webhook`) hay giao dịch mô phỏng (`/simulate`, `/vnpay-return`, `/vnpay-ipn`). 3. Tra cứu tại `/premium/history` (`GET /api/v1/premium/orders`, `/orders/successful`) để tải biên lai PDF A4.
- **Ngoại lệ:** Đơn quá hạn 1 giờ (`expired`), thanh toán lỗi (`failed`), người dùng hủy (`cancelled`).
- **API & Test:** `/api/v1/premium/*`, `GET /api/v1/admin/orders/{order_id}/receipt.pdf` · `test_premium_sandbox.py`, `test_paypal_sandbox.py`, `test_payment_hotfix.py`.

### UC-10: Quản trị Hệ thống, Kiểm duyệt, Vòng đời Asset, Thông báo & Audit
- **Mục tiêu:** Cho phép Admin quản lý người dùng, kiểm duyệt bài viết/bình luận, quản lý danh mục, quản lý vòng đời Asset Bảo Khố, xử lý liên hệ, phát thông báo hệ thống và xem nhật ký kiểm toán.
- **Actor chính:** Admin, Founder (`KHANG_DEV_ID`).
- **Trigger:** Truy cập `/admin` hoặc `/admin/contacts`.
- **Tiền điều kiện:** Tài khoản có role `ADMIN` (riêng quản lý role/Admin thứ 2 và xóa vĩnh viễn Asset chỉ dành cho Founder `KHANG_DEV_ID`).
- **Hậu điều kiện:** Dữ liệu mục tiêu được cập nhật; `admin_audit_logs` (`AdminAuditLog`) bắt buộc ghi nhận (`<<include>>`); tạo `Notification` (`type='moderation'` hoặc `type='announcement'`).
- **Luồng chính:** 1. Duyệt danh sách tại `/admin` (`GET /api/v1/admin/*`). 2. Thực thi mutation: khóa/mở/xóa mềm/khôi phục user (trong 30 ngày), ẩn/hiện/sửa/xóa bài viết/bình luận, CRUD danh mục, duyệt (`approve`)/từ chối (`reject`)/ngừng lưu hành (`archive`)/khôi phục (`action='approve'` từ `archived`) asset qua `PATCH /api/v1/admin/assets/{asset_id}`, xóa vĩnh viễn tombstone từ `archived` qua `DELETE /api/v1/admin/assets/{asset_id}` (không thể khôi phục), phát/thu hồi thông báo (`POST /api/v1/admin/announcements/{id}/publish` | `/withdraw`), xử lý liên hệ (`PATCH /api/v1/admin/contacts/{id}`).
- **Ngoại lệ:** Vi phạm bất biến 2 Admin hoặc chạm Founder (403), xóa vĩnh viễn asset chưa ở trạng thái `archived` (409 `ASSET_NOT_ARCHIVED`), phát lại thông báo đã published (409).
- **API & Test:** `/api/v1/admin/*` · `test_admin_users.py`, `test_admin_posts.py`, `test_admin_roles.py`, `test_h06_asset_lifecycle.py`, `test_notifications.py`.
