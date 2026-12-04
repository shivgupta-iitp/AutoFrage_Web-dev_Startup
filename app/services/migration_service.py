"""Automated PostgreSQL migration runner for AUTOFRAG.

Applies numbered SQL files from `migrations/` in deterministic order using a
PostgreSQL advisory lock and records checksums in `public.schema_migrations`.
"""

import hashlib
import logging
import os

try:
    import psycopg
except ImportError:  # pragma: no cover
    psycopg = None

logger = logging.getLogger('autofrag.migrations')

MIGRATION_LOCK_ID = 847291043  # Fixed 32-bit advisory lock key for AUTOFRAG migrations


def _is_valid_db_url(db_url):
    if not db_url:
        return False
    placeholders = ('[YOUR-DB-PASSWORD]', 'YOUR_DB_PASSWORD', 'your_db_password', 'CHANGE_ME')
    if any(p in db_url for p in placeholders):
        return False
    if '://' in db_url and '@' in db_url:
        creds = db_url.split('://', 1)[1].rsplit('@', 1)[0]
        if ':' in creds:
            pw = creds.split(':', 1)[1]
            if pw.startswith('[') and pw.endswith(']'):
                return False
    return True


def discover_migration_files(migrations_dir):
    """Return sorted list of (filename, full_path, sql_text, sha256) tuples."""
    if not migrations_dir or not os.path.isdir(migrations_dir):
        return []
    files = sorted(
        f for f in os.listdir(migrations_dir)
        if f.endswith('.sql') and f[:3].isdigit()
    )
    results = []
    for fname in files:
        fpath = os.path.join(migrations_dir, fname)
        with open(fpath, 'r', encoding='utf-8') as fh:
            sql_text = fh.read()
        checksum = hashlib.sha256(sql_text.encode('utf-8')).hexdigest()
        results.append((fname, fpath, sql_text, checksum))
    return results


def _ensure_migrations_table(conn):
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS public.schema_migrations (
                filename TEXT PRIMARY KEY,
                checksum TEXT NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
    conn.commit()


def run_migrations(db_url, migrations_dir, connect_fn=None):
    """Apply all pending SQL migrations transactionally with an advisory lock.

    Returns a summary dict: {'applied': [...], 'skipped': [...]}.
    """
    if not _is_valid_db_url(db_url):
        raise RuntimeError(
            'DATABASE_URL is missing or contains a placeholder password. '
            'Set DATABASE_URL in .env from Supabase Project Settings -> Database -> Connection string.'
        )

    connector = connect_fn or (
        (lambda url: psycopg.connect(url, connect_timeout=6)) if psycopg is not None else None
    )
    if connector is None:
        raise RuntimeError(
            'psycopg is not installed. Run `pip install -r requirements.txt` to enable backend migrations.'
        )

    migrations = discover_migration_files(migrations_dir)
    applied = []
    skipped = []

    with connector(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT pg_advisory_lock(%s);', (MIGRATION_LOCK_ID,))
        conn.commit()

        try:
            _ensure_migrations_table(conn)
            with conn.cursor() as cur:
                cur.execute('SELECT filename, checksum FROM public.schema_migrations;')
                existing = {row[0]: row[1] for row in cur.fetchall()}

            for fname, _fpath, sql_text, checksum in migrations:
                if fname in existing:
                    if existing[fname] != checksum:
                        logger.warning(
                            'Migration %s checksum changed since initial application; skipping re-run.',
                            fname,
                        )
                    skipped.append(fname)
                    continue

                logger.info('Applying database migration %s ...', fname)
                with conn.cursor() as cur:
                    cur.execute(sql_text)
                    cur.execute(
                        'INSERT INTO public.schema_migrations (filename, checksum) VALUES (%s, %s);',
                        (fname, checksum),
                    )
                conn.commit()
                applied.append(fname)
                logger.info('Applied database migration %s.', fname)
        except Exception:
            conn.rollback()
            raise
        finally:
            try:
                with conn.cursor() as cur:
                    cur.execute('SELECT pg_advisory_unlock(%s);', (MIGRATION_LOCK_ID,))
                conn.commit()
            except Exception:
                pass

    return {'applied': applied, 'skipped': skipped}


def get_migration_status(db_url, migrations_dir, connect_fn=None):
    """Inspect applied vs pending migrations."""
    if not _is_valid_db_url(db_url):
        raise RuntimeError('DATABASE_URL is not configured.')
    connector = connect_fn or (
        (lambda url: psycopg.connect(url, connect_timeout=6)) if psycopg is not None else None
    )
    if connector is None:
        raise RuntimeError('psycopg is not installed.')

    migrations = discover_migration_files(migrations_dir)
    with connector(db_url) as conn:
        _ensure_migrations_table(conn)
        with conn.cursor() as cur:
            cur.execute('SELECT filename, checksum, applied_at FROM public.schema_migrations ORDER BY filename;')
            applied_rows = {r[0]: {'checksum': r[1], 'applied_at': str(r[2])} for r in cur.fetchall()}

    status = []
    for fname, _fpath, _sql, checksum in migrations:
        info = applied_rows.get(fname)
        status.append({
            'filename': fname,
            'applied': info is not None,
            'checksum_match': (info['checksum'] == checksum) if info else None,
            'applied_at': info['applied_at'] if info else None,
        })
    return status


def run_pending_migrations_if_enabled(app):
    """Called at Flask startup when DATABASE_MIGRATION=true."""
    if app.config.get('TESTING') or not app.config.get('DATABASE_MIGRATION'):
        return None

    db_url = app.config.get('DATABASE_URL', '')
    migrations_dir = app.config.get('MIGRATIONS_DIR')
    if not _is_valid_db_url(db_url):
        logger.warning(
            'DATABASE_MIGRATION=true is enabled, but DATABASE_URL is missing or placeholder. '
            'Add your Supabase PostgreSQL URI to .env to run migrations automatically.'
        )
        return None

    if psycopg is None:
        logger.warning(
            'DATABASE_MIGRATION=true is enabled, but psycopg is not installed. '
            'Install requirements.txt to run migrations automatically.'
        )
        return None

    try:
        summary = run_migrations(
            db_url,
            migrations_dir,
            connect_fn=lambda url: psycopg.connect(url, connect_timeout=5),
        )
    except Exception as exc:
        if isinstance(exc, (OSError, psycopg.OperationalError)):
            logger.warning(
                'Startup database migration check skipped (direct PostgreSQL unreachable: %s); '
                'runtime queries will continue via Supabase HTTPS.',
                exc,
            )
            return None
        raise
    logger.info(
        'Database migration check complete: applied=%s skipped=%s',
        summary['applied'],
        summary['skipped'],
    )
    return summary
