# AuraMeme — Domain Model, Activity & State Machine Specifications

**Nguồn đối chiếu:** [`backend/app/models.py`](../../backend/app/models.py), Schema PostgreSQL 17 (`0021_comment_replies`), và các module dịch vụ tại `backend/app/`.

> **Phân biệt mô hình:**
> - **Domain Model (`04-domain-model.svg`)** thể hiện các thực thể nghiệp vụ cốt lõi, thuộc tính quan trọng, multiplicity và trách nhiệm theo phân hệ — **không** bịa phương thức không tồn tại.
> - **ERD (`03-database.dbml`, `03-database-design.md`)** thể hiện chi tiết 37 bảng vật lý + `alembic_version`, cột, kiểu dữ liệu, PK/FK/UQ/CHECK/Index và 6 trigger PL/pgSQL.

---

## 1. Domain Model theo Phân hệ ([`04-domain-model.svg`](./04-domain-model.svg) · [PNG](./04-domain-model.png) · [PDF](./04-domain-model.pdf))

| Phân hệ | Thực thể chính (ORM Model) | Trách nhiệm & Quan hệ cốt lõi |
|---|---|---|
| **Account & Auth** | `User`, `Profile`, `Role`, `UserRole`, `Session`, `AccountEmailVerification`, `PasswordResetToken`, `GoogleIdentity` | `User` (1–1) `Profile`; `User` (N–N qua `UserRole`) `Role` (`USER`, `ADMIN`); `User` (1–N) `Session` (opaque hash, idle 30m / abs 12h); token xác minh email & reset mật khẩu (SHA-256). |
| **Blog & Social** | `Post`, `Category`, `Comment`, `MediaObject`, `PostReaction`, `CommentReaction`, `Bookmark`, `UserFollow`, `ContactMessage` | `Category` (1–N) `Post`; `User` (1–N) `Post`; `Post` (0..1) `MediaObject`; `Post` (1–N) `Comment` (tự tham chiếu `parent_comment_id` & `reply_to_comment_id` cho reply); 6 loại Meme Reaction, Bookmark, Follow. |
| **Notifications** | `Notification` | `Notification` gắn `recipient_user_id` (N–1 `User`), `actor_user_id` (0..1 `User`), `type` (`social`, `follow`, `moderation`, `announcement`), `dedupe_key` chống trùng. |
| **Aura & Progression** | `AuraLedger`, `UserProgress`, `DailyCheckin`, `AuraRewardEvent`, `RewardPolicyVersion` | `User` (1–1) `UserProgress` (`lifetime_aura`, `social_xp`, `vault_xp`, `level`, `realm`); `DailyCheckin` unique `(user_id, effective_day)` mốc `07:00 Asia/Ho_Chi_Minh`; `AuraLedger` & `AuraRewardEvent` bất biến (trigger PostgreSQL). |
| **Vault & Inventory** | `AssetItem`, `CaseDefinition`, `CaseLootTable`, `CaseLootRarity`, `CasePoolItem`, `CaseOpen`, `InventoryGrant`, `UserInventory`, `UserEquipment` | `CaseDefinition` (`background`, `meme`) gắn `CaseLootTable` & `CaseLootRarity` (tổng tỷ lệ 10.000 bps = 100%); `CaseOpen` + `InventoryGrant` sinh trong cùng transaction, khóa `Idempotency-Key`; `UserInventory` (N–1 `AssetItem`); `UserEquipment` (`avatar`, `background`). |
| **Premium Sandbox** | `SubscriptionOrder`, `UserSubscription` | `User` (1–N) `SubscriptionOrder` (`plus`/`prime`, giá USD cent & VND tham khảo, hạn pending 1 giờ); `User` (0..1) `UserSubscription` (`tier`, `expires_at`). |
| **Admin & Audit** | `AdminAuditLog` | Ghi nhận mọi thao tác quản trị (`actor_user_id`, `action`, `target_type`, `target_id`, `metadata_json`, `created_at`). |

---

## 2. Activity Diagrams ([`04-activity-flows.svg`](./04-activity-flows.svg) · [PNG](./04-activity-flows.png) · [PDF](./04-activity-flows.pdf))

