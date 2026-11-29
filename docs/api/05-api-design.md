# AuraMeme — API Contract & Sequence Flows (As-Built MVP v1.0.0)

**Hợp đồng OpenAPI:** [`05-openapi.yaml`](./05-openapi.yaml) (tái sinh trực tiếp từ `app.main:app`: **93 paths**, **114 HTTP operations**).

**Sơ đồ Sequence & Data Flow (Canonical `.svg` + `.png` + `.pdf`):**
- `00` API Boundary & Security: [`05-data-flows-00 - API Boundary.svg`](./05-data-flows-00%20-%20API%20Boundary.svg) · [PNG](./05-data-flows-00%20-%20API%20Boundary.png) · [PDF](./05-data-flows-00%20-%20API%20Boundary.pdf)
- `01` Auth, Session, Google Login & Reset: [`05-data-flows-01 - Auth and Session.svg`](./05-data-flows-01%20-%20Auth%20and%20Session.svg) · [PNG](./05-data-flows-01%20-%20Auth%20and%20Session.png) · [PDF](./05-data-flows-01%20-%20Auth%20and%20Session.pdf)
- `02` Posts, Media Upload, 1-Level Reply & Reaction: [`05-data-flows-02 - Posts and Media.svg`](./05-data-flows-02%20-%20Posts%20and%20Media.svg) · [PNG](./05-data-flows-02%20-%20Posts%20and%20Media.png) · [PDF](./05-data-flows-02%20-%20Posts%20and%20Media.pdf)
- `03` Daily Check-in, EXP, Follow & Notifications: [`05-data-flows-03 - Daily Checkin.svg`](./05-data-flows-03%20-%20Daily%20Checkin.svg) · [PNG](./05-data-flows-03%20-%20Daily%20Checkin.png) · [PDF](./05-data-flows-03%20-%20Daily%20Checkin.pdf)
- `04` Vault Opening, Equipment & Premium Sandbox: [`05-data-flows-04 - Vault Opening.svg`](./05-data-flows-04%20-%20Vault%20Opening.svg) · [PNG](./05-data-flows-04%20-%20Vault%20Opening.png) · [PDF](./05-data-flows-04%20-%20Vault%20Opening.pdf)
- `05` Admin Moderation, Audit & Asset Tombstone: [`05-data-flows-05 - Admin and Audit.svg`](./05-data-flows-05%20-%20Admin%20and%20Audit.svg) · [PNG](./05-data-flows-05%20-%20Admin%20and%20Audit.png) · [PDF](./05-data-flows-05%20-%20Admin%20and%20Audit.pdf)

> **Quy ước nguồn sơ đồ:** Tệp `.svg` là canonical vector source duy nhất (chỉnh sửa trực tiếp node/text/connector bằng Inkscape, Figma, Illustrator hoặc VS Code; xuất `.png` 2x DPI và `.pdf` in báo cáo).

---

## 1. Quy ước HTTP, Bảo mật & Quy tắc Nghiệp vụ API

| Chủ đề | Quy tắc thực tế tại Backend |
|---|---|
| **Prefix & Health** | `/api/v1/*` cho nghiệp vụ; `/health` cho health check. |
| **Authentication** | Opaque cookie `am_session` (`AuthSession`, `HttpOnly`, `SameSite=Lax`, `Secure` trên HTTPS); idle 30 phút, absolute 12 giờ. |
| **CSRF & Origin** | `GET /api/v1/auth/csrf` cấp token; mọi `POST/PUT/PATCH/DELETE` yêu cầu `X-CSRF-Token` và kiểm tra `Origin`/`Referer` allowlist. |
| **Error Envelope** | `{error: {code, message, request_id, details?}}` với mã HTTP chuẩn `401`, `403`, `404`, `409`, `422`, `429`, `500`. |
| **Pagination** | `{items: [...], pagination: {page, page_size, total, total_pages}}` (`page >= 1`, `page_size <= 100`; riêng `GET /api/v1/premium/orders` nhận query `limit`). |
| **Idempotency** | Điểm danh `POST /api/v1/aura/check-in` theo `(user_id, effective_day)`; Mở Bảo Khố `POST /api/v1/vault/cases/{case_id}/open` bắt buộc header `Idempotency-Key` (`case_opens.request_key`). |
| **Comment & Reaction** | Bình luận reply **một cấp** (`parent_comment_id` trỏ root comment, `reply_to_comment_id` & `reply_to_user_id`); phân biệt **6 reaction mặc định** (`like`, `love`, `laugh`, `fire`, `sad`, `angry`) với **Meme Reaction** (`reaction_type='meme'` kèm `meme_asset_id` thuộc kho `user_inventory` của user). |
| **Notifications** | `Notification.type` thuộc `reaction`, `comment`, `moderation`, `announcement`, `follow`; `target_type` thuộc `post`, `comment`, `system`, `user`. |
| **Aura & Sandbox** | `GET /api/v1/aura/progress`, `GET /api/v1/leaderboard`; `aura_v1.py` giữ `multipliers_enabled=False`. Đơn hội viên `SubscriptionOrder.status` thuộc `pending`/`success`/`failed`/`cancelled`/`expired` (PayPal `COMPLETED` → `status='success'` + `completed_at`). |
| **Asset Lifecycle** | `PATCH /api/v1/admin/assets/{asset_id}` hỗ trợ `approve`, `reject`, `archive` (ngừng lưu hành) và khôi phục từ `archived` (`action='approve'`); `DELETE /api/v1/admin/assets/{asset_id}` (chỉ Founder, từ `archived`) tạo **permanent-delete tombstone** (`deleted_at != NULL`, không thể khôi phục). |
| **Media Upload** | `multipart/form-data` tại `POST /api/v1/media` (`MediaUpload`): tối đa 5 MiB, 12M px/frame, GIF tối đa 60 frames; bytes lưu ngoài webroot. |

