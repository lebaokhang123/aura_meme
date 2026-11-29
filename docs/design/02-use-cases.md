# AuraMeme — Use Case Specifications (UML 2.5)

**Sơ đồ đính kèm:**
- Guest: [`02-usecase-guest.svg`](./02-usecase-guest.svg) · [PNG](./02-usecase-guest.drawio.png)
- User: [`02-usecase-user.svg`](./02-usecase-user.svg) · [PNG](./02-usecase-user.drawio.png)
- Admin: [`02-usecase-admin.svg`](./02-usecase-admin.svg) · [PNG](./02-usecase-admin.drawio.png)

> **Quy ước UML:** Các quan hệ `<<include>>` chỉ dùng khi use case cơ sở **bắt buộc** gọi use case con trong mọi luồng chính (ví dụ: ghi `AdminAuditLog` khi kiểm duyệt, xác thực CSRF/Session). Quan hệ `<<extend>>` chỉ dùng cho hành vi **tùy chọn/điều kiện** (ví dụ: đính kèm ảnh khi đăng bài, đăng nhập qua Google Identity, khôi phục tài khoản đã xóa).

---

## 1. Danh mục Use Case trọng tâm

### UC-01: Đăng ký & Xác minh Email
- **Mục tiêu:** Cho phép Guest tạo tài khoản mới (`USER`) và kích hoạt qua liên kết email.
- **Actor chính:** Guest · **Actor phụ:** SMTP Email Service.
- **Trigger:** Người dùng điền form tại `/register` và nhấn Đăng ký.
- **Tiền điều kiện:** Email/username chưa tồn tại; mật khẩu ≥ 12 ký tự (Argon2id policy).
- **Hậu điều kiện:** Bản ghi `users` (`status='active'` hoặc chờ xác minh `email_verified_at IS NULL`), `profiles`, `user_roles(USER)`, `user_progress`, và token xác minh 32-byte được tạo; email xác minh được gửi.
- **Luồng chính:** 1. Lấy CSRF token (`GET /api/v1/auth/csrf`). 2. Gửi `POST /api/v1/auth/register`. 3. Backend validate, hash mật khẩu, lưu DB và gửi email qua `email_service.py`. 4. Người dùng mở `/verify-email?token=...` → `POST /api/v1/auth/verify-email`. 5. Hệ thống đánh dấu `email_verified_at` và chuyển hướng `/login?verified=1`.
- **Luồng thay thế:** Yêu cầu gửi lại email xác minh (`POST /api/v1/auth/resend-verification`).
- **Ngoại lệ:** Email/username trùng (409), token hết hạn/không hợp lệ (400/404), vượt rate-limit (429).
- **Quy tắc nghiệp vụ & Bảo mật:** Không nhận role từ client; token lưu dạng hash SHA-256; không cho phép tạo `ADMIN` qua đăng ký công khai.
- **API & Test:** `POST /api/v1/auth/register`, `POST /api/v1/auth/verify-email` · `test_auth.py`, `test_task7_google_email_reset.py`.

### UC-02: Đăng nhập & Đăng nhập Google / Quên mật khẩu
- **Mục tiêu:** Xác thực người dùng và cấp session cookie an toàn.
- **Actor chính:** Guest · **Actor phụ:** Google Identity, SMTP Email Service.
- **Trigger:** Người dùng gửi form tại `/login`, nhấn Google Sign-In, hoặc dùng `/forgot-password`.
- **Tiền điều kiện:** Tài khoản ở trạng thái `active` và đã xác minh email (với đăng nhập mật khẩu).
- **Hậu điều kiện:** Cookie `am_session` (`HttpOnly`, `SameSite=Lax`) được thiết lập; bản ghi `sessions` được lưu DB.
- **Luồng chính:** 1. Người dùng nhập username/email + mật khẩu (`POST /api/v1/auth/login`). 2. Backend kiểm tra Argon2id, trạng thái tài khoản, tạo `sessions` (idle 30 phút, absolute 12 giờ) và trả `Set-Cookie`.
- **Luồng thay thế:** (a) Google Login: GIS trả ID Token → `POST /api/v1/auth/google` kiểm tra JWT với Google Tokeninfo API → tạo/liên kết tài khoản `USER` → cấp session. (b) Quên mật khẩu: `POST /api/v1/auth/forgot-password` gửi link reset → `/reset-password` gọi `POST /api/v1/auth/reset-password` và thu hồi mọi session cũ.
- **Ngoại lệ:** Sai mật khẩu (401), tài khoản bị khóa (403), chưa xác minh email (403), rate-limit (429).
- **API & Test:** `POST /api/v1/auth/login`, `/google`, `/forgot-password`, `/reset-password` · `test_auth.py`, `test_checkpoint1_google_auth.py`.

