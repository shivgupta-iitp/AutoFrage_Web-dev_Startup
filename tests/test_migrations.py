"""Unit tests for the automated PostgreSQL migration service."""

import os
import unittest
from app.services.migration_service import (
    discover_migration_files,
    get_migration_status,
    run_migrations,
)


class FakeCursor:
    def __init__(self, state):
        self.state = state
        self._last_rows = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.state['executed'].append((sql.strip(), params))
        sql_u = sql.strip().upper()
        if sql_u.startswith('SELECT FILENAME, CHECKSUM FROM PUBLIC.SCHEMA_MIGRATIONS'):
            self._last_rows = [(k, v['checksum']) for k, v in self.state['applied'].items()]
        elif sql_u.startswith('SELECT FILENAME, CHECKSUM, APPLIED_AT FROM PUBLIC.SCHEMA_MIGRATIONS'):
            self._last_rows = [
                (k, v['checksum'], v['applied_at'])
                for k, v in sorted(self.state['applied'].items())
            ]
        elif sql_u.startswith('INSERT INTO PUBLIC.SCHEMA_MIGRATIONS'):
            fname, checksum = params
            self.state['applied'][fname] = {'checksum': checksum, 'applied_at': '2026-12-04T00:00:00Z'}
            self._last_rows = []
        else:
            self._last_rows = []

    def fetchall(self):
        return list(self._last_rows)


class FakePgConnection:
    def __init__(self, state):
        self.state = state

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return FakeCursor(self.state)

    def commit(self):
        self.state['commits'] += 1

    def rollback(self):
        self.state['rollbacks'] += 1


class MigrationServiceTests(unittest.TestCase):
    def setUp(self):
        self.migrations_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), '..', 'migrations')
        )

    def test_discovers_all_six_migrations_in_order(self):
        found = discover_migration_files(self.migrations_dir)
        names = [f[0] for f in found]
        self.assertEqual(names, [
            '001_identity_and_audit.sql',
            '002_catalog_and_inventory.sql',
            '003_carts_and_wishlists.sql',
            '004_orders_payments_coupons.sql',
            '005_engagement_and_cms.sql',
            '006_rls_storage_and_rpcs.sql',
            '007_supabase_grants.sql',
            '008_fix_legacy_orders_columns.sql',
            '009_fix_legacy_orders_status_check.sql',
            '010_production_hardening.sql',
            '011_reviews_and_product_archive.sql',
        ])

    def test_rejects_placeholder_database_url(self):
        with self.assertRaises(RuntimeError):
            run_migrations(
                'postgresql://postgres:[YOUR-DB-PASSWORD]@db.your-project-ref.supabase.co:5432/postgres',
                self.migrations_dir,
            )

    def test_applies_pending_once_and_skips_on_second_run(self):
        state = {'applied': {}, 'executed': [], 'commits': 0, 'rollbacks': 0}

        def fake_connect(_url):
            return FakePgConnection(state)

        first = run_migrations(
            'postgresql://postgres:realpass@db.your-project-ref.supabase.co:5432/postgres',
            self.migrations_dir,
            connect_fn=fake_connect,
        )
        self.assertEqual(len(first['applied']), 11)
        self.assertEqual(first['skipped'], [])

        second = run_migrations(
            'postgresql://postgres:realpass@db.your-project-ref.supabase.co:5432/postgres',
            self.migrations_dir,
            connect_fn=fake_connect,
        )
        self.assertEqual(second['applied'], [])
        self.assertEqual(len(second['skipped']), 11)

        status = get_migration_status(
            'postgresql://postgres:realpass@db.your-project-ref.supabase.co:5432/postgres',
            self.migrations_dir,
            connect_fn=fake_connect,
        )
        self.assertTrue(all(row['applied'] and row['checksum_match'] for row in status))


if __name__ == '__main__':
    unittest.main()
