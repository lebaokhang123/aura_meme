# AuraMeme — Database Design & Data Dictionary (As-Built MVP v1.0.0)

**Cơ sở kiểm chứng:** PostgreSQL 17 cô lập chạy Alembic từ base tới `0021_comment_replies (head)`, đối chiếu 1:1 với `backend/app/models.py` (37 bảng ORM + `alembic_version` = 38 bảng vật lý).

**Sơ đồ ERD & Nguồn chuẩn:**
- ERD Tổng quan & Liên phân hệ (Canonical `.svg` chỉnh sửa bằng Inkscape/Figma/VS Code): [`03-database.svg`](./03-database.svg) · [PNG](./03-database.png) · [PDF](./03-database.pdf)
- Schema chuẩn hóa: [`03-database.dbml`](./03-database.dbml)

> **Ghi chú đối soát As-Built:**
> 1. Bảy bảng thiết kế tương lai từng xuất hiện trong DBML cũ (`asset_generator_stats`, `generator_claims`, `generator_slots`, `membership_plans`, `payment_events`, `subscription_entitlements`, `user_reports`) **không tồn tại** trong migration hay ORM hiện hành và đã được loại bỏ.
> 2. Bảng `wallets` và `wallet_transactions` tồn tại trong schema PostgreSQL/ORM nhưng tại runtime MVP V1, Điểm danh và Bảo Khố hoạt động miễn phí (không tiêu/cấp Khí Vận).
> 3. Bảng `aura_ledger` có sẵn cột `bonus_xp`, `tier_at_event`, `multiplier_at_event`, nhưng chính sách runtime `aura_v1.py` hiện đặt `multipliers_enabled = False` (`bonus_xp = 0`, `multiplier_at_event = 1`).

## 1. Tổng quan Phân hệ & Đối tượng CSDL

| Phân hệ | Số bảng | Danh sách bảng |
|---|---:|---|
| 01 Account, Auth & Identity | 8 | `users`, `profiles`, `roles`, `user_roles`, `auth_sessions`, `account_verifications`, `password_reset_tokens`, `user_oauth_identities` |
| 02 Blog, Media, Social & Contact | 9 | `categories`, `media_uploads`, `posts`, `comments`, `post_reactions`, `comment_reactions`, `post_bookmarks`, `user_follows`, `contact_messages` |
| 03 Notifications | 1 | `notifications` |
| 04 Aura, Progression, Check-in & Wallet | 7 | `reward_policy_versions`, `user_progress`, `aura_ledger`, `daily_checkins`, `aura_reward_events`, `wallets`, `wallet_transactions` |
| 05 Vault, Catalog & Inventory | 9 | `asset_items`, `case_definitions`, `case_loot_tables`, `case_loot_rarities`, `case_pool_items`, `case_opens`, `inventory_grants`, `user_inventory`, `user_equipment` |
| 06 Premium Sandbox & Admin Audit | 3 | `subscription_orders`, `user_subscriptions`, `admin_audit_logs` |
| *(System Metadata)* | 1 | `alembic_version` (quản lý revision migration, không thuộc ERD nghiệp vụ) |

### Trigger Functions (PostgreSQL PL/pgSQL)
- `aurameme_immutable_ledger`: Chặn `UPDATE`/`DELETE` trên `aura_ledger`, `wallet_transactions`, `daily_checkins`, `aura_reward_events`.
- `aurameme_immutable_policy`: Bảo vệ tính bất biến của `reward_policy_versions`.
- `aurameme_odds_guard`: Bảo vệ tính toàn vẹn tỷ lệ `case_loot_tables`, `case_loot_rarities`, `case_pool_items`.
- `aurameme_opening_guard`: Bảo vệ tính bất biến và ràng buộc `case_opens`, `inventory_grants`.
- `aurameme_meme_reaction_guard`: Kiểm tra sở hữu meme reaction trên `post_reactions` & `comment_reactions`.
- `aurameme_equipment_guard`: Kiểm tra quyền sở hữu & hợp lệ slot trên `user_equipment`, `user_inventory`, `asset_items`.

## 2. Data Dictionary chi tiết (37 bảng nghiệp vụ)

### 01 Account, Auth & Identity

#### `users`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `username` | `text` | NN |  |
| `email` | `text` | NN |  |
| `password_hash` | `text` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `deleted_at` | `timestamptz` | NULL |  |
- **CHECK:** `ck_users_deleted_at`; `ck_users_email_normalized`; `ck_users_status`; `ck_users_username_format`

