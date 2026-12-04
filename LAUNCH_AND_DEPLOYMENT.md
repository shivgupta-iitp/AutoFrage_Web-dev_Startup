# AUTOFRAG Launch & Deployment Guide

## 1. Pre-Deployment Requirements

Before starting the application in production (`APP_ENV=production`), `ProductionConfig.validate()` in [app/config.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/app/config.py) enforces:
- `SECRET_KEY`: at least 24 characters (non-default, randomly generated).
- `SUPABASE_URL` and `SUPABASE_SECRET_KEY` (or `SUPABASE_SERVICE_ROLE_KEY`).
- `ADMIN_LOGIN_PASSWORD`: at least 12 characters (non-placeholder).
- `APP_BASE_URL`: must start with `https://`.
- `CORS_ORIGINS`: must include at least one non-localhost production origin.

Additionally, configure before live customer traffic:
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` (live keys after KYC approval, with webhook pointing to `https://<your-domain>/api/v1/payments/razorpay/webhook`).
- `ALLOW_INDEXING=true` when ready for search engines (defaults to `false`, serving `Disallow: /` in `/robots.txt` and `noindex, nofollow`).
- `TRUSTED_PROXY_COUNT=1` (or your reverse-proxy hop count) for `ProxyFix`.

---

## 2. Environment Setup & Migrations

Use the project virtual environment (`.venv`) so all dependencies from `requirements.txt` are available:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Pre-Migration Backup

Before applying new SQL migrations to production Supabase PostgreSQL:
1. Verify Supabase Point-in-Time Recovery (PITR) or create a manual database backup/snapshot in the Supabase Dashboard.
2. Optionally take a logical `pg_dump` snapshot (requires `DATABASE_URL` with direct Postgres access):

```bash
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" -f "autofrag_pre_migrate_$(date +%Y%m%d_%H%M%S).dump"
```

### Applying Migrations (`001`..`010`)

Check and apply ordered SQL migrations (`migrations/001_*.sql` .. `010_*.sql`) using [scripts/migrate.py](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/scripts/migrate.py):

```bash
.venv/bin/python scripts/migrate.py --status
.venv/bin/python scripts/migrate.py
```

See [docs/DATABASE_OPERATIONS.md](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/docs/DATABASE_OPERATIONS.md) for full schema, backup, and restore procedures.

---

## 3. Production WSGI Server (`Procfile`)

The configured [Procfile](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/Procfile) entrypoint runs Gunicorn with production-hardened worker, timeout, keep-alive, worker-recycling, and stdout/stderr logging flags:

```bash
gunicorn -w 4 --threads 2 --timeout 60 --graceful-timeout 30 --keep-alive 5 --max-requests 1000 --max-requests-jitter 100 --access-logfile - --error-logfile - -b 0.0.0.0:${PORT:-8000} "app:create_app('production')"
```

- `-w 4 --threads 2`: 4 worker processes with 2 threads each (8 concurrent request slots).
- `--timeout 60 --graceful-timeout 30`: 60s worker request timeout and 30s graceful shutdown window.
- `--keep-alive 5`: 5s HTTP keep-alive behind reverse proxies.
- `--max-requests 1000 --max-requests-jitter 100`: recycles workers after 1000–1100 requests to prevent memory creep.
- `--access-logfile - --error-logfile -`: streams access and error logs to stdout/stderr for platform log collectors.

---

## 4. Health & Post-Deploy Smoke Checks

Verify the deployed instance immediately after rollout:

- **Liveness:** `GET /health` -> `200` `{"ok": true, "status": "healthy"}`
- **Database Readiness:** `GET /health/ready` -> `200` `{"ok": true, "status": "ready", "database": "connected"}` (returns `503` if Supabase is unreachable)
- **Storefront Home:** `GET /` -> `200` SSR storefront HTML with catalog/editorial sections
- **Catalog Shop:** `GET /shop` -> `200` filtered catalog view
- **Order Tracking:** `GET /track-order` -> `200` guest order tracking page

```bash
BASE_URL="https://<your-domain>"
curl -fsS "$BASE_URL/health"
curl -fsS "$BASE_URL/health/ready"
curl -fsS -o /dev/null -w "%{http_code}\n" "$BASE_URL/"
curl -fsS -o /dev/null -w "%{http_code}\n" "$BASE_URL/shop"
curl -fsS -o /dev/null -w "%{http_code}\n" "$BASE_URL/track-order"
```

---

## 5. Pre-Release Checks & Rollback Procedure

Run automated checks before every release:

```bash
.venv/bin/python -m unittest discover -s tests -v
for f in app/static/js/*.js; do node --check "$f" || exit 1; done
```

If a release fails after deployment:
1. Stop rollout and redeploy the previous compatible application release.
2. Do not assume reverting application code reverses SQL migrations—assess whether the schema change is backward-compatible with the prior release.
3. If a destructive schema rollback is required, restore from the pre-migration Supabase PITR checkpoint or `pg_dump` archive via `pg_restore` (see [docs/DATABASE_OPERATIONS.md](file:///Users/shiv/Desktop/create_autofrag.py/autofrag/docs/DATABASE_OPERATIONS.md)).
4. Re-verify `/health`, `/health/ready`, `/`, `/shop`, `/track-order`, and a test Razorpay/COD checkout flow.