---

## 2. Danh mục Endpoints theo Nhóm nghiệp vụ

### Account (9 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/users` | `searchUsersRoot` | Search Public Users |
| `GET` | `/api/v1/users/me` | `getMe` | Get Me |
| `PATCH` | `/api/v1/users/me` | `updateMe` | Update Me |
| `PUT` | `/api/v1/users/me/password` | `changePassword` | Change Password |
| `GET` | `/api/v1/users/search` | `searchPublicUsers` | Search Public Users |
| `GET` | `/api/v1/users/{username}` | `getPublicUser` | Get Public User |
| `GET` | `/api/v1/users/{username}/activity` | `getPublicUserActivity` | Public User Activity |
| `DELETE` | `/api/v1/users/{username}/follow` | `unfollowUser` | Unfollow User |
| `POST` | `/api/v1/users/{username}/follow` | `followUser` | Follow User |

### Admin (25 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/admin/announcements` | `adminListAnnouncements` | List Admin Announcements |
| `POST` | `/api/v1/admin/announcements` | `adminCreateAnnouncement` | Create Admin Announcement |
| `DELETE` | `/api/v1/admin/announcements/{announcement_id}` | `adminDeleteAnnouncement` | Delete Admin Announcement |
| `PATCH` | `/api/v1/admin/announcements/{announcement_id}` | `adminUpdateAnnouncement` | Update Admin Announcement |
| `POST` | `/api/v1/admin/announcements/{announcement_id}/publish` | `adminPublishAnnouncement` | Publish Admin Announcement |
| `POST` | `/api/v1/admin/announcements/{announcement_id}/withdraw` | `adminWithdrawAnnouncement` | Withdraw Admin Announcement |
| `GET` | `/api/v1/admin/assets` | `adminListAssets` | Assets |
| `POST` | `/api/v1/admin/assets/upload` | `adminUploadAssets` | Admin Upload Assets |
| `DELETE` | `/api/v1/admin/assets/{asset_id}` | `adminPermanentDeleteAsset` | Admin Permanent Delete Asset |
| `PATCH` | `/api/v1/admin/assets/{asset_id}` | `adminUpdateAsset` | Admin Update Asset |
| `GET` | `/api/v1/admin/assets/{asset_id}/media` | `adminReadAssetImage` | Admin Asset Image |
| `GET` | `/api/v1/admin/audit-logs` | `adminListAudit` | List Audit |
| `GET` | `/api/v1/admin/comments` | `adminListComments` | Comments |
| `GET` | `/api/v1/admin/orders` | `adminListOrders` | Orders |
| `GET` | `/api/v1/admin/orders/{order_id}/receipt.pdf` | `adminReadOrderReceiptPdf` | Admin Read Order Receipt Pdf |
| `GET` | `/api/v1/admin/posts` | `adminListPosts` | List Admin Posts |
| `DELETE` | `/api/v1/admin/posts/{post_id}` | `adminDeletePost` | Delete Admin Post |
| `PATCH` | `/api/v1/admin/posts/{post_id}` | `adminModeratePost` | Moderate Post |
| `GET` | `/api/v1/admin/posts/{post_id}/media` | `adminReadPostImage` | Post Image |
| `GET` | `/api/v1/admin/users` | `adminListUsers` | List Users |
| `POST` | `/api/v1/admin/users` | `adminCreateUser` | Create User |
| `DELETE` | `/api/v1/admin/users/{user_id}` | `adminDeleteUser` | Delete User |
| `PATCH` | `/api/v1/admin/users/{user_id}` | `adminSetUserStatus` | Patch User |
| `POST` | `/api/v1/admin/users/{user_id}/restore` | `adminRestoreUser` | Restore User |
| `PUT` | `/api/v1/admin/users/{user_id}/roles` | `adminSetUserRoles` | Set User Roles |