#### `profiles`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `display_name` | `text` | NN |  |
| `birth_year` | `smallint` | NULL |  |
| `address` | `text` | NULL |  |
| `phone` | `text` | NULL |  |
| `bio` | `text` | NULL |  |
| `avatar_media_id` | `uuid` | NULL | FK → `media_uploads.id` (`ON DELETE RESTRICT`) |
| `cover_media_id` | `uuid` | NULL | FK → `media_uploads.id` (`ON DELETE RESTRICT`) |
| `show_streak` | `boolean` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_profiles_birth_year`

#### `roles`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `code` | `text` | NN |  |
| `description` | `text` | NN |  |
- **CHECK:** `ck_roles_code`

#### `user_roles`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `role_id` | `uuid` | NN | PK, FK → `roles.id` (`ON DELETE RESTRICT`) |
| `granted_at` | `timestamptz` | NN |  |

#### `auth_sessions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `token_hash` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `expires_at` | `timestamptz` | NN |  |
| `revoked_at` | `timestamptz` | NULL |  |
- **CHECK:** `ck_auth_sessions_expires_after_created`; `ck_auth_sessions_revoked_after_created`

#### `account_verifications`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `email` | `text` | NN |  |
| `username` | `text` | NN |  |
| `display_name` | `text` | NN |  |
| `password_hash` | `text` | NN |  |
| `token_hash` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `expires_at` | `timestamptz` | NN |  |
| `verified_at` | `timestamptz` | NULL |  |

#### `password_reset_tokens`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `token_hash` | `text` | NN |  |
| `expires_at` | `timestamptz` | NN |  |
| `used_at` | `timestamptz` | NULL |  |
| `created_at` | `timestamptz` | NN |  |

#### `user_oauth_identities`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `provider` | `text` | NN |  |
| `provider_sub` | `text` | NN |  |
| `email` | `text` | NN |  |
| `email_verified` | `boolean` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_user_oauth_identities_provider`

### 02 Blog, Media, Social & Contact

#### `categories`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `slug` | `text` | NN |  |
| `name` | `text` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_categories_name_nonempty`; `ck_categories_slug_normalized`; `ck_categories_status`

#### `media_uploads`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `owner_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `object_key` | `text` | NN |  |
| `mime` | `text` | NN |  |
| `size_bytes` | `bigint` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_media_uploads_mime`; `ck_media_uploads_size_positive`; `ck_media_uploads_status`

#### `posts`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `author_id` | `uuid` | NN | FK → `media_uploads.owner_id` (`ON DELETE RESTRICT`) |
| `category_id` | `uuid` | NN | FK → `categories.id` (`ON DELETE RESTRICT`) |
| `media_id` | `uuid` | NULL | FK → `media_uploads.id` (`ON DELETE RESTRICT`) |
| `title` | `text` | NN |  |
| `content` | `text` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `deleted_at` | `timestamptz` | NULL |  |
- **CHECK:** `ck_posts_content_or_media`; `ck_posts_deleted_at`; `ck_posts_status`; `ck_posts_title_nonempty`

#### `comments`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `post_id` | `uuid` | NN | FK → `posts.id` (`ON DELETE RESTRICT`) |
| `author_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `body` | `text` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `deleted_at` | `timestamptz` | NULL |  |
| `parent_comment_id` | `uuid` | NULL | FK → `comments.id` (`ON DELETE RESTRICT`) |
| `reply_to_comment_id` | `uuid` | NULL | FK → `comments.id` (`ON DELETE RESTRICT`) |
| `reply_to_user_id` | `uuid` | NULL | FK → `users.id` (`ON DELETE SET NULL`) |
- **CHECK:** `ck_comments_body_nonempty`; `ck_comments_deleted_at`; `ck_comments_no_self_parent`; `ck_comments_no_self_reply_to`; `ck_comments_reply_parent_pair`; `ck_comments_status`

#### `post_reactions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `post_id` | `uuid` | NN | PK, FK → `posts.id` (`ON DELETE RESTRICT`) |
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `reaction_type` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `meme_asset_id` | `uuid` | NULL | FK → `user_inventory.asset_id` (`ON DELETE RESTRICT`) |
- **CHECK:** `ck_post_reactions_meme_reference`; `ck_post_reactions_reaction_type`

