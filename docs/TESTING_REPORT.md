# AUTOFRAG — Testing Report

**Test Date:** 2026-12-05  
**Target:** AUTOFRAG Flask Web Application (`http://127.0.0.1:5051` + `tests/`)

---

## 1. Summary Metrics

| Suite / Execution Type | Total Cases | Passed | Failed | Blocked / Conditional |
|---|---|---|---|---|
| Automated Python Suite (`pytest -v`) | 37 | 37 | 0 | 0 |
| JavaScript Syntax Verification (`node --check`) | 8 | 8 | 0 | 0 |
| Live PostgreSQL Migration & RPC Verification | 11 migrations | 11 | 0 | 0 |
| Live API Malformed UUID / Edge-Case Checks | 13 endpoints | 13 | 0 | 0 |
| Live Browser E2E — Customer & Responsive | 24 checks | 24 | 0 | 0 (Live Razorpay payment capture blocked: no test/live Razorpay keys configured in `.env`) |
| Live Browser E2E — Admin Console | 14 checks | 14 | 0 | 0 |

---

## 2. Automated Test Suite Results (`.venv/bin/pytest -v`)

**Command:** `.venv/bin/pytest -v`  
**Result:** **37 passed in 1.05s** (using `FakeSupabase` & mocked Razorpay client in `tests/`).

- `tests/test_app_security_and_flows.py` (16 tests):
  - Storefront SSR, unpublished product guard, `/story` & `/products/<slug>` 301 aliases, homepage guest review highlights (`reviewer_name`), `/shop` `per_page` pagination & facet filters, `/collections` & `/collections/<slug>`, PIN delivery check, Fragrance Finder quiz, guest cart mutations, overselling guard, coupon application, Razorpay signature verification, webhook idempotency, COD checkout + COD idempotent replay after cart clear, ₹0 Razorpay 422 rejection, payment-failed & Razorpay outage cleanup, admin cancellation restoring stock & coupon, guest review moderation, CSRF enforcement, `/track-order`, `/admin/login` standalone auth, `/health`, `/robots.txt`, `/sitemap.xml`.
- `tests/test_migrations.py` (3 tests):
  - Discovery of all 11 ordered SQL migrations (`001`–`011`), rejection of placeholder `DATABASE_URL`, idempotent execution & skip on re-run.
- `tests/test_pricing_and_validators.py` (7 tests):
  - Indian INR formatting, Indian phone/PIN/state/email validators, server-side pricing/GST/shipping/coupon caps, coupon expiry & min spend, quiz scoring, Razorpay HMAC verification, `.env` commerce defaults.
- `tests/test_production_readiness.py` (11 tests):
  - `ProductionConfig.validate()` checks, admin session rotation & `no-store` cache headers, HTTPS HSTS header, webhook amount/currency mismatch rejection, image upload magic-byte verification, `/health/ready` & `ALLOW_INDEXING` guard, admin numeric/URL/banner validation, rate-limiting & `X-Forwarded-For` spoof resistance, CSP & static cache headers, audit logs/customers/pagination/JSON logging, boolean/float validation, string `"false"` `commerce_rules` handling, PostgREST `22P02` error mapping, and `GET /admin/login` non-throttling + HTML `429` throttling.

---

## 3. Customer Workflow Results (Live Browser at `http://127.0.0.1:5051`)