### Aura (10 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `POST` | `/api/v1/aura/check-in` | `dailyCheckin` | Claim |
| `GET` | `/api/v1/aura/progress` | `getAuraProgress` | Progress |
| `GET` | `/api/v1/leaderboard` | `getLeaderboard` | Leaderboard |
| `DELETE` | `/api/v1/posts/{post_id}/bookmark` | `unsavePost` | Unsave Post |
| `PUT` | `/api/v1/posts/{post_id}/bookmark` | `savePost` | Save Post |
| `GET` | `/api/v1/posts/{post_id}/interactions` | `getPostInteractions` | Get Post Interactions |
| `DELETE` | `/api/v1/posts/{post_id}/reactions` | `removeReaction` | Remove Reaction |
| `GET` | `/api/v1/posts/{post_id}/reactions` | `listPostReactions` | List Post Reactions |
| `PUT` | `/api/v1/posts/{post_id}/reactions` | `setReaction` | Set Reaction |
| `GET` | `/api/v1/users/me/bookmarks` | `listSavedPosts` | List Saved Posts |

### Auth (12 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/auth/csrf` | `getCsrf` | Get Csrf |
| `POST` | `/api/v1/auth/forgot-password` | `forgotPassword` | Forgot Password |
| `GET` | `/api/v1/auth/google/config` | `getGoogleAuthConfig` | Get Google Config |
| `POST` | `/api/v1/auth/google/link` | `googleLinkAccount` | Google Link Account |
| `POST` | `/api/v1/auth/google/login` | `googleLogin` | Google Login |
| `POST` | `/api/v1/auth/google/onboarding` | `googleOnboarding` | Google Onboarding |
| `POST` | `/api/v1/auth/login` | `login` | Login |
| `POST` | `/api/v1/auth/logout` | `logout` | Logout |
| `POST` | `/api/v1/auth/register` | `register` | Register |
| `POST` | `/api/v1/auth/resend-verification` | `resendVerification` | Resend Verification |
| `POST` | `/api/v1/auth/reset-password` | `resetPassword` | Reset Password |
| `POST` | `/api/v1/auth/verify-email` | `verifyEmail` | Verify Email |

### Blog (24 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/admin/categories` | `adminListCategories` | Admin List Categories |
| `POST` | `/api/v1/admin/categories` | `adminCreateCategory` | Admin Create Category |
| `DELETE` | `/api/v1/admin/categories/{category_id}` | `adminDeleteCategory` | Admin Delete Category |
| `PATCH` | `/api/v1/admin/categories/{category_id}` | `adminUpdateCategory` | Admin Update Category |
| `DELETE` | `/api/v1/admin/comments/{comment_id}` | `adminDeleteComment` | Admin Delete Comment |
| `PATCH` | `/api/v1/admin/comments/{comment_id}` | `adminModerateComment` | Moderate Comment |
| `GET` | `/api/v1/categories` | `listCategories` | List Categories |
| `DELETE` | `/api/v1/comments/{comment_id}` | `deleteComment` | Delete Comment |
| `GET` | `/api/v1/comments/{comment_id}/interactions` | `getCommentInteractions` | Get Comment Interactions |
| `DELETE` | `/api/v1/comments/{comment_id}/reactions` | `removeCommentReaction` | Remove Comment Reaction |
| `GET` | `/api/v1/comments/{comment_id}/reactions` | `listCommentReactions` | List Comment Reactions |
| `PUT` | `/api/v1/comments/{comment_id}/reactions` | `setCommentReaction` | Set Comment Reaction |
| `GET` | `/api/v1/comments/{comment_id}/replies` | `listCommentReplies` | List Comment Replies |
| `GET` | `/api/v1/posts` | `listPosts` | List Posts |
| `POST` | `/api/v1/posts` | `createPost` | Create Post |
| `DELETE` | `/api/v1/posts/{post_id}` | `deletePost` | Delete Post |
| `GET` | `/api/v1/posts/{post_id}` | `getPost` | Get Post |
| `PATCH` | `/api/v1/posts/{post_id}` | `updatePost` | Update Post |
| `GET` | `/api/v1/posts/{post_id}/comments` | `listComments` | List Comments |
| `POST` | `/api/v1/posts/{post_id}/comments` | `addComment` | Add Comment |
| `GET` | `/api/v1/posts/{post_id}/comments/{comment_id}/locate` | `locateComment` | Locate Comment |
| `GET` | `/api/v1/users/me/posts` | `listOwnPosts` | List Own Posts |
| `GET` | `/api/v1/users/me/posts/{post_id}` | `getOwnPost` | Get Own Post |
| `GET` | `/api/v1/users/{username}/comments` | `listUserComments` | List User Comments |