#### `comment_reactions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `comment_id` | `uuid` | NN | PK, FK → `comments.id` (`ON DELETE RESTRICT`) |
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `reaction_type` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `meme_asset_id` | `uuid` | NULL | FK → `user_inventory.asset_id` (`ON DELETE RESTRICT`) |
- **CHECK:** `ck_comment_reactions_meme_reference`; `ck_comment_reactions_reaction_type`

#### `post_bookmarks`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `post_id` | `uuid` | NN | PK, FK → `posts.id` (`ON DELETE RESTRICT`) |
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `created_at` | `timestamptz` | NN |  |

#### `user_follows`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `follower_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE CASCADE`) |
| `followee_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE CASCADE`) |
| `created_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_user_follows_ck_user_follows_no_self`

#### `contact_messages`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NULL | FK → `users.id` (`ON DELETE RESTRICT`) |
| `name` | `text` | NN |  |
| `email` | `text` | NN |  |
| `subject` | `text` | NN |  |
| `body` | `text` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_contact_messages_fields_nonempty`; `ck_contact_messages_status`

### 03 Notifications

#### `notifications`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `recipient_user_id` | `uuid` | NN | FK → `users.id` (`ON DELETE CASCADE`) |
| `actor_user_id` | `uuid` | NULL | FK → `users.id` (`ON DELETE SET NULL`) |
| `type` | `text` | NN |  |
| `target_type` | `text` | NN |  |
| `target_id` | `uuid` | NULL |  |
| `payload` | `jsonb` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `read_at` | `timestamptz` | NULL |  |
| `dedupe_key` | `text` | NULL |  |
- **CHECK:** `ck_notifications_notification_target_type`; `ck_notifications_notification_type`

### 04 Aura, Progression, Check-in & Wallet

#### `reward_policy_versions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `version` | `integer` | NN |  |
| `config_json` | `jsonb` | NN |  |
| `status` | `text` | NN |  |
| `effective_at` | `timestamptz` | NN |  |
| `created_by` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `created_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_reward_policy_versions_config_object`; `ck_reward_policy_versions_status`; `ck_reward_policy_versions_version`

#### `user_progress`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `aura_xp_earned` | `bigint` | NN |  |
| `aura_xp_bonus` | `bigint` | NN |  |
| `aura_xp_total` | `bigint` | NN |  |
| `level_cached` | `integer` | NN |  |
| `fair_level_cached` | `integer` | NN |  |
| `streak_days` | `integer` | NN |  |
| `last_checkin_day` | `date` | NULL |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_user_progress_progress_bounds`; `ck_user_progress_xp_nonnegative`

#### `aura_ledger`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `event_key` | `text` | NN |  |
| `event_type` | `text` | NN |  |
| `source_actor_id` | `uuid` | NULL | FK → `users.id` (`ON DELETE RESTRICT`) |
| `source_post_id` | `uuid` | NULL | FK → `posts.id` (`ON DELETE RESTRICT`) |
| `source_comment_id` | `uuid` | NULL | FK → `comments.id` (`ON DELETE RESTRICT`) |
| `policy_id` | `uuid` | NN | FK → `reward_policy_versions.id` (`ON DELETE RESTRICT`) |
| `base_xp` | `bigint` | NN |  |
| `bonus_xp` | `bigint` | NN |  |
| `tier_at_event` | `text` | NN |  |
| `multiplier_at_event` | `smallint` | NN |  |
| `reverses_id` | `uuid` | NULL | FK → `aura_ledger.id` (`ON DELETE RESTRICT`) |
| `occurred_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_aura_ledger_deltas`; `ck_aura_ledger_event_type`; `ck_aura_ledger_nonzero`; `ck_aura_ledger_reversal_reference`; `ck_aura_ledger_tier`

#### `daily_checkins`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `effective_day` | `date` | NN | PK |
| `aura_ledger_id` | `uuid` | NN | FK → `aura_ledger.id` (`ON DELETE RESTRICT`) |
| `wallet_transaction_id` | `uuid` | NULL | FK → `wallet_transactions.id` (`ON DELETE RESTRICT`) |
| `claimed_at` | `timestamptz` | NN |  |
| `reward_mode` | `text` | NN |  |
- **CHECK:** `ck_daily_checkins_effective_day`; `ck_daily_checkins_reward_mode`

#### `aura_reward_events`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `event_key` | `text` | NN |  |
| `kind` | `text` | NN |  |
| `actor_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `post_id` | `uuid` | NN | FK → `posts.id` (`ON DELETE RESTRICT`) |
| `comment_id` | `uuid` | NULL | FK → `comments.id` (`ON DELETE RESTRICT`) |
| `policy_id` | `uuid` | NN | FK → `reward_policy_versions.id` (`ON DELETE RESTRICT`) |
| `effective_day` | `date` | NN |  |
| `occurred_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_aura_reward_events_comment_binding`; `ck_aura_reward_events_effective_day`; `ck_aura_reward_events_kind`

