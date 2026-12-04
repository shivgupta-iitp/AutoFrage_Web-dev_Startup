# AUTOFRAG — Production Engineering Audit

**Audit Date:** 2026-12-04  
**Scope:** Full-stack repository inspection (Flask backend, Supabase/PostgreSQL migrations & RPCs, Razorpay payment flows, Jinja2/CSS/JS frontend, security controls, automated tests, and deployment configuration).

---

## 1. Current Architecture

AUTOFRAG is a server-rendered Python/Flask D2C fragrance e-commerce application backed by Supabase (PostgreSQL + Storage) and Razorpay:

- **Application Factory (`app/__init__.py`):** `create_app(config_name, config_overrides)` initializes `Config` (`development`, `testing`, `production`), `ProxyFix`, structured logging, Supabase & Razorpay clients (`app/extensions.py`), optional auto-migrations (`app/services/migration_service.py`), request context (`g.request_id`, CSRF token, guest cart count, public settings), security/CORS headers, centralized error handlers, 9 Flask blueprints, and `/health` + `/health/ready` probes.
- **Blueprints (`app/blueprints/`):**
  1. `store` — SSR storefront (`/`, `/shop`, `/collections/<slug>`, `/products/<slug>`, `/fragrance-finder`, `/track-order`).
  2. `products` — Public catalog API (`/api/v1/products`, `/api/v1/products/facets`, `/api/v1/products/<slug>`, `/api/v1/fragrance-finder/recommend`, `/api/v1/pincodes/<pincode>/check`).
  3. `reviews` — Public product reviews (`GET /api/v1/products/<id>/reviews`).
  4. `cart` — SSR `/cart` + Guest Cart API (`/api/v1/cart`, `/items`, `/coupon`).
  5. `coupons` — Coupon validation (`POST /api/v1/coupons/validate`).
  6. `checkout` — SSR `/checkout`, `/order-confirmation/<order_number>`, `/checkout/payment-failed`, and `POST /api/v1/checkout/orders`.
  7. `payments` — Razorpay verification (`POST /api/v1/payments/razorpay/verify`) and webhook (`POST /api/v1/payments/razorpay/webhook`).
  8. `content` — Static/editorial pages (`/about`, `/story`, `/faq`, `/contact`, `/policies/<slug>`), `/newsletter`, `/robots.txt`, `/sitemap.xml`.
  9. `admin` — Standalone `.env`-authenticated admin console (`/admin/login`, `/admin`, `/api/v1/admin/*`).
- **Database (`migrations/001`–`009`):** 29 PostgreSQL tables with RLS enabled (`006`), PostgREST grants (`007`), legacy compatibility fixes (`008`, `009`), and 3 `SECURITY DEFINER` transactional RPCs (`create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`).

---

## 2. Implementation Status Matrix

| Area | Status | Notes |
|---|---|---|
| Storefront SSR & Catalog | **IMPLEMENTED / TESTED** | Working with 30s TTL cache; silent `per_page=48` cap on home/sitemap/quiz/wishlist. |
| Guest Cart (Signed Cookie) | **IMPLEMENTED / TESTED** | `af_cart_sid` HTTP-only signed cookie; minor `int()` validation bug on non-numeric PATCH qty. |
| Checkout & Server Pricing | **IMPLEMENTED / PARTIAL** | Server-side pricing & GST/shipping work; `idempotent_replay` & Razorpay failure cleanup broken; `per_customer_limit` race condition. |
| Razorpay Payment & Webhook | **IMPLEMENTED / BROKEN IN DB** | HMAC & amount/currency checks exist, but `verify_payment_atomic` uses invalid `reason='order_commit'` (CHECK violation) and breaks on replay. |
| Order Cancellation & Refunds | **PARTIAL / BROKEN** | `cancel_order_atomic` corrupts stock on failed-payment Razorpay orders and doesn't restore coupon redemptions; no Razorpay refund API integration. |
| Admin Dashboard & RBAC | **IMPLEMENTED / TESTED** | Standalone `.env` auth with session rotation; `/admin/logout` vulnerable to GET CSRF; `actor_user_id` always `NULL`. |
| Database RLS & RPC Security | **CRITICAL RISK** | All 29 tables have RLS, but `SECURITY DEFINER` RPCs are callable by `anon`/`authenticated` via PostgREST. |
| Frontend UI/UX & Accessibility | **IMPLEMENTED / NEEDS HARDENING** | Strong design system, but XSS in `landing_motion.js`, broken `data-*` single-quote JSON, missing `.grid-2`, WCAG AA contrast & modal ARIA gaps. |
| Automated Tests & CI | **IMPLEMENTED / NEEDS FIXES** | 25 tests pass in FakeSupabase, but `test_readiness_probe_and_seo_indexing_guard` leaks real DNS calls (70s runtime); COD, cancel, shop filters, rate limits untested. |
| Deployment & Observability | **PARTIAL** | `Procfile` lacks Gunicorn thread/timeout/log flags; in-memory rate limiter is per-worker; plain-text logs. |

