"""Tests for production-readiness hardening, config validation, and security controls."""

import hashlib
import hmac
import io
import json
import os
import unittest
from unittest.mock import patch
from app import create_app
import app.extensions as ext_mod
from app.blueprints.admin.routes import _validate_safe_url
from app.config import ProductionConfig
from app.utils.rate_limit import limiter
from app.utils.responses import ValidationError
from tests.fake_supabase import FakeSupabase


class ProductionReadinessTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeSupabase()
        with patch.dict(os.environ, {'SUPABASE_URL': ''}), patch('app.extensions.create_client', None):
            self.app = create_app(
                'testing',
                config_overrides={
                    'SUPABASE_URL': '',
                    'RAZORPAY_KEY_ID': 'rzp_test_key_123',
                    'RAZORPAY_KEY_SECRET': 'rzp_test_secret_123',
                    'RAZORPAY_WEBHOOK_SECRET': 'rzp_wh_secret_123',
                    'ADMIN_LOGIN_EMAIL': 'admin@autofrag.in',
                    'ADMIN_LOGIN_PASSWORD': 'StrongAdminPassword123!',
                },
            )
        self.app.extensions['supabase_admin'] = self.db
        self.app.extensions['supabase_anon'] = self.db
        ext_mod.supabase_admin = self.db
        ext_mod.supabase_anon = self.db
        self.client = self.app.test_client()

    def tearDown(self):
        ext_mod.supabase_admin = None
        ext_mod.supabase_anon = None
        limiter.reset()

    def test_production_config_validation_rejects_weak_and_accepts_strong(self):
        base_env = {
            'APP_ENV': 'production',
            'SECRET_KEY': 'a_very_strong_production_secret_key_32chars',
            'SUPABASE_URL': 'https://example.supabase.co',
            'SUPABASE_SECRET_KEY': 'sb_secret_live_key_123',
            'ADMIN_LOGIN_PASSWORD': 'StrongAdminPassword123!',
            'APP_BASE_URL': 'https://autofrag.in',
            'CORS_ORIGINS': 'https://autofrag.in',
        }
        with patch.dict(os.environ, base_env, clear=False), patch('app.extensions.create_client', None):
            ProductionConfig.validate()
            prod_app = create_app()
            self.assertFalse(prod_app.debug)
            self.assertTrue(prod_app.config['SESSION_COOKIE_SECURE'])
        ext_mod.supabase_admin = self.db
        ext_mod.supabase_anon = self.db

        weak_pw_env = dict(base_env, ADMIN_LOGIN_PASSWORD='replace_with_a_strong_admin_password')
        with patch.dict(os.environ, weak_pw_env, clear=False):
            with self.assertRaises(RuntimeError):
                ProductionConfig.validate()

        http_url_env = dict(base_env, APP_BASE_URL='http://autofrag.in')
        with patch.dict(os.environ, http_url_env, clear=False):
            with self.assertRaises(RuntimeError):
                ProductionConfig.validate()

        localhost_cors_env = dict(base_env, CORS_ORIGINS='http://127.0.0.1:5051')
        with patch.dict(os.environ, localhost_cors_env, clear=False):
            with self.assertRaises(RuntimeError):
                ProductionConfig.validate()

    def test_admin_session_rotation_and_cache_control(self):
        with self.client.session_transaction() as sess:
            sess['_csrf_token'] = 'old-csrf-token'
            sess['stale_key'] = 'should-be-cleared'

        res = self.client.post(
            '/api/v1/admin/login',
            json={'email': 'admin@autofrag.in', 'password': 'StrongAdminPassword123!'},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get('Cache-Control'), 'no-store')

        with self.client.session_transaction() as sess:
            self.assertTrue(sess.get('admin_authenticated'))
            self.assertNotIn('stale_key', sess)
            self.assertNotEqual(sess.get('_csrf_token'), 'old-csrf-token')

        dash = self.client.get('/admin')
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.headers.get('Cache-Control'), 'no-store')

        out = self.client.post('/admin/logout')
        self.assertEqual(out.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get('admin_authenticated', False))

    def test_hsts_header_on_https_request(self):
        res = self.client.get('/health', base_url='https://autofrag.in')
        self.assertEqual(res.status_code, 200)
        self.assertIn('max-age=31536000', res.headers.get('Strict-Transport-Security', ''))

    def test_webhook_rejects_amount_and_currency_mismatch(self):
        self.db.tables['orders'].append({
            'id': 'ord-wh-1',
            'order_number': 'AF-20261204-WH01',
            'grand_total': 2499.0,
            'status': 'pending',
            'payment_status': 'pending',
        })
        self.db.tables['payments'].append({
            'id': 'pay-wh-1',
            'order_id': 'ord-wh-1',
            'gateway': 'razorpay',
            'razorpay_order_id': 'order_rzp_wh_1',
            'amount': 2499.0,
            'currency': 'INR',
            'status': 'created',
        })

        bad_amount = json.dumps({
            'account_id': 'acc_1',
            'event': 'payment.captured',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_1',
                        'order_id': 'order_rzp_wh_1',
                        'amount': 100,
                        'currency': 'INR',
                    }
                }
            },
        }).encode('utf-8')
        sig = hmac.new(b'rzp_wh_secret_123', bad_amount, hashlib.sha256).hexdigest()
        res = self.client.post(
            '/api/v1/payments/razorpay/webhook',
            data=bad_amount,
            content_type='application/json',
            headers={'X-Razorpay-Signature': sig},
        )
        self.assertEqual(res.status_code, 403)

        bad_currency = json.dumps({
            'account_id': 'acc_1',
            'event': 'payment.captured',
            'payload': {
                'payment': {
                    'entity': {
                        'id': 'pay_2',
                        'order_id': 'order_rzp_wh_1',
                        'amount': 249900,
                        'currency': 'USD',
                    }
                }
            },
        }).encode('utf-8')
        sig_curr = hmac.new(b'rzp_wh_secret_123', bad_currency, hashlib.sha256).hexdigest()
        res_curr = self.client.post(
            '/api/v1/payments/razorpay/webhook',
            data=bad_currency,
            content_type='application/json',
            headers={'X-Razorpay-Signature': sig_curr},
        )
        self.assertEqual(res_curr.status_code, 403)

    def test_image_upload_rejects_spoofed_magic_bytes(self):
        self.client.post(
            '/api/v1/admin/login',
            json={'email': 'admin@autofrag.in', 'password': 'StrongAdminPassword123!'},
        )
        product_id = self.db.tables['products'][0]['id']
        res = self.client.post(
            f'/api/v1/admin/products/{product_id}/upload-image',
            data={'file': (io.BytesIO(b'not-a-real-png-file-at-all'), 'fake.png', 'image/png')},
            content_type='multipart/form-data',
        )
        self.assertEqual(res.status_code, 422)

    def test_readiness_probe_and_seo_indexing_guard(self):
        ready = self.client.get('/health/ready')
        self.assertEqual(ready.status_code, 200)
        self.assertEqual(ready.get_json()['status'], 'ready')

        self.app.extensions['supabase_admin'] = None
        with patch('app.extensions.supabase_admin', None):
            degraded = self.client.get('/health/ready')
            self.assertEqual(degraded.status_code, 503)
            self.assertEqual(degraded.get_json()['status'], 'degraded')
        self.app.extensions['supabase_admin'] = self.db

        robots_blocked = self.client.get('/robots.txt')
        self.assertIn(b'Disallow: /', robots_blocked.data)
        home_blocked = self.client.get('/')
        self.assertIn(b'noindex, nofollow', home_blocked.data)

        self.app.config['ALLOW_INDEXING'] = True
        robots_allowed = self.client.get('/robots.txt')
        self.assertIn(b'Allow: /', robots_allowed.data)

    def test_admin_validation_and_edge_case_fixes(self):
        self.client.post(
            '/api/v1/admin/login',
            json={'email': 'admin@autofrag.in', 'password': 'StrongAdminPassword123!'},
        )
        prod_id = self.db.tables['products'][0]['id']
        var_id = self.db.tables['product_variants'][0]['id']

        # 1. Invalid numeric casts return 422 instead of 500
        self.assertEqual(
            self.client.post('/api/v1/admin/products', json={'name': 'Test Scent', 'base_price': 'abc'}).status_code,
            422,
        )
        self.assertEqual(
            self.client.patch(f'/api/v1/admin/products/{prod_id}', json={'base_price': 'abc'}).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                f'/api/v1/admin/products/{prod_id}/variants',
                json={'sku': 'AF-TEST-100', 'size_ml': 100, 'price': 1999, 'compare_at_price': 'abc'},
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.patch(f'/api/v1/admin/variants/{var_id}', json={'price': 'abc'}).status_code,
            422,
        )
        self.assertEqual(
            self.client.patch(
                f'/api/v1/admin/inventory/{var_id}',
                json={'stock_quantity': 5, 'low_stock_threshold': 'abc'},
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                '/api/v1/admin/coupons',
                json={'code': 'BADPCT', 'discount_type': 'percentage', 'discount_value': 150},
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                '/api/v1/admin/banners',
                json={'title': 'Banner', 'placement': 'hero', 'sort_order': 'abc'},
            ).status_code,
            422,
        )

        # 2. Banner PATCH validates placement, title, sort_order
        banner_res = self.client.post(
            '/api/v1/admin/banners',
            json={'title': 'Valid Hero', 'placement': 'hero', 'sort_order': 1},
        )
        self.assertEqual(banner_res.status_code, 201)
        banner_id = banner_res.get_json()['data']['id']
        self.assertEqual(
            self.client.patch(f'/api/v1/admin/banners/{banner_id}', json={'placement': 'invalid'}).status_code,
            422,
        )

        # 3. Archiving non-existent product returns 404
        self.assertEqual(self.client.delete('/api/v1/admin/products/nonexistent-id').status_code, 404)

        # 4. Upload image for non-existent product returns 404 before touching storage
        valid_png = b'\x89PNG\r\n\x1a\n' + b'\x00' * 16
        self.assertEqual(
            self.client.post(
                '/api/v1/admin/products/nonexistent-id/upload-image',
                data={'file': (io.BytesIO(valid_png), 'ok.png', 'image/png')},
                content_type='multipart/form-data',
            ).status_code,
            404,
        )

        # 5. Deleting primary image resets products.image_url to placeholder
        self.db.tables['product_images'].append({
            'id': 'img-prim-1',
            'product_id': prod_id,
            'image_url': 'https://cdn.example.com/primary.png',
            'is_primary': True,
            'sort_order': 0,
        })
        self.db.tables['products'][0]['image_url'] = 'https://cdn.example.com/primary.png'
        del_img = self.client.delete('/api/v1/admin/images/img-prim-1')
        self.assertEqual(del_img.status_code, 200)
        self.assertEqual(self.db.tables['products'][0]['image_url'], '/static/images/placeholder-bottle.svg')

        # 6. Order cancellation RPC errors map to 409 / 404 instead of 500
        def _fail_cancel(fn_name, params):
            if fn_name == 'cancel_order_atomic':
                raise RuntimeError('ORDER_NOT_CANCELLABLE:cancelled')
            return FakeSupabase.rpc(self.db, fn_name, params)

        with patch.object(self.db, 'rpc', side_effect=_fail_cancel):
            cancel_res = self.client.patch('/api/v1/admin/orders/ord-1/status', json={'status': 'cancelled'})
            self.assertEqual(cancel_res.status_code, 409)

    def test_logout_method_url_validation_commerce_rules_and_inventory_adjust(self):
        self.assertEqual(self.client.get('/admin/logout').status_code, 405)

        self.client.post(
            '/api/v1/admin/login',
            json={'email': 'admin@autofrag.in', 'password': 'StrongAdminPassword123!'},
        )
        self.assertEqual(self.client.post('/admin/logout').status_code, 302)

        with self.assertRaises(ValidationError):
            _validate_safe_url('javascript:alert(1)', 'CTA URL')

        self.client.post(
            '/api/v1/admin/login',
            json={'email': 'admin@autofrag.in', 'password': 'StrongAdminPassword123!'},
        )
        bad_rules = self.client.put(
            '/api/v1/admin/settings/commerce_rules',
            json={'value': {'gst_rate': -0.05}},
        )
        self.assertEqual(bad_rules.status_code, 422)

        var_id = self.db.tables['product_variants'][0]['id']
        inv_res = self.client.patch(
            f'/api/v1/admin/inventory/{var_id}',
            json={'stock_quantity': 25, 'low_stock_threshold': 5, 'note': 'Restock batch'},
        )
        self.assertEqual(inv_res.status_code, 200)
        self.assertEqual(inv_res.get_json()['data']['stock_quantity'], 25)
        self.assertEqual(self.db.tables['inventory'][0]['low_stock_threshold'], 5)

    def test_rate_limiting_and_security_headers(self):
        limiter.reset()
        with patch.dict(os.environ, {'SUPABASE_URL': ''}), patch('app.extensions.create_client', None):
            rl_app = create_app(
                'development',
                config_overrides={
                    'TESTING': False,
                    'WTF_CSRF_ENABLED': False,
                    'DATABASE_MIGRATION': False,
                    'SUPABASE_URL': '',
                    'SECRET_KEY': 'rate-limit-test-key',
                },
            )
        rl_app.extensions['supabase_admin'] = self.db
        rl_app.extensions['supabase_anon'] = self.db
        rl_client = rl_app.test_client()

        for i in range(15):
            res = rl_client.post(
                '/api/v1/admin/login',
                json={'email': 'admin@autofrag.in', 'password': 'wrong'},
                headers={'X-Forwarded-For': f'203.0.113.{i + 1}'},
            )
            self.assertEqual(res.status_code, 401)

        # Spoofing X-Forwarded-For must NOT bypass rate limiting (limit is 15 per 300s)
        blocked = rl_client.post(
            '/api/v1/admin/login',
            json={'email': 'admin@autofrag.in', 'password': 'wrong'},
            headers={'X-Forwarded-For': '198.51.100.99'},
        )
        self.assertEqual(blocked.status_code, 429)

        # Security headers: CSP on pages & Cache-Control on /static/
        home = self.client.get('/')
        self.assertEqual(home.status_code, 200)
        self.assertIn("default-src 'self'", home.headers.get('Content-Security-Policy', ''))

        static_res = self.client.get('/static/images/placeholder-bottle.svg')
        self.assertEqual(static_res.status_code, 200)
        self.assertEqual(static_res.headers.get('Cache-Control'), 'public, max-age=3600')

    def test_admin_audit_logs_customers_pagination_and_json_logging(self):
        import json as json_mod
        import logging
        from app.utils.logging_config import JsonFormatter

        # Verify JsonFormatter produces valid JSON with expected fields
        fmt = JsonFormatter()
        record = logging.LogRecord('autofrag.test', logging.INFO, __file__, 1, 'hello %s', ('world',), None)
        parsed = json_mod.loads(fmt.format(record))
        self.assertEqual(parsed['level'], 'INFO')
        self.assertEqual(parsed['message'], 'hello world')

        # Seed an order and audit log, then verify admin endpoints
        self.db.tables['orders'].append({
            'id': 'ord-cust-1',
            'order_number': 'AF-2026-9901',
            'guest_email': 'vip@autofrag.in',
            'customer_name': 'VIP Buyer',
            'customer_phone': '9876543210',
            'grand_total': 2499.0,
            'status': 'confirmed',
            'payment_status': 'paid',
            'created_at': '2026-12-04T12:00:00Z',
        })
        self.db.tables['audit_logs'].append({
            'id': 'aud-1',
            'action': 'test_action',
            'entity_type': 'orders',
            'entity_id': 'ord-cust-1',
            'metadata': {'admin_email': 'admin@autofrag.in'},
            'created_at': '2026-12-04T12:01:00Z',
        })

        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@autofrag.in'}
            sess['test_admin_role'] = 'super_admin'

        aud_res = self.client.get('/api/v1/admin/audit-logs?limit=10')
        self.assertEqual(aud_res.status_code, 200)
        self.assertEqual(len(aud_res.get_json()['data']), 1)

        cust_res = self.client.get('/api/v1/admin/customers')
        self.assertEqual(cust_res.status_code, 200)
        custs = cust_res.get_json()['data']
        self.assertTrue(any(c['email'] == 'vip@autofrag.in' and c['order_count'] == 1 for c in custs))

        ord_res = self.client.get('/api/v1/admin/orders?limit=1&offset=0')
        self.assertEqual(ord_res.status_code, 200)
        self.assertEqual(len(ord_res.get_json()['data']), 1)

    def test_validation_rate_limit_html_and_pg_error_mapping(self):
        # 1. Boolean / float quantity and rating rejected with 422
        self.assertEqual(
            self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': True}).status_code,
            422,
        )
        self.assertEqual(
            self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 1.5}).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                '/api/v1/products/prod-1/reviews',
                json={
                    'reviewer_name': 'Tester',
                    'reviewer_email': 'tester@example.com',
                    'rating': True,
                    'body': 'Long enough review body for testing.',
                },
            ).status_code,
            422,
        )

        # 2. String "false" in commerce_rules must evaluate False
        from app.services.pricing_service import calculate_order_totals

        totals = calculate_order_totals(
            [{'product_id': 'p1', 'category_id': 'c1', 'unit_price': 1000.0, 'quantity': 1}],
            {'cod_enabled': 'false', 'gst_inclusive': 'false', 'gst_rate': 0.18, 'shipping_fee': 0, 'free_shipping_threshold': 0},
        )
        self.assertFalse(totals['cod_eligible'])
        self.assertFalse(totals['gst_inclusive'])

        # 3. Admin endpoints: delete missing banner -> 404, invalid coupon date -> 422, customers exclude cancelled spend
        self.db.tables['orders'].append({
            'id': 'ord-cancelled-spend',
            'order_number': 'AF-2026-CANC1',
            'guest_email': 'guest1@autofrag.in',
            'customer_name': 'Guest One',
            'customer_phone': '9876543210',
            'grand_total': 5000.0,
            'status': 'cancelled',
            'payment_status': 'failed',
            'created_at': '2026-12-04T12:00:00Z',
        })
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@autofrag.in'}
            sess['test_admin_role'] = 'super_admin'

        self.assertEqual(self.client.delete('/api/v1/admin/banners/nonexistent-banner').status_code, 404)
        self.assertEqual(
            self.client.post(
                '/api/v1/admin/coupons',
                json={'code': 'BADDATE', 'discount_type': 'percentage', 'discount_value': 10, 'expires_at': 'not-a-date'},
            ).status_code,
            422,
        )
        custs = self.client.get('/api/v1/admin/customers').get_json()['data']
        guest_rec = next(c for c in custs if c['email'] == 'guest1@autofrag.in')
        self.assertEqual(guest_rec['total_spent'], 0.0)

        # 4. PostgREST 22P02 / 23505 error mapping returns 404/422/409 instead of 500
        class FakePgErr(Exception):
            def __init__(self, code):
                self.code = code
                super().__init__(f'PG error {code}')

        with patch('app.blueprints.reviews.routes.get_supabase_admin') as mock_sb:
            mock_sb.return_value.table.return_value.select.return_value.eq.return_value.eq.return_value.order.return_value.execute.side_effect = FakePgErr('22P02')
            res_22p02 = self.client.get('/api/v1/products/bad-uuid/reviews')
            self.assertEqual(res_22p02.status_code, 404)

        # 5. GET /admin/login is not rate-limited; POST throttling returns HTML 429
        limiter.reset()
        with patch.dict(os.environ, {'SUPABASE_URL': ''}), patch('app.extensions.create_client', None):
            html_rl_app = create_app(
                'development',
                config_overrides={
                    'TESTING': False,
                    'WTF_CSRF_ENABLED': False,
                    'DATABASE_MIGRATION': False,
                    'SUPABASE_URL': '',
                    'SECRET_KEY': 'html-rl-key',
                },
            )
        html_rl_app.extensions['supabase_admin'] = self.db
        html_rl_app.extensions['supabase_anon'] = self.db
        hc = html_rl_app.test_client()
        for _ in range(25):
            self.assertEqual(hc.get('/admin/login').status_code, 200)
        for _ in range(20):
            self.assertEqual(hc.post('/admin/login', data={'email': 'a@b.com', 'password': 'wrong'}).status_code, 401)
        throttled_login = hc.post('/admin/login', data={'email': 'a@b.com', 'password': 'wrong'})
        self.assertEqual(throttled_login.status_code, 429)
        self.assertIn(b'text/html', throttled_login.content_type.encode('utf-8'))