#### `wallets`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `khi_van_balance` | `bigint` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_wallets_balance_nonnegative`

#### `wallet_transactions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `wallets.user_id` (`ON DELETE RESTRICT`) |
| `event_key` | `text` | NN |  |
| `delta_khi_van` | `bigint` | NN |  |
| `reason` | `text` | NN |  |
| `policy_id` | `uuid` | NN | FK → `reward_policy_versions.id` (`ON DELETE RESTRICT`) |
| `reverses_id` | `uuid` | NULL | FK → `wallet_transactions.id` (`ON DELETE RESTRICT`) |
| `created_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_wallet_transactions_nonzero`; `ck_wallet_transactions_reason`; `ck_wallet_transactions_reversal_reference`; `ck_wallet_transactions_sign`

### 05 Vault, Catalog & Inventory

#### `asset_items`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `slug` | `text` | NN |  |
| `kind` | `text` | NN |  |
| `collection` | `text` | NN |  |
| `rarity` | `text` | NN |  |
| `media_key` | `text` | NN |  |
| `source_rights` | `jsonb` | NN |  |
| `active` | `boolean` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `display_name` | `text` | NULL |  |
| `effect_key` | `text` | NULL |  |
| `deleted_at` | `timestamptz` | NULL |  |
| `deleted_by` | `uuid` | NULL | FK → `users.id` (`ON DELETE RESTRICT`) |
- **CHECK:** `ck_asset_items_active_rights`; `ck_asset_items_deleted_inactive`; `ck_asset_items_display_name`; `ck_asset_items_effect_key`; `ck_asset_items_kind`; `ck_asset_items_nonempty`; `ck_asset_items_rarity`; `ck_asset_items_rights_object`

#### `case_definitions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `slug` | `text` | NN |  |
| `label` | `text` | NN |  |
| `cost_khi_van` | `bigint` | NN |  |
| `status` | `text` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `runtime_kind` | `text` | NULL |  |
- **CHECK:** `ck_case_definitions_cost_nonnegative`; `ck_case_definitions_nonempty`; `ck_case_definitions_runtime_free`; `ck_case_definitions_runtime_kind`; `ck_case_definitions_status`

#### `case_loot_tables`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `case_id` | `uuid` | NN | FK → `case_definitions.id` (`ON DELETE RESTRICT`) |
| `odds_version` | `integer` | NN |  |
| `band_no` | `smallint` | NN |  |
| `min_earned_xp` | `bigint` | NN |  |
| `max_earned_xp` | `bigint` | NULL |  |
| `policy_id` | `uuid` | NN | FK → `reward_policy_versions.id` (`ON DELETE RESTRICT`) |
| `status` | `text` | NN |  |
| `active_from` | `timestamptz` | NN |  |
| `created_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_case_loot_tables_positive_version_band`; `ck_case_loot_tables_range`; `ck_case_loot_tables_status`

#### `case_loot_rarities`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `loot_table_id` | `uuid` | NN | PK, FK → `case_loot_tables.id` (`ON DELETE RESTRICT`) |
| `rarity` | `text` | NN | PK |
| `weight_bps` | `integer` | NN |  |
- **CHECK:** `ck_case_loot_rarities_rarity`; `ck_case_loot_rarities_weight_bps`

#### `case_pool_items`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `loot_table_id` | `uuid` | NN | PK, FK → `case_loot_rarities.loot_table_id` (`ON DELETE RESTRICT`) |
| `asset_id` | `uuid` | NN | PK, FK → `asset_items.id` (`ON DELETE RESTRICT`) |
| `rarity` | `text` | NN | FK → `case_loot_rarities.rarity` (`ON DELETE RESTRICT`) |
| `item_weight` | `integer` | NN |  |
- **CHECK:** `ck_case_pool_items_item_weight`

