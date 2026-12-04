# AUTOFRAG Database Operations Guide

## 1. Schema Overview (29 Application Tables + `schema_migrations`)

AUTOFRAG uses Supabase PostgreSQL with Row-Level Security (RLS) enabled on all 29 application tables, plus `public.schema_migrations` managed by the migration runner.

### Identity & Audit (`001_identity_and_audit.sql`)
1. `profiles` — Customer profile rows synced 1:1 from `auth.users` via `handle_new_user()`.
2. `addresses` — Saved customer shipping/billing addresses.
3. `admin_roles` — Authoritative RBAC table (`super_admin`, `manager`, `support`).
4. `audit_logs` — Immutable administrative action trail (`action`, `entity_type`, `entity_id`, `metadata`, `ip_address`).

### Catalog & Inventory (`002_catalog_and_inventory.sql`)
5. `categories` — Product categories (e.g., Extrait de Parfum, Eau de Parfum).
6. `collections` — Curated fragrance collections.
7. `products` — Core fragrance catalog items (slug, concentration, gender, intensity, publish flag).
8. `product_variants` — Size/SKU/price/MRP variants per product.
9. `product_images` — Ordered gallery image URLs per product.
10. `fragrance_notes` — Master fragrance note definitions.
11. `product_notes` — Many-to-many join between `products` and `fragrance_notes` (`top`, `heart`, `base`).
12. `inventory` — Per-variant `stock_quantity` and `reserved_quantity` (1:1 with `product_variants`).
13. `inventory_movements` — Append-only stock ledger (`order_reserve`, `order_deduct`, `order_release`, `order_cancel`, etc.).

### Carts & Wishlists (`003_carts_and_wishlists.sql`)
14. `carts` — Shopping carts keyed by `user_id` or HTTP-only `guest_token`.
15. `cart_items` — Line items in a cart (`variant_id`, `quantity`).
16. `wishlists` — Customer wishlists.
17. `wishlist_items` — Saved products in a wishlist.

### Orders, Payments & Coupons (`004_orders_payments_coupons.sql`)
18. `coupons` — Discount codes (`percentage`/`fixed`, validity window, `max_redemptions`, `per_customer_limit`).
19. `orders` — Customer orders (`order_number`, `status`, `payment_method`, `payment_status`, totals, `idempotency_key`).
20. `order_items` — Immutable line-item snapshots at purchase time.
21. `coupon_redemptions` — Tracks per-order/per-customer coupon usage.
22. `payments` — Payment gateway records (`razorpay` / `cod`, `razorpay_order_id`, `razorpay_payment_id`, `status`).
23. `payment_events` — Idempotent Razorpay webhook/verification event log (unique `event_id`).
24. `shipment_events` — Order fulfillment & tracking timeline.

### Engagement & CMS (`005_engagement_and_cms.sql`)
25. `reviews` — Moderated product reviews.
26. `newsletter_subscribers` — Newsletter signups.
27. `contact_messages` — Customer contact form submissions.
28. `site_settings` — JSON key-value store for commerce rules, brand profile, policies, FAQs, announcement bar.
29. `homepage_banners` — Configurable storefront hero/promo/editorial/discovery banners.

### Migration Tracking (`app/services/migration_service.py`)
30. `schema_migrations` — Created automatically by `migration_service._ensure_migrations_table()` (`filename`, `checksum`, `applied_at`).

---

## 2. Migrations Index (`001`–`010`)