### UC-03: Quản lý Hồ sơ & Đổi mật khẩu
- **Mục tiêu:** Cho phép User xem/cập nhật thông tin cá nhân (tên hiển thị, bio, năm sinh, địa chỉ, số điện thoại) và đổi mật khẩu.
- **Actor chính:** User.
- **Trigger:** User mở `/profile`, chọn Chỉnh sửa hồ sơ hoặc Đổi mật khẩu.
- **Tiền điều kiện:** Đã đăng nhập (`am_session` hợp lệ) và có CSRF token.
- **Hậu điều kiện:** Bảng `profiles` cập nhật thông tin liên hệ; nếu đổi mật khẩu, `password_hash` đổi và mọi session khác bị thu hồi trong cùng transaction.
- **Luồng chính:** 1. Gọi `PATCH /api/v1/users/me` với các trường cho phép (`display_name`, `bio`, `birth_year`, `address`, `phone`). 2. Đổi mật khẩu qua `PUT /api/v1/users/me/password` (yêu cầu `current_password` + `new_password`).
- **Ngoại lệ:** `birth_year` vượt năm hiện tại hoặc `< 1900` (422), sai mật khẩu hiện tại (403).
- **API & Test:** `GET/PATCH /api/v1/users/me`, `PUT /api/v1/users/me/password` · `test_account.py`, `test_account_concurrency.py`.

### UC-04: Tìm kiếm, Lọc & Xem Danh sách Bài viết
- **Mục tiêu:** Cho phép Guest/User duyệt, tìm kiếm theo tiêu đề/nội dung, lọc theo danh mục/tác giả, sắp xếp và phân trang bài viết.
- **Actor chính:** Guest, User.
- **Trigger:** Truy cập `/`, `/explore` hoặc nhập từ khóa/chọn bộ lọc.
- **Tiền điều kiện:** Không yêu cầu đăng nhập.
- **Hậu điều kiện:** Hiển thị danh sách bài viết công khai kèm metadata phân trang `{page, page_size, total, total_pages}`.
- **Luồng chính:** 1. Gọi `GET /api/v1/posts?search=&category=&author=&sort=&page=&page_size=`. 2. Backend chuẩn hóa từ khóa không dấu (`search_text`), đối chiếu `Post.title`, `Post.content`, `User.username`, `Profile.display_name`, `Category.name`/`slug`. 3. Trả kết quả đã lọc bài `published`, danh mục `active`, tác giả `active`.
- **Ngoại lệ:** Query chứa ký tự null hoặc tham số sai định dạng (422).
- **API & Test:** `GET /api/v1/posts`, `GET /api/v1/categories` · `test_blog.py`, `test_list_controls.py`, `test_h06_notification_search.py`.

### UC-05: Đăng, Sửa, Xóa Bài viết & Upload Ảnh
- **Mục tiêu:** Cho phép User tạo bài blog mới (tùy chọn kèm 1 ảnh), chỉnh sửa hoặc xóa mềm bài viết của chính mình.
- **Actor chính:** User.
- **Trigger:** Nhấn Tạo bài viết trên `/` hoặc Sửa/Xóa trên `PostCard` / `PostDetailPage`.
- **Tiền điều kiện:** Đã đăng nhập, danh mục đích ở trạng thái `active`.
- **Hậu điều kiện:** Bản ghi `posts` được tạo/cập nhật/soft-delete (`deleted`); nếu có ảnh, file lưu tại private media storage và gắn `media_id`; cộng/trừ Aura EXP xã hội theo quy tắc ngày.
- **Luồng chính:** 1. *(Nếu có ảnh `<<extend>>`)* Upload qua `POST /api/v1/media` (kiểm tra magic bytes, ≤ 5 MiB, ≤ 12M px/frame, GIF ≤ 60 frames). 2. Gửi `POST /api/v1/posts` (hoặc `PATCH`/`DELETE /api/v1/posts/{id}`).
- **Ngoại lệ:** Ảnh sai định dạng/vượt dung lượng (422), sửa bài người khác hoặc bài đã bị ẩn (403/404).
- **API & Test:** `POST /api/v1/media`, `POST/PATCH/DELETE /api/v1/posts` · `test_blog.py`, `test_media.py`, `test_own_posts.py`.

