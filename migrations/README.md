# AUTOFRAG Supabase Migrations & Security Documentation

Apply migrations in order (`001` through `011`) via the Supabase SQL Editor or Supabase CLI (`supabase db push`).

## Migration Index

| File | Purpose |
| --- | --- |
| `001_identity_and_audit.sql` | `pgcrypto`, `set_updated_at()`, `profiles`, `handle_new_user()`, `addresses`, `admin_roles`, `is_admin()`, and `audit_logs`. |
| `002_catalog_and_inventory.sql` | `categories`, `collections`, `products`, `product_variants`, `product_images`, `fragrance_notes`, `product_notes`, `inventory`, and `inventory_movements`. |
| `003_carts_and_wishlists.sql` | `carts`, `cart_items`, `wishlists`, and `wishlist_items`. |
| `004_orders_payments_coupons.sql` | `coupons`, `orders`, `order_items`, `coupon_redemptions`, `payments`, `payment_events`, and `shipment_events`. |
| `005_engagement_and_cms.sql` | `reviews`, `newsletter_subscribers`, `contact_messages`, `site_settings`, and `homepage_banners`. |
| `006_rls_storage_and_rpcs.sql` | Transactional RPCs (`create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`), RLS policies on all 29 tables, and storage buckets/policies. |
| `007_supabase_grants.sql` | PostgREST role grants (`anon`, `authenticated`, `service_role`) and schema cache reload. |
| `008_fix_legacy_orders_columns.sql` | Drops legacy `NOT NULL` constraints on `orders.total_amount` / `orders.shipping_address` and keeps them synced via trigger. |
| `009_fix_legacy_orders_status_check.sql` | Aligns `orders_status_check` with full lifecycle (`pending`, `confirmed`, `packed`, `paid`, `shipped`, `delivered`, `cancelled`, `refunded`). |
| `010_production_hardening.sql` | Restricts transactional RPC `EXECUTE` to `service_role`, hardens `is_admin()` against admin enumeration, hardens `create_order_atomic` / `verify_payment_atomic` / `cancel_order_atomic` (deterministic locks, replay/cancelled guards, coupon window/per-customer limits, coupon restoration on cancel, valid `order_deduct` reason), and adds missing indexes. |
| `011_reviews_and_product_archive.sql` | Allows guest storefront reviews (`reviews.user_id` nullable, `reviewer_name`, `reviewer_email`, partial unique index on `(product_id, lower(reviewer_email))`) and adds `products.is_archived` + index. |

## Entity Relationship Summary

- **Identity & Access**: `auth.users` → `profiles` (1:1 via trigger `handle_new_user`), `profiles` → `addresses` (1:N), `profiles` → `admin_roles` (1:0..1, authoritative RBAC), `audit_logs` (immutable admin action trail).
- **Catalogue & Stock**: `categories` / `collections` → `products` (1:N) → `product_variants` (1:N), `product_images` (1:N), `product_notes` (N:M with `fragrance_notes` across `top`/`heart`/`base` layers). Each `product_variants` row has a 1:1 `inventory` row and 1:N `inventory_movements` ledger.
- **Shopping State**: `carts` (owned by either `user_id` or HTTP-only `guest_token`) → `cart_items` (N:1 `product_variants`); `wishlists` (1:1 `profiles`) → `wishlist_items` (N:M `products`).
- **Orders & Payments**: `orders` → `order_items` (immutable snapshot of `product_name`, `sku`, `size_label`, `unit_price`, `quantity`), `payments` (1:N), `payment_events` (idempotent by `event_id`), `shipment_events` (status & tracking timeline), `coupons` → `coupon_redemptions`.
- **Engagement & CMS**: `reviews`, `newsletter_subscribers`, `contact_messages`, `site_settings`, `homepage_banners`.

## RLS & Server Security Model

1. **RLS is enabled on all 29 tables** in `006_rls_storage_and_rpcs.sql`.
2. **Public access** is restricted to published products, active variants/images/categories/collections, fragrance notes, approved reviews, active banners, and public `site_settings`.
3. **Customer access** is strictly scoped to `auth.uid() = user_id`. Customers cannot update order totals, payment statuses, inventory, or `admin_roles`.
4. **Admin privileges** live solely in `public.admin_roles` (`super_admin`, `manager`, `support`) and are never read from customer-editable metadata.
5. **Storage buckets** (`product-images`, `brand-assets`) permit public `SELECT` and restrict `INSERT`/`UPDATE`/`DELETE` to admins (`public.is_admin()`).
6. **Transactional RPCs** (`create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`) use row locks (`FOR UPDATE`) and idempotency keys to prevent overselling and duplicate payment captures.
7. Because the Flask backend uses `SUPABASE_SERVICE_ROLE_KEY` for server-side workflows and guest carts, equivalent user ownership and `@admin_required` checks are enforced in Flask middleware (`app/middleware/auth.py`).
