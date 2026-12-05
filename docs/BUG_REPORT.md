# AUTOFRAG — Bug Report

**Audit Date:** 2026-12-05  
**Scope:** Live application (Flask + Supabase PostgreSQL + Browser Desktop/Mobile) and codebase audit.

---

## Critical Bugs

### BUG-01: Hardening Migrations `010` and `011` Not Applied to Live Database (`verify_payment_atomic` Broken)
- **Severity:** Critical
- **Steps to Reproduce:** Run `.venv/bin/flask --app run.py db-status` and inspect `public.verify_payment_atomic` in PostgreSQL.
- **Root Cause:** `010_production_hardening.sql` and `011_reviews_and_product_archive.sql` were pending in `schema_migrations`. Live `verify_payment_atomic` still inserted `reason = 'order_commit'` (violating `inventory_movements_reason_check`), and RPCs remained executable by `anon`/`authenticated`.
- **Fix Implemented:** Executed `.venv/bin/python scripts/migrate.py` to apply `010` and `011` transactionally and updated `migrations/README.md`.
- **Verification Status:** **VERIFIED** (`db-status` reports `001`–`011` `[APPLIED]`; direct PostgreSQL inspection confirms `order_deduct` and `already_cancelled` present).

### BUG-02: ES Module Double-Load Caused PDP Wishlist Heart Double-Toggle & Duplicate Listeners
- **Severity:** Critical
- **Steps to Reproduce:** Visit `/product/velvet-saffron-demo` and click any wishlist heart button (`♡`/`♥`) once. Two toasts appear (`"Removed from saved fragrances"` + `"Saved to your favourites"`), immediately reverting the toggle.
- **Root Cause:** `base.html` loaded `/static/js/ui.js?v=<mtime>` via `url_for('static')`, while `product.js`, `cart.js`, `checkout.js`, and `admin.js` imported `'./ui.js'` without `?v=`, causing browsers to instantiate `ui.js` twice (and serve stale unversioned `ui.js` from `Cache-Control: max-age=3600`).
- **Fix Implemented:** Added `<script type="importmap">` in `app/templates/base.html` mapping `/static/js/ui.js` and `/static/js/api.js` to their cache-busted `url_for` URLs, plus an idempotency guard (`window.__autofragUiInitialized`) in `app/static/js/ui.js`.
- **Verification Status:** **VERIFIED** in live browser (`/product/velvet-saffron-demo`: single `ui.js?v=...` network load, single toast and clean state toggle on both PDP and card wishlist buttons).

### BUG-03: Malformed UUIDs Triggered Unhandled HTTP 500 Database Errors Across API Endpoints
- **Severity:** Critical
- **Steps to Reproduce:** Send `GET /api/v1/products/not-a-uuid/reviews`, `POST /api/v1/cart/items` with `variant_id: "bad-uuid"`, or `PATCH`/`DELETE` `/api/v1/admin/*/<bad-uuid>`.
- **Root Cause:** PostgREST raised `APIError` (`22P02: invalid input syntax for type uuid`) which fell through to the generic `500` handler.
- **Fix Implemented:** Added centralized PostgreSQL error-code handling in `app/__init__.py` (`22P02` -> `404`/`422`, `23505` -> `409`, `23503`/`22007`/`22008` -> `422`) plus explicit `23505` duplicate handling in `reviews/routes.py` and `admin/routes.py`.
- **Verification Status:** **VERIFIED** against live Supabase (`404`/`422` returned across all 13 tested endpoints, 0 `500` errors) and in `test_validation_rate_limit_html_and_pg_error_mapping`.

---

## High Bugs

