# AUTOFRAG — Production Readiness Checklist

**Assessment Date:** 2026-12-05  
**Overall Readiness Status:** **READY WITH LIMITATIONS**

---

## 1. Frontend
- [x] Editorial storefront, shop filters, collections, PDP, cart, checkout, order tracking, quiz, and editorial/policy pages render without console errors.
- [x] WCAG AA contrast verified on `.eyebrow`, `.family-tag`, `.hero-stage .btn-secondary`, and disabled buttons.
- [x] Zero horizontal overflow across `320px`, `375px`, `430px`, `768px`, `1366px`, and `1920px`.
- [x] ES module `<script type="importmap">` prevents duplicate module instantiation/stale caching.
- [ ] **Remaining Action:** Replace placeholder SVGs (`hero-placeholder.svg`, `placeholder-bottle.svg`) and Unsplash URLs on unpublished drafts with real SKU photography before public launch.

## 2. Backend
- [x] All 9 blueprints registered; centralized error handling maps `AppError` and PostgREST `22P02`/`23505`/`23503` cleanly without leaking stack traces.
- [x] Server-side `Decimal` pricing, GST, shipping threshold, coupon validation, and COD caps enforced.
- [x] Storefront TTL cache invalidates on checkout/payment/webhook/admin mutations.
- [ ] **Remaining Action:** Implement automated Razorpay Refunds API integration and scheduled expiry cleanup for abandoned `pending` Razorpay orders.

## 3. Database
- [x] All 11 migrations (`001`–`011`) applied and verified in live PostgreSQL (`schema_migrations`).
- [x] Row-Level Security enabled on all 29 tables; transactional RPCs (`create_order_atomic`, `verify_payment_atomic`, `cancel_order_atomic`) restricted to `service_role`.
- [x] Foreign-key and lookup indexes added (`010_production_hardening.sql`).

## 4. Authentication & Authorization
- [x] Guest-first storefront requires no customer sign-in; guest cart uses HTTP-only `SameSite=Lax` signed cookie (`af_cart_sid`).
- [x] Admin authentication uses `.env` credentials (`hmac.compare_digest`), session/CSRF rotation, `POST`-only CSRF-protected `/admin/logout`, and `Cache-Control: no-store`.
- [x] Order confirmation gated by 24h signed token, session `last_order_number`, or admin session.

## 5. Security
- [x] `ProductionConfig.validate()` rejects weak `SECRET_KEY`, weak `ADMIN_LOGIN_PASSWORD`, non-HTTPS `APP_BASE_URL`, or localhost-only `CORS_ORIGINS`.
- [x] CSP, `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, and HTTPS HSTS headers configured.
- [x] Image uploads validate extension, MIME, 4 MB limit, and magic bytes.
- [ ] **Remaining Action:** Back `SlidingWindowLimiter` with Redis if deploying with multiple Gunicorn workers (`Procfile` specifies `-w 4`). Also verify `SUPABASE_SERVICE_ROLE_KEY` in `.env` is not an `anon` JWT if any tooling reads it directly (`Config` currently uses `SUPABASE_SECRET_KEY`).

## 6. Performance
- [x] 30s TTL caching on catalog, facets, settings, banners, and review highlights.
- [x] Static assets served with `Cache-Control: public, max-age=3600` and `?v=<mtime>` cache busting.
- [x] `/health`, `/health/ready`, `/robots.txt`, `/sitemap.xml` skip heavy storefront context queries.

## 7. Accessibility
- [x] Semantic `<button>` zoom trigger on PDP, `aria-modal="true"` + focus trap + `Escape` + overlay click close on modals/drawers, `aria-expanded` on mobile menu & dropdown, `aria-pressed` + heart icon sync on wishlist, and `aria-current="page"` on pagination.

## 8. Logging & Monitoring
- [x] Request ID propagation (`X-Request-ID`), structured `JsonFormatter` in production, and `/health` + `/health/ready` probes.
- [ ] **Remaining Action:** Connect hosting platform alerts / log aggregation and uptime monitoring to `/health/ready`.

## 9. Deployment
- [x] `Procfile` configured with Gunicorn (`-w 4 --threads 2 --timeout 60`), `ProxyFix` enabled in production via `TRUSTED_PROXY_COUNT`.
- [ ] **Remaining Action:** Configure live `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, Razorpay dashboard webhook URL, and flip `ALLOW_INDEXING=true` at launch.

## 10. Backup & Recovery
- [x] Logical `pg_dump`/`pg_restore` and Supabase PITR procedures documented in `docs/DATABASE_OPERATIONS.md`.
- [ ] **Remaining Action:** Confirm automated daily backups / PITR are enabled on the production Supabase project.

## 11. Documentation & Compliance
- [x] `APPLICATION_AUDIT_REPORT.md`, `BUG_REPORT.md`, `TESTING_REPORT.md`, `PRODUCTION_READINESS_CHECKLIST.md`, `readme.md`, `migrations/README.md`, and `docs/*` updated.
- [ ] **Remaining Action:** Update placeholder Grievance Officer details in `/admin` -> CMS & Settings (`company_legal_name`, `officer_name`, `email`, `phone`, `address`) before accepting real customer orders.
