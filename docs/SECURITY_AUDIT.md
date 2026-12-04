# AUTOFRAG Security Audit & Hardening Summary

**Reference Audit:** [docs/PRODUCTION_AUDIT.md](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/docs/PRODUCTION_AUDIT.md) (2026-12-04)

This document records the security findings identified during the production engineering audit and the exact remediations implemented in the codebase.

---

## 1. Remediations Implemented

### 1.1 Database RPC Grant Revocation & Admin Enumeration Guard
- **Finding:** `SECURITY DEFINER` transactional RPCs (`create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`) and `is_admin(uuid)` were callable by `PUBLIC`/`anon`/`authenticated` via PostgREST.
- **Remediation ([migrations/010_production_hardening.sql](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/migrations/010_production_hardening.sql)):**
  - `REVOKE EXECUTE` on `create_order_atomic`, `verify_payment_atomic`, and `cancel_order_atomic` from `PUBLIC`, `anon`, and `authenticated`, and `GRANT EXECUTE` strictly to `service_role`.
  - Hardened `public.is_admin(check_user_id UUID DEFAULT auth.uid())` so `anon`/`authenticated` callers can only evaluate `check_user_id = auth.uid()` (preventing admin UUID enumeration), while `service_role` and RLS `public.is_admin()` continue to function.

### 1.2 Rate Limiter Client IP Extraction
- **Finding:** `app/utils/rate_limit.py` previously trusted the leftmost `X-Forwarded-For` header, allowing clients to spoof IP addresses and bypass rate limits.
- **Remediation ([app/utils/rate_limit.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/utils/rate_limit.py), [app/__init__.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/__init__.py)):**
  - `rate_limit()` now reads `request.remote_addr or 'unknown'` directly.
  - In production (`config_name == 'production'`), `ProxyFix` is applied using `TRUSTED_PROXY_COUNT` so `request.remote_addr` reflects the proxy-validated client IP.

### 1.3 Admin Logout POST + CSRF & Session Hardening
- **Finding:** `/admin/logout` previously accepted `GET` requests without CSRF protection, enabling logout CSRF.
- **Remediation ([app/blueprints/admin/routes.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/blueprints/admin/routes.py)):**
  - `/admin/logout` now accepts `POST` only and is decorated with `@csrf_protect`. It clears the session and rotates `_csrf_token`.
  - `_establish_admin_session()` rotates the session (`session.clear()`, fresh `_csrf_token`) on login to prevent session fixation.
  - Admin routes (`/admin*`, `/api/v1/admin*`) return `Cache-Control: no-store`.

### 1.4 Content-Security-Policy (CSP) & Security Headers
- **Remediation ([app/__init__.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/__init__.py)):**
  - Added `Content-Security-Policy` response header restricting `default-src 'self'`, allowing Razorpay Checkout/API (`https://checkout.razorpay.com`, `https://api.razorpay.com`, `https://lumberjack.razorpay.com`), Supabase (`https://*.supabase.co`), and Google Fonts (`https://fonts.googleapis.com`, `https://fonts.gstatic.com`), with `object-src 'none'`, `base-uri 'self'`, and `form-action 'self'`.
  - Enforced `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(), microphone=(), camera=()`, and `Strict-Transport-Security: max-age=31536000; includeSubDomains` on HTTPS or non-debug/non-testing responses.

### 1.5 URL, Enum, Numeric & Settings Validation
- **Remediation ([app/blueprints/admin/routes.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/blueprints/admin/routes.py)):**
  - `_validate_safe_url()` restricts admin-supplied URLs (product images, tracking URLs, banner CTAs, site settings URLs) to `http://`, `https://`, or single-slash relative paths (`/…`), rejecting `javascript:`, `data:`, `//`, and `/\`.
  - Enforced allowlists for banner placements (`ALLOWED_BANNER_PLACEMENTS`), genders (`ALLOWED_GENDERS`), intensities (`ALLOWED_INTENSITIES`), site setting keys (`ALLOWED_SETTING_KEYS`), and image extensions/MIME types (`ALLOWED_IMAGE_EXTS`, `ALLOWED_IMAGE_MIMES`) with magic-byte verification (`_is_valid_image_bytes()`).
  - Numeric inputs are validated with `_parse_int()` and `_parse_float()` bounds checks.

### 1.6 Frontend XSS & `tojson` Attribute Quoting Fixes
- **Finding:** Unescaped DOM interpolation in `landing_motion.js` and single-quoted `data-*='{{ ... | tojson }}'` attributes in Jinja templates could break on apostrophes or allow XSS.
- **Remediation:**
  - [app/static/js/landing_motion.js](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/static/js/landing_motion.js): Uses `.textContent` (`coreTitle.textContent`, `coreSub.textContent`) instead of `innerHTML` for dynamic text.
  - [app/templates/admin/dashboard.html](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/templates/admin/dashboard.html) and [app/templates/store/home.html](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/templates/store/home.html): Uses double-quoted `data-*="{{ ... | tojson | forceescape }}"` attributes.

---

## 2. Remaining Production Recommendations

1. **Redis-Backed Distributed Rate Limiting:** `SlidingWindowLimiter` in `app/utils/rate_limit.py` stores counters in process memory. With `Procfile` running 4 Gunicorn workers, limits are enforced per worker rather than globally. Move to a shared Redis backend (e.g., Flask-Limiter with Redis) for multi-worker/multi-instance deployments.
2. **Structured JSON Logging:** `app/utils/logging_config.py` emits plain-text logs; switch to structured JSON logs when integrating with centralized log aggregators.
3. **Per-Operator Admin Accounts:** Standalone `.env` admin authentication records `admin_email` in `audit_logs.metadata` with `actor_user_id = NULL`. Introduce individual operator accounts backed by `public.admin_roles` when multiple admins are required.