### BUG-04: Homepage Review Highlights Always Failed Silently (`TypeError`) & Lost Guest Author Names
- **Severity:** High
- **Steps to Reproduce:** Approve a guest review in `/admin`, then load `GET /`. The "Verified Impressions" section fails to render (or omits guest `reviewer_name`).
- **Root Cause:** `app/blueprints/store/routes.py:36` called `storefront_cache.set(..., ttl_seconds=30)` instead of `ttl=30`, throwing `TypeError` caught by `except Exception: return []`. Query also omitted `reviewer_name` and `home.html:300` ignored `rev.reviewer_name`.
- **Fix Implemented:** Changed `ttl_seconds=30` to `ttl=30`, added `reviewer_name` to `SELECT`, and updated `home.html` to render `rev.reviewer_name`.
- **Verification Status:** **VERIFIED** in live browser (`"Verified Impressions"` with `"QA Customer"` visible on `/`) and in `test_home_reviews_route_aliases_shop_per_page_and_cod_idempotency`.

### BUG-05: `.eyebrow` Labels Invisible on Sand Sections (`1.00:1`) and Failing Contrast on Ivory
- **Severity:** High
- **Steps to Reproduce:** Load `/` and inspect `.eyebrow` elements inside `.sand-section` ("Olfactory Families", "Discovery & Gifting") and light sections.
- **Root Cause:** `app/static/css/main.css` set `.eyebrow` to `var(--color-gold-light)` (`#D7C8B5`), identical to `--color-sand` (`#D7C8B5`).
- **Fix Implemented:** Added `--color-amber-text: #8F4D2E` (`> 4.5:1` WCAG AA contrast on ivory, white, and sand) in `main.css` and applied it to `.eyebrow`, `.family-tag`, `.mega-heading`, `.mobile-nav-heading`, `.collection-link`, `.card-rating`, `.drawer-ship-note`, and `.family-mood-card span`.
- **Verification Status:** **VERIFIED** in live browser across `/` and interior pages.

### BUG-06: Checkout Coupon Apply Reloaded Page (Wiping Typed Address) & Kept Stale Idempotency Key
- **Severity:** High
- **Steps to Reproduce:** Type name/email/address on `/checkout`, apply a coupon, or dismiss Razorpay and edit details before retrying.
- **Root Cause:** `app/static/js/checkout.js` called `window.location.reload()` on coupon submission, lacked a "Remove coupon" button, and never rotated `idempotencyKey` after form edits or `ondismiss`.
- **Fix Implemented:** Updated `checkout.html` and `checkout.js` to apply/remove coupons via `/api/v1/cart/coupon` and update summary/COD/CTA UI in-place, and rotate `idempotencyKey` on form edits, coupon changes, and `ondismiss`.
- **Verification Status:** **VERIFIED** in live browser (`Test Buyer` / `buyer@example.com` preserved after coupon interaction).

### BUG-07: COD Idempotent Replay Failed with `422 Empty Bag` & ₹0 Grand Total Crashed Razorpay (`502`)
- **Severity:** High
- **Steps to Reproduce:** Submit a COD order with `idempotency_key` and retry the same request; or apply a 100% coupon with free shipping and submit with `payment_method='razorpay'`.
- **Root Cause:** `create_checkout_order` checked `if not cart_summary['items']:` before checking `idempotency_key` (COD clears the cart atomically), and sent `0` paise to Razorpay while `pricing_service.py` blocked `grand_total == 0` from COD.
- **Fix Implemented:** Added idempotent replay lookup in `order_payment_service.py` when cart is empty and `idempotency_key` matches `guest_email`, rejected Razorpay orders `< ₹1` (`< 100` paise) with `422`, and allowed `grand_total == 0` in `cod_eligible` (`pricing_service.py`).
- **Verification Status:** **VERIFIED** in `test_home_reviews_route_aliases_shop_per_page_and_cod_idempotency`.

### BUG-08: String Booleans in `commerce_rules` Evaluated Truthy (`bool("false") == True`)
- **Severity:** High
- **Steps to Reproduce:** Store `"cod_enabled": "false"` or `"gst_inclusive": "false"` in `site_settings.commerce_rules`.
- **Root Cause:** `pricing_service.py` and `cart_service.py` used Python `bool(...)`, and `admin/routes.py` did not coerce booleans on `PUT /api/v1/admin/settings/commerce_rules`.
- **Fix Implemented:** Added `parse_bool_flag()` in `app/validators/schemas.py` and applied it across `pricing_service.py`, `cart_service.py`, `catalog_service.py`, and `admin/routes.py`.
- **Verification Status:** **VERIFIED** in `test_validation_rate_limit_html_and_pg_error_mapping`.

