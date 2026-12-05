# AUTOFRAG — Application Audit Report

**Audit Date:** 2026-12-05  
**Repository:** `/Users/shiv/Desktop/create_autofrag.py/autofrag`  
**Live Target Audited:** `http://127.0.0.1:5051` (Flask + Live Supabase PostgreSQL)

---

## 1. Application Architecture

AUTOFRAG is a server-rendered Direct-to-Consumer (D2C) Indian fragrance e-commerce web application built on a guest-first commerce model (no customer account login required for browsing, cart, wishlist, checkout, or order tracking) paired with a standalone session-authenticated Admin Console.

### Architectural Layers
- **Application Factory (`app/__init__.py`):** `create_app(config_name, config_overrides)` initializes environment config (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`), `ProxyFix` (in production), structured logging, Supabase & Razorpay clients (`app/extensions.py`), optional startup migrations (`app/services/migration_service.py`), per-request context (`g.request_id`, CSRF token, admin session, public site settings, nav collections, guest cart count), security & CSP headers, centralized error handlers (including PostgREST `22P02` / `23505` / `23503` mapping), 9 Flask blueprints, and `/health` + `/health/ready` endpoints.
- **Blueprints (`app/blueprints/`):**
  1. `store` — SSR storefront (`/`, `/shop`, `/collections`, `/collections/<slug>`, `/product/<slug>`, `/products/<slug>` redirect alias, `/fragrance-finder`, `/track-order`).
  2. `products` — Public catalog API (`/api/v1/products`, `/api/v1/products/facets`, `/api/v1/products/<slug>`, `/api/v1/pincodes/<pincode>/check`, `/api/v1/fragrance-finder/recommend`).
  3. `reviews` — Public & guest review endpoints (`GET`/`POST /api/v1/products/<product_id>/reviews`).
  4. `cart` — SSR `/cart` and guest cart API (`/api/v1/cart`, `/api/v1/cart/items`, `/api/v1/cart/items/<variant_id>`, `/api/v1/cart/coupon`).
  5. `coupons` — Coupon validation (`POST /api/v1/coupons/validate`).
  6. `checkout` — SSR `/checkout`, `/order-confirmation/<order_number>`, `/checkout/payment-failed`, and `POST /api/v1/checkout/orders`.
  7. `payments` — Razorpay signature verification (`POST /api/v1/payments/razorpay/verify`) and webhook reconciliation (`POST /api/v1/payments/razorpay/webhook`).
  8. `content` — Editorial & compliance pages (`/about`, `/our-story`, `/story` redirect alias, `/faq`, `/contact`, `/policies/<slug>`), `/robots.txt`, `/sitemap.xml`, `/api/v1/newsletter/subscribe`, `/api/v1/contact`.
  9. `admin` — Standalone `.env`-authenticated console (`/admin/login`, `/admin/logout`, `/admin`, `/api/v1/admin/*`).
- **Services (`app/services/`):** `catalog_service.py`, `cart_service.py`, `pricing_service.py`, `order_payment_service.py`, `quiz_service.py`, `content_service.py`, `migration_service.py`.
- **Middleware & Utilities:** `app/middleware/auth.py` (signed `af_cart_sid` guest cookie, standalone admin session, `@admin_required`, `@csrf_protect`), `app/utils/rate_limit.py` (`SlidingWindowLimiter`), `app/utils/cache.py` (`TTLCache`), `app/validators/schemas.py`.

---

## 2. Technologies Used

- **Backend:** Python 3.13, Flask 3.x (`app/`), Gunicorn (`Procfile`), `python-dotenv`, `itsdangerous`
- **Database & Storage:** Supabase (PostgreSQL + PostgREST + Storage) via `supabase-py`, direct migrations via `psycopg` (`migrations/001`–`011`)
- **Payments:** Razorpay Python SDK (`razorpay`) + Razorpay Web Checkout JS + HMAC-SHA256 webhook & signature verification
- **Frontend:** Jinja2 SSR templates, modular Vanilla ES Modules (`app/static/js/*.js` with HTML `<script type="importmap">`), custom CSS design system (`main.css`, `components.css`, `landing.css`)
- **Testing:** `pytest` / `unittest` with `FakeSupabase` in-memory mock (`tests/fake_supabase.py`), Node syntax checks (`node --check`), and live browser E2E verification.

---

## 3. Features Discovered

- **Customer Storefront:** Editorial landing page with animated mist canvas, interactive olfactory pyramid explorer (Top/Heart/Base), featured asymmetric spotlight, discovery sets, verified impressions, newsletter dispatch, and DPDP privacy notice.
- **Discovery & Shop:** Full-text + note search, multi-facet filters (gender, category, collection, family, note, size, price range, in-stock), sorting (featured, popularity, newest, price asc/desc, rating), pagination, and 6-step Fragrance Finder quiz with match scoring & explanations.
- **PDP & Guest Cart/Wishlist:** Dynamic bottle size/SKU/stock switching, gallery zoom modal, Indian 6-digit PIN delivery check, guest review submission (moderated, verified-purchase check), `localStorage` wishlist & recently viewed, slide-out cart/wishlist drawers, server-priced cart & coupon engine, and guest COD/Razorpay checkout + `/track-order`.
- **Admin Console (`/admin`):** KPI overview + low-stock alerts, product/variant/notes/image upload (Supabase Storage) CRUD, archive/unarchive/permanent delete, inventory adjustments, order status/courier/tracking management + cancellation stock/coupon restoration, coupon CRUD, review moderation, customer aggregation (registered + guest), newsletter list, CMS (announcement bar, banners, commerce rules, grievance officer, policy overrides, FAQs), customer messages, and audit logs.

---

## 4. Overall Application Assessment

The core commerce domain logic (server-side `Decimal` pricing, atomic PostgreSQL RPCs, guest cart signed cookie, CSRF protection, and admin console) is well-structured and cleanly separated. However, live testing against the running server and PostgreSQL database revealed critical un-applied migrations (`010` & `011`), frontend ES module cache-busting duplication, CSS WCAG AA contrast defects, malformed UUID 500s, checkout coupon reload/idempotency bugs, and several admin/storefront functional defects—all of which have now been resolved except external launch dependencies (live Razorpay keys, real SKU photography, and multi-worker Redis rate limiting).

---

## 5. Identified Weaknesses & Limitations

1. **In-Memory Single-Process Rate Limiter & Cache:** `SlidingWindowLimiter` (`app/utils/rate_limit.py`) and `TTLCache` (`app/utils/cache.py`) store state in process memory. Under multi-worker Gunicorn (`Procfile`), rate limits and cache invalidations apply per worker rather than globally.
2. **Abandoned Pending Razorpay Orders:** If a customer initiates a Razorpay order and abandons payment without a `payment.failed` cancellation or admin cancel, `inventory.reserved_quantity` and coupon redemptions remain held until manually cancelled by an admin (no scheduled expiry cleanup job exists).
3. **Automated Razorpay Refunds Not Implemented:** Setting order status to `refunded` in `/admin` updates database status, but does not call Razorpay's Refunds API or automatically restock items.
4. **Placeholder Assets & Launch Settings:** `app/static/images/` uses SVG placeholders (`hero-placeholder.svg`, `placeholder-bottle.svg`), and `site_settings.grievance_officer` still holds placeholder legal entity strings until updated in `/admin`.
5. **Retired Customer Account Tables Unused:** `profiles`, `addresses`, `wishlists`, and `wishlist_items` exist in the DB schema while runtime customer routes are strictly guest-first (`user_id=None`).

---

## 6. Security Assessment

- **Authentication & RBAC:** Standalone `.env` admin authentication uses `hmac.compare_digest`, rotates session & CSRF token on login (`_establish_admin_session`), enforces `POST` + CSRF on `/admin/logout`, sets `Cache-Control: no-store` on `/admin*`, and validates safe `/admin` `next` redirects.
- **Database & RPC Hardening:** Migration `010_production_hardening.sql` was verified and applied to live PostgreSQL, revoking `EXECUTE` on `create_order_atomic`, `verify_payment_atomic`, and `cancel_order_atomic` from `PUBLIC`/`anon`/`authenticated` (restricted to `service_role`) and preventing `is_admin(uuid)` enumeration.
- **Input & Error Handling:** PostgREST `22P02` (malformed UUID) and `23505` (unique violations) now return `404`/`422`/`409` instead of leaking unhandled `500`s. Strict boolean/numeric checks reject `bool`/`float` quantity/rating spoofing and string `"false"` truthiness in `commerce_rules`.
- **Headers & Payments:** CSP (`default-src 'self'`), `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, and HTTPS HSTS are enforced. Razorpay signatures and webhook amount/currency are verified server-side.
- **Note on `.env`:** Ensure `SUPABASE_SERVICE_ROLE_KEY` and `SUPABASE_SECRET_KEY` in deployment environments both hold valid secret/service-role credentials (`Config` currently prioritizes `SUPABASE_SECRET_KEY`) and never commit `.env`.

---

## 7. Performance Assessment

- **Storefront Caching:** `TTLCache` (30s TTL) caches `catalog:all_published`, `catalog:facets`, `content:site_settings`, `content:banners`, and `approved_review_highlights` (fixed from `TypeError` bug), avoiding repeated Supabase round-trips.
- **Request Context Overhead:** `/health`, `/health/ready`, `/robots.txt`, and `/sitemap.xml` now bypass unnecessary `site_settings`, `nav_collections`, and `cart_summary` DB calls in `_attach_request_context`.
- **Frontend Asset Loading:** Added `<script type="importmap">` in `base.html` so shared ES modules (`ui.js`, `api.js`) load once from cache-busted `?v=` URLs (`Cache-Control: public, max-age=3600`) instead of double-fetching.
- **Admin Orders Filtering:** Added instant client-side filtering alongside debounced `/api/v1/admin/orders` sync with sequence guards to eliminate perceived lag.
- **Remaining Scale Consideration:** Catalog filtering and admin order/customer dashboards currently aggregate full table fetches in Python; at high SKU/order volumes (thousands of records), move filtering and pagination into SQL/PostgREST queries.
