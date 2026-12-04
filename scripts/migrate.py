"""Standalone CLI script to apply pending SQL migrations to Supabase PostgreSQL.

Usage:
    python3 scripts/migrate.py
    python3 scripts/migrate.py --status
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.services.migration_service import get_migration_status, run_migrations


def main():
    app = create_app('development', config_overrides={'DATABASE_MIGRATION': False})
    db_url = app.config.get('DATABASE_URL', '')
    migrations_dir = app.config.get('MIGRATIONS_DIR')

    if '--status' in sys.argv:
        rows = get_migration_status(db_url, migrations_dir)
        for r in rows:
            state = 'APPLIED' if r['applied'] else 'PENDING'
            print(f"[{state}] {r['filename']} ({r['applied_at'] or 'not yet applied'})")
        return

    summary = run_migrations(db_url, migrations_dir)
    print(f"Applied: {summary['applied'] or 'none'}")
    print(f"Skipped (already applied): {summary['skipped'] or 'none'}")


if __name__ == '__main__':
    main()