| Migration | Summary |
|---|---|
| `001_identity_and_audit.sql` | Extensions (`pgcrypto`), `set_updated_at()`, `profiles`, `handle_new_user()`, `addresses`, `admin_roles`, `is_admin()`, `audit_logs`. |
| `002_catalog_and_inventory.sql` | `categories`, `collections`, `products`, `product_variants`, `product_images`, `fragrance_notes`, `product_notes`, `inventory`, `inventory_movements`. |
| `003_carts_and_wishlists.sql` | `carts`, `cart_items`, `wishlists`, `wishlist_items`. |
| `004_orders_payments_coupons.sql` | `coupons`, `orders`, `order_items`, `coupon_redemptions`, `payments`, `payment_events`, `shipment_events`. |
| `005_engagement_and_cms.sql` | `reviews`, `newsletter_subscribers`, `contact_messages`, `site_settings`, `homepage_banners`. |
| `006_rls_storage_and_rpcs.sql` | RLS policies on all 29 tables, storage buckets (`product-images`, `brand-assets`), and transactional RPCs (`create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`). |
| `007_supabase_grants.sql` | PostgREST role grants (`anon`, `authenticated`, `service_role`) and schema cache reload. |
| `008_fix_legacy_orders_columns.sql` | Drops legacy `NOT NULL` constraints on `orders.total_amount` / `orders.shipping_address` and keeps them synced via trigger. |
| `009_fix_legacy_orders_status_check.sql` | Aligns `orders_status_check` with full lifecycle (`pending`, `confirmed`, `packed`, `paid`, `shipped`, `delivered`, `cancelled`, `refunded`). |
| `010_production_hardening.sql` | Revokes RPC `EXECUTE` from `PUBLIC`/`anon`/`authenticated` (restricted to `service_role`), hardens `is_admin()`, hardens `create_order_atomic` / `verify_payment_atomic` / `cancel_order_atomic` (deterministic locks, replay/cancelled guards, coupon window & per-customer limits, coupon restoration on cancel, valid `order_deduct` reason), and adds missing indexes. |

---

## 3. Running Migrations (`scripts/migrate.py`)

[scripts/migrate.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/scripts/migrate.py) delegates to [app/services/migration_service.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/services/migration_service.py):

```bash
# Check applied vs pending migrations
.venv/bin/python scripts/migrate.py --status

# Apply all pending migrations in order (001..010)
.venv/bin/python scripts/migrate.py
```

- Requires a valid direct PostgreSQL `DATABASE_URL` (placeholder passwords are rejected by `_is_valid_db_url()`).
- Uses a PostgreSQL advisory lock (`MIGRATION_LOCK_ID = 847291043`) so concurrent deploys cannot apply the same migration twice.
- Computes SHA-256 checksums for each `.sql` file and records them in `public.schema_migrations`.
- Setting `DATABASE_MIGRATION=true` runs pending migrations at Flask startup if PostgreSQL is reachable.

---

## 4. Backup & Restore Procedures

### Supabase Point-in-Time Recovery (PITR)
- For production Supabase projects with PITR enabled, use **Supabase Dashboard -> Database -> Backups -> Point in Time** to restore to a timestamp immediately prior to a failed migration or incident.

### Logical `pg_dump` / `pg_restore`
Take a custom-format backup before any schema change:

```bash
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" -f "autofrag_backup_$(date +%Y%m%d_%H%M%S).dump"
```

Restore to a target database:

```bash
pg_restore --clean --if-exists --no-owner --no-acl -d "$DATABASE_URL" autofrag_backup_YYYYMMDD_HHMMSS.dump
```

---

## 5. Razorpay Webhook Replay & Reconciliation

Webhook handling lives in `POST /api/v1/payments/razorpay/webhook` ([app/blueprints/payments/routes.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/blueprints/payments/routes.py)) and `process_razorpay_webhook()` ([app/services/order_payment_service.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/services/order_payment_service.py)):

1. **Signature Verification:** Verifies `X-Razorpay-Signature` against raw request bytes using `RAZORPAY_WEBHOOK_SECRET` (HMAC-SHA256, constant-time `hmac.compare_digest`).
2. **Amount & Currency Check:** For `payment.captured` and `order.paid`, compares the webhook payload's `amount` (in paise) and `currency` against the stored `payments` row before committing.
3. **Idempotent Event Key:** Constructs `event_id = "<account_id>:<event_type>:<razorpay_payment_id or created_at>"` and checks/inserts into `public.payment_events`.
4. **Atomic Reconciliation (`verify_payment_atomic`):**
   - If `event_id` already exists in `payment_events`, returns `already_processed: true` with `order_id`, `order_number`, and `status` without double-deducting inventory.
   - If the order was already `cancelled`, returns `already_cancelled: true` without reviving the order.
   - Otherwise marks `payments.status = 'paid'`, `orders.payment_status = 'paid'`, transitions `pending` orders to `confirmed`, deducts `stock_quantity` and `reserved_quantity` atomically, and logs an `inventory_movements` row (`reason = 'order_deduct'`).
5. **Failed Payments:** `payment.failed` events are logged idempotently in `payment_events` and update `payments.status` / `orders.payment_status` to `failed` (only if not already `paid`).