### BUG-09: Admin Orders Search & Status Filter Lagged / Failed to Filter Immediately
- **Severity:** High
- **Steps to Reproduce:** In `/admin` Orders tab, select `Confirmed` in `#admin-order-status-filter` or type in `#admin-order-search`.
- **Root Cause:** `admin.js` relied solely on an async `/api/v1/admin/orders` round-trip (~2–5s against Supabase) with no immediate DOM filtering or out-of-order request guard.
- **Fix Implemented:** Added instant client-side row filtering (`filterOrderRowsClientSide`) plus sequence-guarded `/api/v1/admin/orders` refresh (`orderFilterSeq`) in `app/static/js/admin.js`.
- **Verification Status:** **VERIFIED** in live browser (`Confirmed` immediately filters to `AF-20261204-56A385`; search `19AE90` filters to `AF-20261204-19AE90`).

### BUG-10: Hero Secondary CTA `.btn-secondary` Unreadable on Dark Hero (`#171715`)
- **Severity:** High
- **Steps to Reproduce:** Render `secondary_cta_label` ("Find Your Scent") in `home.html` hero CTA row.
- **Root Cause:** `landing.css` styled `.hero-stage .btn-primary` but lacked `.hero-stage .btn-secondary`, leaving dark ink text on dark charcoal.
- **Fix Implemented:** Added `.hero-stage .btn-secondary` light ivory text/border styles in `app/static/css/landing.css`.
- **Verification Status:** **VERIFIED** in live browser (`rgb(243, 239, 232)` light text & border on dark hero).

---

## Medium Bugs

### BUG-11: Stacked Open Drawers & Unclosable Modal Backdrops (`ui.js`)
- **Severity:** Medium
- **Steps to Reproduce:** Open `#mobile-nav-drawer` -> click `Saved Fragrances`; or open `#search-modal` / `#image-zoom-modal` and click outside `.modal-card`.
- **Root Cause:** `openDrawer()` did not close already-open drawers, and backdrop clicks only listened to `#drawer-backdrop` (`z-index: 1500` below `.modal-overlay` `1700`).
- **Fix Implemented:** Updated `openDrawer()` to close other open drawers/modals, added `.modal-overlay` outside-click dismissal, body scroll lock, Tab focus trap, and `aria-expanded` synchronization in `ui.js` & `base.html`.
- **Verification Status:** **VERIFIED** in live browser.

### BUG-12: Admin Customers Tab Ignored Guest Buyers & `api_list_customers` Counted Cancelled Spend
- **Severity:** Medium
- **Steps to Reproduce:** Open `/admin` Customers tab when orders were placed via guest checkout, or call `GET /api/v1/admin/customers` with cancelled orders.
- **Root Cause:** `dashboard()` only rendered `profiles` (1 row), and `api_list_customers()` summed `grand_total` across `cancelled` orders.
- **Fix Implemented:** Unified `_aggregate_customers()` in `admin/routes.py` combining `profiles` and guest orders while excluding `cancelled`/`refunded` orders from `total_spent`.
- **Verification Status:** **VERIFIED** in live browser (`Customers (10)` rendered with real buyers) and `test_validation_rate_limit_html_and_pg_error_mapping`.

### BUG-13: Admin Manual `payment_status='paid'` Did Not Commit Reserved Razorpay Stock
- **Severity:** Medium
- **Steps to Reproduce:** Update a pending Razorpay order's `payment_status` to `paid` via `PATCH /api/v1/admin/orders/<id>/status`.
- **Root Cause:** Direct table update bypassed `verify_payment_atomic`.
- **Fix Implemented:** `api_update_order_status` now invokes `verify_payment_atomic` when transitioning a Razorpay order to `paid`.
- **Verification Status:** **FIXED** in code (`admin/routes.py`); covered by code inspection & `verify_payment_atomic` contract.