### Contact (3 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/admin/contacts` | `adminListContacts` | List Contacts |
| `PATCH` | `/api/v1/admin/contacts/{contact_id}` | `adminSetContactStatus` | Set Contact Status |
| `POST` | `/api/v1/contact` | `sendContact` | Send Contact |

### Health (1 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/health` | `health` | Health check (process readiness) |

### Media (2 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `POST` | `/api/v1/media` | `uploadMedia` | Upload Media |
| `GET` | `/api/v1/media/{media_id}` | `getMedia` | Usermedia |

### Notifications (5 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/notifications` | `getNotifications` | Get Notifications |
| `POST` | `/api/v1/notifications/read-all` | `markAllNotificationsRead` | Mark All Read |
| `GET` | `/api/v1/notifications/unread-count` | `getUnreadCount` | Get Unread Count |
| `DELETE` | `/api/v1/notifications/{notification_id}` | `deleteNotification` | Delete Notification |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | `markNotificationRead` | Mark Read |

### Premium Sandbox (11 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/premium/orders` | `listSubscriptionOrders` | List Subscription Orders |
| `POST` | `/api/v1/premium/orders` | `createSubscriptionOrder` | Create Subscription Order |
| `GET` | `/api/v1/premium/orders/successful` | `listSuccessfulOrders` | List Successful Orders |
| `GET` | `/api/v1/premium/orders/{order_code}` | `getSubscriptionOrder` | Get Subscription Order |
| `POST` | `/api/v1/premium/orders/{order_code}/capture` | `captureSubscriptionOrder` | Capture Subscription Order |
| `POST` | `/api/v1/premium/orders/{order_code}/init-paypal` | `initPaypalOrder` | Init Paypal Order |
| `POST` | `/api/v1/premium/orders/{order_code}/simulate` | `simulateSubscriptionOrder` | Simulate Subscription Order |
| `POST` | `/api/v1/premium/paypal/webhook` | `handlePaypalWebhook` | Handle Paypal Webhook |
| `GET` | `/api/v1/premium/status` | `getPremiumStatus` | Get Premium Status |
| `GET` | `/api/v1/premium/vnpay-ipn` | `handleVnpayIpn` | Handle Vnpay Ipn |
| `GET` | `/api/v1/premium/vnpay-return` | `handleVnpayReturn` | Handle Vnpay Return |

### Presence (2 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/admin/presence` | `getAdminPresence` | Admin Presence |
| `POST` | `/api/v1/presence/heartbeat` | `presenceHeartbeat` | Heartbeat |

### Vault (10 operations)

| Method | Endpoint | Operation ID | Mô tả |
|---|---|---|---|
| `GET` | `/api/v1/catalog` | `listCatalog` | Catalog |
| `GET` | `/api/v1/catalog/assets/{asset_id}` | `catalogAsset` | Catalogasset |
| `GET` | `/api/v1/inventory/equipment` | `getEquipment` | Equipment |
| `PUT` | `/api/v1/inventory/equipment/{slot_kind}` | `equipItem` | Equip |
| `GET` | `/api/v1/inventory/me` | `getInventory` | Inventory |
| `GET` | `/api/v1/users/{username}/inventory` | `getPublicUserInventory` | Public User Inventory |
| `GET` | `/api/v1/vault/cases` | `listCases` | List Cases |
| `GET` | `/api/v1/vault/cases/{case_id}` | `getCase` | Get Case |
| `POST` | `/api/v1/vault/cases/{case_id}/open` | `openCase` | Open Case |
| `GET` | `/api/v1/vault/opens/by-request` | `getOpenByRequest` | Get Open By Request |
