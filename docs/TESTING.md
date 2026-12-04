# AUTOFRAG Testing Guide

## 1. Running Automated Checks

Run the full Python test suite using the project virtual environment:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Run the JavaScript syntax check across all static scripts:

```bash
for f in app/static/js/*.js; do node --check "$f" || exit 1; done
```

Both checks (along with sequential SQL migration verification and `pip-audit`) run automatically in CI via [.github/workflows/ci.yml](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/.github/workflows/ci.yml).

---

## 2. `FakeSupabase` Test Isolation

Integration tests use `FakeSupabase` ([tests/fake_supabase.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/tests/fake_supabase.py)), a deterministic in-memory stub that implements:
- Fluent table queries: `.table()`, `.select()`, `.insert()`, `.update()`, `.upsert()`, `.delete()`, `.eq()`, `.neq()`, `.ilike()`, `.in_()`, `.order()`, `.limit()`, `.single()`.
- In-memory transactional RPCs matching the PostgreSQL functions: `create_order_atomic`, `verify_payment_atomic`, and `cancel_order_atomic`.

Each test case creates a fresh `FakeSupabase()` instance and injects it into `app.extensions['supabase_admin']` and `app.extensions['supabase_anon']` using `create_app('testing', config_overrides=...)` (`TestingConfig` sets `TESTING=True` and `WTF_CSRF_ENABLED=False` unless a test explicitly exercises CSRF).

---

## 3. Test Suite Coverage

### Customer, Storefront, Checkout & Admin Flows (`tests/test_app_security_and_flows.py`)
- Storefront SSR rendering and unpublished product access guards.
- SEO endpoints (`/robots.txt`, `/sitemap.xml`) and static/editorial pages.
- Guest cart (`af_cart_sid` cookie), checkout order creation, Razorpay payment verification, and webhook idempotency.
- Admin RBAC protection (`401`/`403`/redirect on unauthenticated access).
- CSRF token enforcement and newsletter/contact content forms.
- Admin product/order management and customer order tracking ownership.
- Expanded admin operations (banners, coupons, settings, policy overrides).
- Direct guest `/track-order` lookup and standalone `.env` admin login.
- `/health` liveness endpoint.

### Production Readiness & Security (`tests/test_production_readiness.py`)
- `ProductionConfig.validate()` enforcement (rejecting weak `SECRET_KEY`, placeholder `ADMIN_LOGIN_PASSWORD`, non-HTTPS `APP_BASE_URL`, localhost-only `CORS_ORIGINS`).
- Admin session rotation on login, `Cache-Control: no-store` on `/admin` and `/api/v1/admin/*`, and `POST /admin/logout`.
- `Strict-Transport-Security` (HSTS) header on HTTPS requests.
- Razorpay webhook rejection on amount or currency mismatch.
- Admin image upload magic-byte verification (rejecting spoofed extensions).
- `/health/ready` readiness probe and `ALLOW_INDEXING` SEO guard.
- Admin URL/enum/numeric validation and edge-case fixes.

### Pricing, Coupons & Validators (`tests/test_pricing_and_validators.py`)
- Indian currency formatting (`format_inr`).
- Indian phone, pincode, and email validators.
- Server-side order totals, GST, shipping threshold, and coupon discount caps.
- Coupon minimum spend and expiry validation.
- Fragrance finder quiz scoring and match explanations.
- Razorpay HMAC-SHA256 signature verification.

### Database Migrations (`tests/test_migrations.py`)
- Ordered discovery of all SQL migrations (`001` through `010`).
- Rejection of placeholder `DATABASE_URL` values.
- Idempotent migration application and skip behavior on re-run using `FakePgConnection` / `FakeCursor`.