1. **Đăng ký & Xác minh Tài khoản:** Lấy CSRF → `POST /auth/register` → validate & Argon2id hash → lưu `users` + `profiles` + `user_roles(USER)` + `user_progress` + `account_email_verifications` → gửi SMTP email → người dùng mở link `/verify-email?token=...` → `POST /auth/verify-email` → đánh dấu `verified_at` → cho phép đăng nhập.
2. **Đăng bài & Upload Ảnh:** *(Nhánh tùy chọn)* chọn ảnh → `POST /media` (kiểm tra session/CSRF/Origin, magic bytes, ≤ 5 MiB, ≤ 12M px/frame, GIF ≤ 60 frames, lưu bytes ngoài webroot) → `POST /posts` (kiểm tra danh mục `active`, media `ready` & owned) → lưu `posts` → *(nếu `published`)* cộng Social EXP (tối đa 135/ngày).
3. **Kiểm duyệt Bài viết (Admin):** Admin lọc/tìm kiếm tại `/admin` → chọn ẩn/sửa/xóa kèm lý do → `PATCH`/`DELETE /admin/posts/{id}` → khóa row `Post`, cập nhật trạng thái, hoàn tác Aura reward nếu chuyển từ `published` sang `hidden`/`deleted`, ghi `AdminAuditLog`, tạo `Notification(moderation)` cho tác giả trong cùng transaction.
4. **Mở Bảo Khố (Vault Opening):** User chọn rương tại `/vault` → gửi `POST /vault/cases/{slug}/open` kèm `Idempotency-Key` → kiểm tra idempotency → CSPRNG chọn phẩm cấp (`D/C/B/A/S`) & vật phẩm → ghi `case_opens`, `inventory_grants`, tăng `user_inventory.quantity`, cộng +2 EXP (tối đa 100 lượt/ngày = 200 EXP/ngày) trong cùng transaction.
5. **Thanh toán Premium Sandbox:** User chọn gói (`plus`/`prime`) → `POST /premium/orders` (khóa row `User`, tái sử dụng đơn `pending` < 1 giờ hoặc tạo mới) → chọn **PayPal Sandbox** (`init` → redirect → `capture`) hoặc **VNPay Sandbox / Simulated** → đối soát server (`COMPLETED` / `success`, kiểm tra USD/merchant/order_ref) → cộng thời hạn `user_subscriptions` đúng 1 lần → tải biên lai PDF A4.

---

## 3. State Machine Diagrams ([`04-state-machines.svg`](./04-state-machines.svg) · [PNG](./04-state-machines.png) · [PDF](./04-state-machines.pdf))

Các trạng thái và chuyển đổi dưới đây đối chiếu trực tiếp từ CHECK constraints trong PostgreSQL:

| Entity | Trạng thái hợp lệ (DB Constraint) | Chuyển đổi chính & Ràng buộc |
|---|---|---|
| **`User`** | `active`, `locked`, `deleted` | `active` ↔ `locked` (Admin khóa/mở khóa, thu hồi session, đảo ngược thưởng nếu cần); `active`/`locked` → `deleted` (`deleted_at IS NOT NULL`, thu hồi session); `deleted` → `active` (chỉ trong **30 ngày** qua `/restore`). Tài khoản `KHANG_DEV_ID` bất biến. |
| **`Post`** | `draft`, `published`, `hidden`, `deleted` | `draft` ↔ `published` (User xuất bản/lưu nháp); `published` ↔ `hidden` (Admin ẩn/hiện, cập nhật Aura); `draft`/`published`/`hidden` → `deleted` (`deleted_at IS NOT NULL`, không cho sửa sau khi ẩn/xóa bởi Admin). |
| **`Comment`** | `visible`, `hidden`, `deleted` | `visible` ↔ `hidden` (Admin ẩn/hiện); `visible`/`hidden` → `deleted` (`deleted_at IS NOT NULL`, soft-delete bởi chủ sở hữu hoặc Admin). |
| **`AssetItem`** | `active` (`true`/`false`), `deleted_at` (`NULL`/`NOT NULL`), `review_status` (`approved` bắt buộc để `active=true`) | Tạo mới (`active=false`, chờ duyệt) → duyệt `review_status='approved'` → kích hoạt `active=true`; có thể deactivate (`active=false`) hoặc soft-delete (`deleted_at != NULL`, bắt buộc `active=false`, giữ tombstone cho inventory đã sở hữu); khôi phục xóa mềm (`deleted_at=NULL`). |
| **`SubscriptionOrder`** | `pending`, `success`, `failed`, `cancelled`, `expired` | Khởi tạo `pending` (hạn 1 giờ) → `success` (đối soát Sandbox hợp lệ, cộng hạn 1 lần) \| `failed` (thanh toán/đối soát lỗi) \| `cancelled` (người dùng hủy) \| `expired` (quá 1 giờ chưa hoàn tất). |