### UC-06: Bình luận, Reply, Meme Reaction & Bookmark
- **Mục tiêu:** Cho phép User bình luận, trả lời bình luận (reply), thả 6 loại Meme Reaction và lưu bài viết.
- **Actor chính:** User.
- **Trigger:** Tương tác dưới bài viết tại `/posts/:id` hoặc Feed.
- **Tiền điều kiện:** Đã đăng nhập, bài viết đang `published`.
- **Hậu điều kiện:** Tạo `comments` (có `parent_id` nếu reply), `post_reactions`/`comment_reactions` (hoặc `bookmarks`); ghi `aura_reward_events` (nếu trong trần 135 EXP/ngày) và tạo `notifications` cho chủ sở hữu nội dung trong cùng transaction.
- **Luồng chính:** 1. Gửi `POST /api/v1/posts/{id}/comments` (hoặc `PUT .../reactions`, `PUT .../bookmark`). 2. Backend kiểm tra điều kiện hiển thị, cập nhật DB, tính EXP thưởng và đẩy thông báo (trừ self-interaction).
- **Ngoại lệ:** Bình luận rỗng hoặc parent comment không cùng bài viết (422), reaction không hợp lệ (422).
- **API & Test:** `POST /api/v1/posts/{id}/comments`, `PUT /api/v1/posts/{id}/reactions`, `PUT /api/v1/posts/{id}/bookmark` · `test_comments.py`, `test_interactions.py`, `test_owned_meme_reactions.py`.

### UC-07: Điểm danh & Tích lũy Aura / Cảnh giới
- **Mục tiêu:** Cho phép User điểm danh hằng ngày để nhận +15 Aura gốc và theo dõi tiến trình Cảnh giới (Lv.1–Lv.100).
- **Actor chính:** User.
- **Trigger:** Nhấn nút Điểm danh trên `/` hoặc `/profile`.
- **Tiền điều kiện:** Đã đăng nhập.
- **Hậu điều kiện:** Tạo bản ghi `daily_checkins` theo `effective_day` (mốc `07:00 Asia/Ho_Chi_Minh`), ghi `aura_ledger` (+15 Aura gốc), cập nhật `user_progress`.
- **Luồng chính:** 1. Gọi `POST /api/v1/aura/checkin`. 2. Backend khóa hàng user, xác định `effective_day`, ghi nhận điểm danh (idempotent nếu đã điểm danh trong ngày: trả trạng thái đã điểm danh với delta = 0).
- **API & Test:** `POST /api/v1/aura/checkin`, `GET /api/v1/aura/me` · `test_checkin.py`, `test_aura_v1_runtime.py`.

### UC-08: Mở Bảo Khố, Kho đồ & Trang bị
- **Mục tiêu:** Cho phép User mở 2 rương Bảo Khố miễn phí (Background / Meme) và trang bị vật phẩm nhận được.
- **Actor chính:** User.
- **Trigger:** Nhấn Mở rương tại `/vault` hoặc chọn Trang bị trong Kho đồ.
- **Tiền điều kiện:** Đã đăng nhập, có header `Idempotency-Key` hợp lệ.
- **Hậu điều kiện:** Tạo `case_opens`, `inventory_grants`, tăng `user_inventory.quantity`, cộng +2 EXP (tối đa 100 lượt có thưởng/ngày = 200 EXP/ngày); hoặc cập nhật `user_equipment` khi trang bị.
- **Luồng chính:** 1. Gửi `POST /api/v1/vault/cases/{slug}/open` kèm `Idempotency-Key`. 2. Backend dùng CSPRNG quay theo bảng tỷ lệ cố định (`D=68.9%, C=20%, B=10%, A=1%, S=0.1%`) trong transaction, cấp vật phẩm & EXP. 3. Trang bị qua `PUT /api/v1/inventory/equipment/{slot_kind}`.
- **API & Test:** `POST /api/v1/vault/cases/{slug}/open`, `PUT /api/v1/inventory/equipment/{slot_kind}` · `test_vault_open.py`, `test_inventory.py`, `test_vault_exp_award.py`.