---

## 3. Critical & High-Severity Risks

### Critical
1. **`verify_payment_atomic` CHECK Constraint Violation (`migrations/006_rls_storage_and_rpcs.sql:276`):** Inserts `reason = 'order_commit'` into `inventory_movements`, which is rejected by `inventory_movements_reason_check` (`002`). Breaks all Razorpay payment verifications against real PostgreSQL.
2. **Unrestricted `SECURITY DEFINER` RPCs (`migrations/006`, `007`):** `create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`, and `is_admin` are executable by `PUBLIC`/`anon`/`authenticated` via PostgREST.
3. **Broken Idempotency on Payment Verification (`app/services/order_payment_service.py:218`, `migrations/006:231`):** Replay returns `{'already_processed': True}` without `payment_found`/`order_id`, causing `404 NotFoundError` / `KeyError`.
4. **Rate-Limit Bypass via `X-Forwarded-For` (`app/utils/rate_limit.py:54`):** Trusts leftmost `X-Forwarded-For` header instead of `ProxyFix`-validated `request.remote_addr`.
5. **Frontend XSS & Broken `data-*` JSON (`landing_motion.js:183`, `dashboard.html:182`, `home.html:187`, `_product_card.html:33`):** Unescaped `${n.name}` in `innerHTML`, `| safe` on `available_sizes`, and single-quoted `data-*='{{ ... | tojson }}'` broken by apostrophes.
6. **Test Isolation Leakage (`tests/test_production_readiness.py:176`):** Tests leak real `.env` `SUPABASE_URL` DNS lookups, adding ~70s to the test suite.

### High
7. **`cancel_order_atomic` Stock Corruption (`migrations/006:323`):** Cancelling a `failed`-payment Razorpay order increments `stock_quantity` instead of releasing `reserved_quantity`.
8. **Late `verify_payment_atomic` on Cancelled Order (`migrations/006:255`):** Does not guard against `orders.status = 'cancelled'`.
9. **Orphaned Orders & Ignored `idempotent_replay` (`order_payment_service.py:146-189`):** Razorpay config/API failures leave orphaned pending orders with locked stock/coupons; `idempotent_replay` creates duplicate Razorpay orders and `payments` rows.
10. **Coupon `per_customer_limit` & Date Enforcement (`migrations/006:91`, `cart_service.py:290`):** Not enforced atomically in DB; cancellations do not restore coupon redemptions.
11. **Admin Logout GET CSRF (`admin/routes.py:142`):** `/admin/logout` accepts `GET` without CSRF protection.
12. **Missing `.grid-2` CSS, Wishlist/Sitemap `per_page=48` Truncation, Modal ARIA & WCAG AA Contrast Gaps.**
13. **Gunicorn `Procfile` & Untested Journeys (COD, Cancellation, Shop Filters, Pincode, Quiz API, Rate Limiting).**

---

## 4. Prioritized Engineering Backlog

1. **Cycle 2A — Database & Migrations (`migrations/010_production_hardening.sql`):** Fix `verify_payment_atomic`, `cancel_order_atomic`, `create_order_atomic`, revoke `PUBLIC`/`anon`/`authenticated` RPC execute grants, add missing indexes.
2. **Cycle 2B — Backend, Payments & Security:** Fix `order_payment_service.py` idempotency & Razorpay pre-check, fix `rate_limit.py` IP extraction & add missing rate limits, convert `/admin/logout` to POST+CSRF, add CSP header, fix `cart_service.py`/`pricing_service.py` input edge cases, validate admin URLs & settings, record `admin_email` in audit metadata, fix `track_order` GET rate-limiting.
3. **Cycle 2C — Frontend UI/UX, Accessibility, Performance & SEO:** Fix XSS & `data-*` JSON quoting, add `.grid-2` & zoom modal styles, fix WCAG AA contrast & legacy gold tokens, add dialog ARIA/focus management & form labels, fix `per_page=48` truncation in wishlist/recently viewed/sitemap/quiz, add `Organization`/`WebSite` JSON-LD & `og:image`, add loading/disabled states on mutations.
4. **Cycle 2D — QA, Tests & DevOps:** Fix test DNS isolation, add `cancel_order_atomic` to `FakeSupabase`, expand tests to cover all 20 journeys + security/edge cases, harden `Procfile` & `.env.example`, update CI and all required documentation.