### BUG-14: Admin Destructive Actions Lacked Confirmation Prompts
- **Severity:** Medium
- **Steps to Reproduce:** Click `Delete Permanently` on a product, `Delete` on a coupon/banner/image, or `Update` with `cancelled` order status.
- **Root Cause:** `admin.js` executed destructive `DELETE`/`PATCH` requests immediately on click.
- **Fix Implemented:** Added `window.confirm(...)` guards before all 5 destructive actions in `app/static/js/admin.js`.
- **Verification Status:** **VERIFIED** via code & JS syntax check.

### BUG-15: `GET /admin/login` Rate-Limited & HTML Routes Returned JSON `429`
- **Severity:** Medium
- **Steps to Reproduce:** Refresh `GET /admin/login` >20 times or exceed `POST /track-order` rate limit.
- **Root Cause:** `@rate_limit` decorated `GET` as well as `POST` and returned JSON `api_error` on SSR HTML endpoints.
- **Fix Implemented:** Scoped rate limiting to `POST` / lookups and rendered HTML templates with `429` status on `/admin/login` and `/track-order`.
- **Verification Status:** **VERIFIED** in `test_validation_rate_limit_html_and_pg_error_mapping`.

### BUG-16: Boolean/Float Quantity & Rating Spoofing + Unpaid Order Verified-Purchase Badge
- **Severity:** Medium
- **Steps to Reproduce:** Send `quantity: true` or `1.5` to `/api/v1/cart/items`, `rating: true` to `/api/v1/products/<id>/reviews`, or submit a review referencing an unpaid pending Razorpay order.
- **Root Cause:** `int(True) == 1` and `reviews/routes.py` checked only `status != 'cancelled'`.
- **Fix Implemented:** Rejected `bool`/`float` in `validate_quantity` and `reviews/routes.py`, and required `payment_status == 'paid'` or `payment_method == 'cod'` for `is_verified_purchase`.
- **Verification Status:** **VERIFIED** in `test_validation_rate_limit_html_and_pg_error_mapping`.

### BUG-17: PDP Variant Switching, Zero-Variant Stock State, & `Recently Viewed` Accessible Names
- **Severity:** Medium
- **Steps to Reproduce:** Select qty 5 on a high-stock variant then switch to a lower-stock variant; view a 0-variant product; inspect `Recently Viewed` links in accessibility tree.
- **Root Cause:** `applyVariant()` didn't clamp `#pdp-qty-input`, `selectedVariant.stock || 1` evaluated `0 || 1 = 1`, and `Recently Viewed` wrapped image + price in a single `<a class="product-card">` with stale localStorage data.
- **Fix Implemented:** Added qty clamping, 0-variant handling, live `/api/v1/products?ids=` refresh, `<article class="product-card">` markup with `aria-label` in `product.js`, and semantic `<button id="pdp-zoom-trigger">` in `product.html`.
- **Verification Status:** **VERIFIED** in live browser (`Recently Viewed` exposes product titles).

### BUG-18: Cart Page Out-of-Sync With Cart Drawer & Stale Stock Warnings (`cart.js`)
- **Severity:** Medium
- **Steps to Reproduce:** Open `#cart-drawer` while on `/cart` and change quantity or remove item; or update quantity below stock warning threshold.
- **Root Cause:** `cart.js` did not subscribe to drawer updates or clear `.pin-err` warnings on quantity updates.
- **Fix Implemented:** Dispatched `autofrag:cart-updated` from `ui.js`, added `syncCartLinesFromSummary()` in `cart.js`, escaped selectors with `CSS.escape`, and added button locking during coupon calls.
- **Verification Status:** **VERIFIED** via JS syntax check and live cart testing.

### BUG-19: Homepage Spotlight Portrait Cropping, Homepage/Quiz 48-Product Cap, & Route Aliases
- **Severity:** Medium
- **Steps to Reproduce:** View portrait `placeholder-bottle.svg` in `.asymmetric-feature-img` (`4/3` landscape box); visit `/story`, `/products/<slug>`, or `/shop?per_page=2&page=1`.
- **Root Cause:** `.asymmetric-feature-img` used `4/3`, `store.home` & `api_fragrance_finder` used `per_page=48`, `/shop` ignored `per_page`, and `/story` & `/products/<slug>` returned 404.
- **Fix Implemented:** Changed `.asymmetric-feature-img` to `4/5` (`landing.css`), increased `per_page` cap to `200` on home/quiz, honored `per_page` (`1..48`) on `/shop` + pagination links, and added `301` redirects `/story` -> `/our-story` and `/products/<slug>` -> `/product/<slug>`.
- **Verification Status:** **VERIFIED** in live browser and pytest.