### UC-09: Thanh toán Premium Sandbox & Biên lai PDF
- **Mục tiêu:** Cho phép User nâng cấp Aura Plus / Aura Prime qua cổng Sandbox và tải biên lai PDF A4.
- **Actor chính:** User · **Actor phụ:** Payment Provider Sandbox (PayPal / VNPay), SMTP Email Service.
- **Trigger:** Chọn gói tại `/premium`, thanh toán tại `/premium/checkout` hoặc xem `/premium/history`.
- **Tiền điều kiện:** Đã đăng nhập.
- **Hậu điều kiện:** Tạo `subscription_orders` (hạn pending 1 giờ); sau khi đối soát thành công, đơn chuyển `completed`, `user_subscriptions` được cộng hạn (+30 ngày hoặc +365 ngày) đúng 1 lần, và có thể xuất biên lai PDF / gửi email đính kèm PDF.
- **Luồng chính:** 1. `POST /api/v1/premium/orders` tạo/tái sử dụng đơn pending. 2. Khởi tạo & đối soát PayPal Sandbox (`.../paypal/init`, `.../paypal/capture`) hoặc thẻ mô phỏng (`.../simulate`). 3. Tải lịch sử & xuất biên lai PDF (`GET /api/v1/premium/orders/{code}/receipt-pdf` hoặc tạo PDF client/server).
- **Ngoại lệ:** Đơn hết hạn 1 giờ (`expired`), đối soát thất bại (`failed`), không cho phép nâng/đổi gói trái quy tắc.
- **API & Test:** `/api/v1/premium/orders/*` · `test_premium_sandbox.py`, `test_paypal_sandbox.py`, `test_payment_hotfix.py`.

### UC-10: Quản trị Hệ thống, Kiểm duyệt, Danh mục, Thông báo & Audit
- **Mục tiêu:** Cho phép Admin quản lý người dùng, kiểm duyệt bài viết/bình luận, quản lý danh mục, xử lý liên hệ, phát thông báo hệ thống và tra cứu nhật ký kiểm toán.
- **Actor chính:** Admin, Founder.
- **Trigger:** Truy cập `/admin` hoặc `/admin/contacts`.
- **Tiền điều kiện:** Tài khoản có role `ADMIN` (và `KHANG_DEV_ID` đối với thao tác role/quản lý Admin thứ 2).
- **Hậu điều kiện:** Dữ liệu mục tiêu được cập nhật; `admin_audit_logs` bắt buộc ghi nhận (`<<include>>`); thông báo kiểm duyệt (`moderation`) hoặc `system` được gửi tới người dùng bị ảnh hưởng.
- **Luồng chính:** 1. Duyệt danh sách có tìm kiếm/lọc/sắp xếp/phân trang (`GET /api/v1/admin/*`). 2. Thực thi hành động: khóa/mở/xóa/khôi phục user, ẩn/hiện/sửa/xóa bài viết/bình luận, CRUD danh mục, phát/thu hồi thông báo (`POST .../announcements/{id}/publish`), xử lý liên hệ (`PATCH /api/v1/admin/contacts/{id}`).
- **Ngoại lệ:** Vi phạm bất biến 2 Admin hoặc chạm tài khoản Founder (403), phát lại thông báo đã published (409).
- **API & Test:** `/api/v1/admin/*` · `test_admin_users.py`, `test_admin_posts.py`, `test_admin_roles.py`, `test_notifications.py`.