- **Homepage (`/`):** Rendered all sections with 0 console errors; `"Verified Impressions"` displays `"QA Customer"`; `.eyebrow` contrast fixed (`#8F4D2E`); Coastal Neroli spotlight image renders cleanly at `4/5`; hero `"Find Your Scent"` `.btn-secondary` renders legibly (`#F3EFE8`) on dark hero; olfactory Top/Heart/Base tabs switch dynamically; newsletter subscription (`POST /api/v1/newsletter/subscribe`) returns `201`.
- **Shop & Discovery (`/shop`, `/collections`, `/fragrance-finder`):** Search (`q=oud`), family, gender, in-stock, min/max price, note, size, sorting, and `?per_page=2&page=1` -> page `2` pagination all verified `200 OK`; Fragrance Finder quiz returned scored matches with reasons.
- **Product Detail (`/product/velvet-saffron-demo`):** Size switching (`30 ml` / `50 ml` / `100 ml`), quantity +/- & variant stock clamping, zoom modal (click + Escape + outside click), wishlist single-toggle (`♡` <-> `♥`, single toast, counter sync on both PDP and related cards), Indian PIN check (`123` error, `560001` `200 OK`), guest review submission (`POST .../reviews` -> `201`), and `Recently Viewed` accessible titles all passed.
- **Cart & Checkout (`/cart`, `/checkout`):** Quantity updates, cart drawer mutations, invalid coupon (`INVALIDCODE99` -> `422`), disabled coupon (`WELCOME10` -> `422`), preserving typed checkout fields on coupon validation, and muted disabled CTA when no payment method is active all verified.
- **Static, Editorial, Tracking & 404:** `/about`, `/our-story` (and `/story` redirect), `/faq`, `/contact`, `/policies/*`, `/track-order` (non-existent order alert), and `/nonexistent-page-test` (`404` error page) verified.
- **Blocked Workflow:** End-to-end live Razorpay modal payment capture could not be executed in the live browser because `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` are empty in `.env` (covered by mocked unit/integration tests and live PostgreSQL `verify_payment_atomic` migration verification).

---

## 4. Admin Workflow Results (Live Browser at `http://127.0.0.1:5051/admin`)

- **Access Control & Auth:** Unauthenticated `/admin` redirected to `/admin/login?next=/admin`; unauthenticated `/api/v1/admin/overview` returned `401`; invalid password returned `401`; valid login succeeded; `POST /admin/logout` redirected to `/` and cleared admin access.
- **CRUD & Operations:** Created temporary test product (`"QA Temp Test Scent"`), edited details, added `100 ml` variant, adjusted stock, assigned Bergamot top note, and permanently deleted it. Created temporary coupon `QATEMP15`, toggled active/inactive, and deleted it. Created temporary banner `"QA Temp Banner"`, toggled active/inactive, and deleted it.
- **Orders, Customers, CMS & Audit Logs:** Tested `#admin-order-status-filter` (`Confirmed` -> `AF-20261204-56A385`) and `#admin-order-search` (`19AE90` -> `AF-20261204-19AE90`) with immediate filtering; verified `Details` modal; verified `Customers (10)` shows real guest/registered buyers; verified `Audit Logs` renders JSON `<code>` and `#admin-audit-search` filters cleanly; verified `Save Announcement` button sizing.

---

## 5. Responsive & Accessibility Test Results

Verified across **6 viewports** (`320x568`, `375x812`, `430x932`, `768x1024`, `1366x768`, `1920x1080`) on `/`, `/shop`, `/product/velvet-saffron-demo`, `/cart`, and `/checkout`:
- **Horizontal Overflow:** `0px` (`scrollWidth <= innerWidth`) across all tested pages and viewports.
- **Mobile Navigation & Drawers (`375x812`):** Hamburger updates `aria-expanded`; mobile menu scrolls cleanly to bottom links; opening `Saved Fragrances` from mobile menu closes mobile menu cleanly (no stacked drawers); search & zoom modals close on outside overlay click and `Escape`.
- **Sticky Mobile PDP Bar (`375x812`):** `Add to Bag` remains single-line (`123px x 44px`).

---

## 6. Security & Regression Results

- Verified PostgREST `22P02` malformed UUIDs return `404`/`422` (not `500`) across 13 live endpoints (`GET /api/v1/products/not-a-uuid/reviews`, `POST /api/v1/cart/items`, and 11 `/api/v1/admin/*` endpoints).
- Verified `010_production_hardening.sql` & `011_reviews_and_product_archive.sql` applied on live PostgreSQL, confirming `verify_payment_atomic` uses `order_deduct` and `already_cancelled` guard.
- Re-ran full `pytest -v` (`37/37` passed) and `node --check` (`8/8` passed) after final edits.