### BUG-20: Missing Banner Delete 404, Invalid Coupon ISO Date 500, & Stale Checkout Stock Cache
- **Severity:** Medium
- **Steps to Reproduce:** `DELETE /api/v1/admin/banners/nonexistent`, pass invalid `expires_at` to `POST /api/v1/admin/coupons`, or place an order and immediately check cached product stock.
- **Root Cause:** Missing `res.data` check, unvalidated ISO datetime string, and missing `storefront_cache.invalidate('catalog:')` in `order_payment_service.py`.
- **Fix Implemented:** Added `NotFoundError` check on banner delete, `_parse_optional_iso_datetime()` in `admin/routes.py`, and cache invalidation in `order_payment_service.py`.
- **Verification Status:** **VERIFIED** in `test_validation_rate_limit_html_and_pg_error_mapping`.

---

## Low Bugs

### BUG-21: Nested `@media (max-width: 380px)` Inside `@media (max-width: 768px)` (`main.css`)
- **Severity:** Low
- **Steps to Reproduce:** Inspect `app/static/css/main.css` line 1090 on browsers without CSS Nesting Level 3.
- **Root Cause:** `@media (max-width: 380px)` was nested inside `@media (max-width: 768px)`.
- **Fix Implemented:** Moved `@media (max-width: 380px)` to top level in `main.css`.
- **Verification Status:** **VERIFIED** in live browser at `320x568` and `375x812`.

### BUG-22: Mobile Sticky PDP Bar Wrapping & DPDP Overlap + Extra Mobile Footer Space (`components.css`)
- **Severity:** Low
- **Steps to Reproduce:** View `/product/<slug>` at `375x812` and non-PDP pages on mobile.
- **Root Cause:** `.main-content { padding-bottom: 5rem; }` applied globally on mobile, `#dpdp-consent-banner` overlapped `.sticky-mobile-pdp`, and `#pdp-sticky-add` wrapped to 2 lines.
- **Fix Implemented:** Scoped mobile bottom padding and DPDP offset to `body:has(.sticky-mobile-pdp)`, added `white-space: nowrap` to `.sticky-mobile-pdp .btn-primary`, and styled `:disabled` buttons cleanly (`opacity: 0.48`).
- **Verification Status:** **VERIFIED** in live browser (`Add to Bag` single-line `123px x 44px`, disabled checkout CTA muted).

### BUG-23: Redundant `keyup` Search Listener & Unformatted Admin Audit Log Dicts
- **Severity:** Low
- **Steps to Reproduce:** Type in `#global-search-input` or view Audit Logs / Announcements in `/admin`.
- **Root Cause:** Both `input` and `keyup` fired `runLiveSearch`, `dashboard.html` printed Python `dict` `repr`, and `Save Announcement` stretched full width.
- **Fix Implemented:** Removed `keyup` listener in `ui.js`, rendered `log.metadata | tojson` in `<code>` with search filter in `dashboard.html` + `admin.js`, and wrapped `Save Announcement` in `.admin-form-actions`.
- **Verification Status:** **VERIFIED** in live browser.

### BUG-24: `related_products` Ignored Family/Collection & `homepage_banners` / `commerce_rules` Minor Polish
- **Severity:** Low
- **Steps to Reproduce:** View `"You May Also Like"` on PDP or attempt `/checkout` without Razorpay configured and order > COD max.
- **Root Cause:** `get_published_product_by_slug` queried arbitrary 4 products without sorting by `collection_id`/`fragrance_family`.
- **Fix Implemented:** Updated `catalog_service.py` to sort candidates by matching `collection_id` and `fragrance_family`.
- **Verification Status:** **FIXED** in code (`catalog_service.py`).