#### `case_opens`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `request_key` | `text` | NN |  |
| `case_id` | `uuid` | NN | FK → `case_loot_tables.case_id` (`ON DELETE RESTRICT`) |
| `loot_table_id` | `uuid` | NN | FK → `case_pool_items.loot_table_id` (`ON DELETE RESTRICT`) |
| `reward_asset_id` | `uuid` | NN | FK → `case_pool_items.asset_id` (`ON DELETE RESTRICT`) |
| `earned_xp_at_open` | `bigint` | NN |  |
| `cost_khi_van` | `bigint` | NN |  |
| `wallet_transaction_id` | `uuid` | NULL | FK → `wallet_transactions.id` (`ON DELETE RESTRICT`) |
| `is_daily_free` | `boolean` | NN |  |
| `effective_day` | `date` | NN |  |
| `decision_trace` | `jsonb` | NN |  |
| `created_at` | `timestamptz` | NN |  |
| `reward_rarity` | `text` | NULL |  |
- **CHECK:** `ck_case_opens_debit_required`; `ck_case_opens_effective_day`; `ck_case_opens_free_cost`; `ck_case_opens_nonnegative`; `ck_case_opens_reward_rarity`; `ck_case_opens_trace_object`

#### `inventory_grants`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `case_opens.user_id` (`ON DELETE RESTRICT`) |
| `asset_id` | `uuid` | NN | FK → `user_inventory.asset_id` (`ON DELETE RESTRICT`) |
| `event_key` | `text` | NN |  |
| `quantity` | `integer` | NN |  |
| `source_type` | `text` | NN |  |
| `case_open_id` | `uuid` | NULL | FK → `case_opens.id` (`ON DELETE RESTRICT`) |
| `policy_id` | `uuid` | NN | FK → `reward_policy_versions.id` (`ON DELETE RESTRICT`) |
| `granted_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_inventory_grants_case_reference`; `ck_inventory_grants_quantity_positive`; `ck_inventory_grants_source_type`

#### `user_inventory`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `asset_id` | `uuid` | NN | PK, FK → `asset_items.id` (`ON DELETE RESTRICT`) |
| `quantity` | `integer` | NN |  |
| `acquired_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_user_inventory_quantity_nonnegative`

#### `user_equipment`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `user_id` | `uuid` | NN | PK, FK → `users.id` (`ON DELETE RESTRICT`) |
| `slot_kind` | `text` | NN | PK, FK → `asset_items.kind` (`ON DELETE RESTRICT`) |
| `asset_id` | `uuid` | NN | FK → `user_inventory.asset_id` (`ON DELETE RESTRICT`) |
| `equipped_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_user_equipment_slot_kind`

### 06 Premium Sandbox & Admin Audit

#### `subscription_orders`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `order_code` | `text` | NN |  |
| `user_id` | `uuid` | NN | FK → `users.id` |
| `tier` | `text` | NN |  |
| `duration_days` | `integer` | NN |  |
| `amount_cents` | `integer` | NN |  |
| `amount_vnd` | `bigint` | NN |  |
| `currency` | `text` | NN |  |
| `status` | `text` | NN |  |
| `provider` | `text` | NN |  |
| `provider_txn_id` | `text` | NULL |  |
| `provider_response_code` | `text` | NULL |  |
| `provider_payload` | `jsonb` | NN |  |
| `payment_url` | `text` | NULL |  |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
| `completed_at` | `timestamptz` | NULL |  |
- **CHECK:** `ck_subscription_orders_provider`; `ck_subscription_orders_status`; `ck_subscription_orders_tier`

#### `user_subscriptions`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `user_id` | `uuid` | NN | FK → `users.id` |
| `tier` | `text` | NN |  |
| `status` | `text` | NN |  |
| `starts_at` | `timestamptz` | NN |  |
| `expires_at` | `timestamptz` | NN |  |
| `order_id` | `uuid` | NULL | FK → `subscription_orders.id` |
| `created_at` | `timestamptz` | NN |  |
| `updated_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_user_subscriptions_status`; `ck_user_subscriptions_tier`

#### `admin_audit_logs`
| Cột | Kiểu PostgreSQL | Null | Khóa / Tham chiếu |
|---|---|---|---|
| `id` | `uuid` | NN | PK |
| `actor_id` | `uuid` | NN | FK → `users.id` (`ON DELETE RESTRICT`) |
| `action` | `text` | NN |  |
| `target_type` | `text` | NN |  |
| `target_id` | `text` | NN |  |
| `before_json` | `jsonb` | NULL |  |
| `after_json` | `jsonb` | NULL |  |
| `created_at` | `timestamptz` | NN |  |
- **CHECK:** `ck_admin_audit_logs_identity_nonempty`; `ck_admin_audit_logs_snapshot_present`
