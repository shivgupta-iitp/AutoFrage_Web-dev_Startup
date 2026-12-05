"""Integration tests for storefront, cart, checkout, Razorpay flow, RBAC, and SEO."""

import hashlib
import hmac
import json
import os
import unittest
from unittest.mock import patch
from app import create_app
import app.extensions as ext_mod
from tests.fake_supabase import FakeSupabase


class FakeRazorpayOrders:
    def create(self, payload):
        return {'id': 'order_rzp_mock_123', 'amount': payload['amount'], 'currency': 'INR'}


class FakeRazorpayClient:
    def __init__(self):
        self.order = FakeRazorpayOrders()


class AppIntegrationTests(unittest.TestCase):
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
                    'COD_ENABLED': True,
                },
            )
        self.app.extensions['supabase_admin'] = self.db
        self.app.extensions['supabase_anon'] = self.db
        self.app.extensions['razorpay_client'] = FakeRazorpayClient()
        ext_mod.supabase_admin = self.db
        ext_mod.supabase_anon = self.db
        self.client = self.app.test_client()

    def tearDown(self):
        ext_mod.supabase_admin = None
        ext_mod.supabase_anon = None

    def test_storefront_and_unpublished_product_guard(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Velvet Saffron', res.data)
        self.assertNotIn(b'Unpublished Secret', res.data)

        pub = self.client.get('/product/velvet-saffron')
        self.assertEqual(pub.status_code, 200)
        self.assertIn(b'application/ld+json', pub.data)

        draft = self.client.get('/product/unpublished-secret')
        self.assertEqual(draft.status_code, 404)

    def test_seo_and_static_pages(self):
        self.assertEqual(self.client.get('/robots.txt').status_code, 200)
        sitemap = self.client.get('/sitemap.xml')
        self.assertEqual(sitemap.status_code, 200)
        self.assertIn(b'/collections</loc>', sitemap.data)
        self.assertIn(b'/product/velvet-saffron', sitemap.data)
        self.assertNotIn(b'unpublished-secret', sitemap.data)
        self.assertEqual(self.client.get('/policies/grievance').status_code, 200)
        self.assertEqual(self.client.get('/fragrance-finder').status_code, 200)

    def test_guest_cart_checkout_and_razorpay_verification_and_webhook_idempotency(self):
        # 1. Empty cart & populated cart / checkout SSR template checks
        empty_cart = self.client.get('/cart')
        self.assertEqual(empty_cart.status_code, 200)
        self.assertIn(b'Your bag is empty', empty_cart.data)

        add_res = self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 2})
        self.assertEqual(add_res.status_code, 200)
        cart_data = add_res.get_json()['data']
        self.assertEqual(cart_data['item_count'], 2)
        self.assertEqual(cart_data['subtotal'], 4998.0)

        pop_cart = self.client.get('/cart')
        self.assertEqual(pop_cart.status_code, 200)
        self.assertIn(b'Velvet Saffron', pop_cart.data)

        pop_checkout = self.client.get('/checkout')
        self.assertEqual(pop_checkout.status_code, 200)
        self.assertIn(b'Velvet Saffron', pop_checkout.data)

        # 2. Prevent overselling beyond stock (10 available)
        over_res = self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 15})
        self.assertEqual(over_res.status_code, 409)

        # 3. Apply coupon
        coup_res = self.client.post('/api/v1/cart/coupon', json={'code': 'WELCOME10'})
        self.assertEqual(coup_res.status_code, 200)
        self.assertEqual(coup_res.get_json()['data']['discount_total'], 499.8)

        # 4. Create checkout order (server computes price; browser cannot tamper)
        order_res = self.client.post('/api/v1/checkout/orders', json={
            'full_name': 'Ananya Rao',
            'email': 'ananya@example.com',
            'phone': '9876543210',
            'address_line1': '42 Indiranagar 100ft Rd',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'pincode': '560038',
            'payment_method': 'razorpay',
            'idempotency_key': 'idem-key-1',
        })
        self.assertEqual(order_res.status_code, 201)
        order_data = order_res.get_json()['data']
        self.assertEqual(order_data['grand_total'], 4498.2)
        self.assertEqual(order_data['razorpay']['order_id'], 'order_rzp_mock_123')

        # 5. Reject tampered payment signature
        bad_verify = self.client.post('/api/v1/payments/razorpay/verify', json={
            'razorpay_order_id': 'order_rzp_mock_123',
            'razorpay_payment_id': 'pay_mock_999',
            'razorpay_signature': 'invalid_sig',
        })
        self.assertEqual(bad_verify.status_code, 403)

        # 6. Accept valid payment signature
        sig = hmac.new(
            b'rzp_test_secret_123',
            b'order_rzp_mock_123|pay_mock_999',
            hashlib.sha256,
        ).hexdigest()
        good_verify = self.client.post('/api/v1/payments/razorpay/verify', json={
            'razorpay_order_id': 'order_rzp_mock_123',
            'razorpay_payment_id': 'pay_mock_999',
            'razorpay_signature': sig,
        })
        self.assertEqual(good_verify.status_code, 200)
        self.assertEqual(good_verify.get_json()['data']['payment_status'], 'paid')

        # 7. Idempotent webhook replay
        wh_payload = json.dumps({
            'account_id': 'acc_1',
            'event': 'payment.captured',
            'payload': {'payment': {'entity': {'id': 'pay_mock_999', 'order_id': 'order_rzp_mock_123'}}},
        }).encode('utf-8')
        wh_sig = hmac.new(b'rzp_wh_secret_123', wh_payload, hashlib.sha256).hexdigest()

        wh1 = self.client.post('/api/v1/payments/razorpay/webhook', data=wh_payload, content_type='application/json', headers={'X-Razorpay-Signature': wh_sig})
        self.assertEqual(wh1.status_code, 200)
        wh2 = self.client.post('/api/v1/payments/razorpay/webhook', data=wh_payload, content_type='application/json', headers={'X-Razorpay-Signature': wh_sig})
        self.assertEqual(wh2.status_code, 200)
        self.assertTrue(wh2.get_json()['data']['already_processed'])

    def test_admin_rbac_protection(self):
        # Anonymous blocked
        self.assertEqual(self.client.get('/admin').status_code, 302)
        self.assertEqual(self.client.get('/api/v1/admin/overview').status_code, 401)

        # Authenticated non-admin customer blocked
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'cust-1', 'email': 'cust@example.com'}
        self.assertEqual(self.client.get('/api/v1/admin/overview').status_code, 403)

        # Authenticated admin allowed (via authoritative admin_roles table)
        self.db.tables['admin_roles'].append({'user_id': 'admin-1', 'role': 'super_admin'})
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@example.com'}
        ok_res = self.client.get('/api/v1/admin/overview')
        self.assertEqual(ok_res.status_code, 200)
        self.assertIn('total_revenue', ok_res.get_json()['data'])

    def test_csrf_enforcement_and_content_forms(self):
        # Create an app with CSRF active (not disabled by TestingConfig)
        with patch.dict(os.environ, {'SUPABASE_URL': ''}), patch('app.extensions.create_client', None):
            csrf_app = create_app(
                'development',
                config_overrides={
                    'TESTING': False,
                    'WTF_CSRF_ENABLED': True,
                    'DATABASE_MIGRATION': False,
                    'SUPABASE_URL': '',
                    'SECRET_KEY': 'csrf-test-key',
                },
            )
        csrf_app.extensions['supabase_admin'] = self.db
        csrf_app.extensions['supabase_anon'] = self.db
        client = csrf_app.test_client()

        # Missing CSRF token -> 403
        blocked = client.post('/api/v1/newsletter/subscribe', json={'email': 'user@example.com'})
        self.assertEqual(blocked.status_code, 403)

        # Fetch homepage to initialize CSRF token in session
        home = client.get('/')
        self.assertEqual(home.status_code, 200)
        with client.session_transaction() as sess:
            token = sess['_csrf_token']

        ok = client.post(
            '/api/v1/newsletter/subscribe',
            json={'email': 'user@example.com'},
            headers={'X-CSRF-Token': token},
        )
        self.assertEqual(ok.status_code, 201)

        contact_ok = client.post(
            '/api/v1/contact',
            json={
                'name': 'Rohan Verma',
                'email': 'rohan@example.com',
                'phone': '9876543210',
                'category': 'grievance',
                'subject': 'Order inquiry',
                'message': 'Checking surface courier delivery status for my PIN code.',
            },
            headers={'X-CSRF-Token': token},
        )
        self.assertEqual(contact_ok.status_code, 201)

    def test_admin_product_and_order_management_and_customer_ownership(self):
        self.db.tables['admin_roles'].append({'user_id': 'admin-1', 'role': 'super_admin'})
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@example.com'}

        prod_res = self.client.post('/api/v1/admin/products', json={
            'name': 'Amber Vetiver',
            'fragrance_family': 'Woody',
            'gender': 'unisex',
            'base_price': 2699,
            'size_ml': 50,
            'sku': 'AF-AV-50',
            'stock_quantity': 15,
            'is_published': True,
        })
        self.assertEqual(prod_res.status_code, 201)

        # Guest confirmation without token must be forbidden
        self.db.tables['orders'].append({
            'id': 'ord-99',
            'order_number': 'AF-20261204-AAAAAA',
            'user_id': 'other-user',
            'guest_email': 'other@example.com',
            'customer_name': 'Other User',
            'customer_phone': '+919876543210',
            'status': 'confirmed',
            'payment_method': 'razorpay',
            'payment_status': 'paid',
            'subtotal': 2499.0,
            'discount_total': 0.0,
            'shipping_fee': 0.0,
            'tax_total': 381.2,
            'grand_total': 2499.0,
            'shipping_address_snapshot': {},
            'created_at': '2026-12-04T00:00:00Z',
        })
        cust_client = self.app.test_client()
        with cust_client.session_transaction() as sess:
            sess['test_user'] = {'id': 'cust-1', 'email': 'cust@example.com'}
        forbidden_order = cust_client.get('/order-confirmation/AF-20261204-AAAAAA')
        self.assertEqual(forbidden_order.status_code, 403)

        # Retired customer auth & account routes return 404
        anon_client = self.app.test_client()
        for retired in ('/login', '/register', '/forgot-password', '/reset-password', '/account'):
            self.assertEqual(anon_client.get(retired).status_code, 404)

        # Admin SSR dashboard renders cleanly for authenticated admin
        admin_ssr = self.client.get('/admin')
        self.assertEqual(admin_ssr.status_code, 200)
        self.assertIn(b'Admin Dashboard', admin_ssr.data)

    def test_expanded_admin_operations_and_policy_overrides(self):
        self.db.tables['admin_roles'].append({'user_id': 'admin-1', 'role': 'super_admin'})
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@example.com'}

        # 1. Admin variant creation & price update
        var_res = self.client.post('/api/v1/admin/products/prod-1/variants', json={
            'size_ml': 100,
            'sku': 'AF-VS-100',
            'price': 3999,
            'stock_quantity': 12,
        })
        self.assertEqual(var_res.status_code, 201)
        new_var_id = var_res.get_json()['data']['id']

        var_patch = self.client.patch(f'/api/v1/admin/variants/{new_var_id}', json={'price': 3799})
        self.assertEqual(var_patch.status_code, 200)
        self.assertEqual(var_patch.get_json()['data']['price'], 3799.0)

        # 2. Admin notes assignment & primary image switch
        notes_res = self.client.put('/api/v1/admin/products/prod-1/notes', json={
            'top': ['note-1'],
            'heart': [],
            'base': [],
        })
        self.assertEqual(notes_res.status_code, 200)
        self.assertEqual(notes_res.get_json()['data']['assigned'], 1)

        img_res = self.client.patch('/api/v1/admin/images/img-1/primary')
        self.assertEqual(img_res.status_code, 200)

        # 3. Admin order search, coupon toggle, banner CRUD, custom policy, and message status
        self.db.tables['orders'].append({
            'id': 'ord-search-1',
            'order_number': 'AF-20261204-SEARCH1',
            'user_id': None,
            'guest_email': 'meera@example.com',
            'customer_name': 'Meera Nair',
            'customer_phone': '+919876543210',
            'status': 'confirmed',
            'payment_method': 'razorpay',
            'payment_status': 'paid',
            'grand_total': 2499.0,
            'order_items': [{'product_name': 'Velvet Saffron', 'size_label': '50 ml', 'quantity': 1, 'line_total': 2499.0}],
            'shipment_events': [{'status': 'confirmed', 'note': 'Order confirmed', 'created_at': '2026-12-04T00:00:00Z'}],
            'created_at': '2026-12-04T00:00:00Z',
        })
        orders_res = self.client.get('/api/v1/admin/orders?q=Meera&status=confirmed')
        self.assertEqual(orders_res.status_code, 200)
        self.assertEqual(len(orders_res.get_json()['data']), 1)

        coup_toggle = self.client.patch('/api/v1/admin/coupons/coup-1', json={'is_active': False})
        self.assertEqual(coup_toggle.status_code, 200)
        self.assertFalse(coup_toggle.get_json()['data']['is_active'])

        banner_res = self.client.post('/api/v1/admin/banners', json={
            'placement': 'promo',
            'title': 'Winter Reserve Launch',
            'cta_label': 'Explore',
            'cta_url': '/shop',
        })
        self.assertEqual(banner_res.status_code, 201)
        banner_id = banner_res.get_json()['data']['id']
        self.assertEqual(self.client.patch(f'/api/v1/admin/banners/{banner_id}', json={'is_active': False}).status_code, 200)
        self.assertEqual(self.client.delete(f'/api/v1/admin/banners/{banner_id}').status_code, 200)

        pol_res = self.client.put('/api/v1/admin/settings/policies', json={
            'is_public': True,
            'value': {'shipping': 'Custom surface courier policy paragraph.'},
        })
        self.assertEqual(pol_res.status_code, 200)
        pol_page = self.client.get('/policies/shipping')
        self.assertIn(b'Custom surface courier policy paragraph.', pol_page.data)

        self.db.tables['contact_messages'].append({
            'id': 'msg-1',
            'name': 'Rohan',
            'email': 'rohan@example.com',
            'subject': 'Test',
            'message': 'Test message body',
            'category': 'general',
            'status': 'open',
        })
        msg_patch = self.client.patch('/api/v1/admin/messages/msg-1', json={'status': 'resolved'})
        self.assertEqual(msg_patch.status_code, 200)
        self.assertEqual(msg_patch.get_json()['data']['status'], 'resolved')

    def test_direct_guest_track_order_and_standalone_admin_login(self):
        # 1. Login-free /track-order lookup by email or phone
        self.db.tables['orders'].append({
            'id': 'ord-track-1',
            'order_number': 'AF-20261204-TRACK1',
            'user_id': None,
            'guest_email': 'buyer@example.com',
            'customer_name': 'Karan Mehta',
            'customer_phone': '+919876543210',
            'status': 'shipped',
            'payment_method': 'cod',
            'payment_status': 'cod_pending',
            'courier_name': 'BlueDart Surface',
            'tracking_number': 'BD123456',
            'grand_total': 2499.0,
            'shipping_address_snapshot': {
                'address_line1': '44 Residency Road',
                'city': 'Bengaluru',
                'state': 'Karnataka',
                'pincode': '560001',
            },
        })
        self.db.tables['order_items'].append({
            'id': 'oi-track-1',
            'order_id': 'ord-track-1',
            'product_name': 'Velvet Saffron',
            'size_label': '50 ml',
            'quantity': 1,
            'line_total': 2499.0,
        })
        self.db.tables['shipment_events'].append({
            'id': 'se-track-1',
            'order_id': 'ord-track-1',
            'status': 'shipped',
            'note': 'Dispatched',
            'created_at': '2026-12-04T00:00:00Z',
        })
        anon = self.app.test_client()
        self.assertEqual(anon.get('/track-order').status_code, 200)

        wrong = anon.post('/track-order', data={'order_number': 'AF-20261204-TRACK1', 'contact': 'wrong@example.com'})
        self.assertIn(b'No matching order', wrong.data)

        ok_email = anon.post('/track-order', data={'order_number': 'AF-20261204-TRACK1', 'contact': 'buyer@example.com'})
        self.assertIn(b'BlueDart Surface', ok_email.data)
        self.assertIn(b'BD123456', ok_email.data)
        self.assertEqual(ok_email.data.count(b'44 Residency Road'), 1)
        self.assertEqual(ok_email.data.count(b'44 Residency Road'), 1)

        health_resp = anon.get('/health')
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.get_json(), {'ok': True, 'status': 'healthy'})
        self.assertEqual(ok_email.data.count(b'44 Residency Road'), 1)

        health = anon.get('/health')
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json(), {'ok': True, 'status': 'healthy'})
        self.assertEqual(ok_email.data.count(b'44 Residency Road'), 1)

        health = anon.get('/health')
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json(), {'ok': True, 'status': 'healthy'})

        ok_phone = anon.post('/track-order', data={'order_number': 'AF-20261204-TRACK1', 'contact': '9876543210'})
        self.assertIn(b'Velvet Saffron', ok_phone.data)

        # 2. Standalone /admin/login without Supabase Auth
        with patch.dict(os.environ, {'SUPABASE_URL': ''}), patch('app.extensions.create_client', None):
            admin_app = create_app(
                'testing',
                config_overrides={
                    'SUPABASE_URL': '',
                    'ADMIN_LOGIN_EMAIL': 'owner@autofrag.example',
                    'ADMIN_LOGIN_PASSWORD': 'owner-secret-password',
                },
            )
        admin_app.extensions['supabase_admin'] = self.db
        admin_app.extensions['supabase_anon'] = self.db
        ac = admin_app.test_client()

        redir = ac.get('/admin')
        self.assertEqual(redir.status_code, 302)
        self.assertIn('/admin/login', redir.headers['Location'])
        self.assertFalse(redir.headers['Location'].endswith('?'))

        evil_next = ac.get('/admin/login?next=https://evil.example/phish')
        self.assertEqual(evil_next.status_code, 200)
        self.assertNotIn(b'evil.example', evil_next.data)
        self.assertIn(b'data-next="/admin"', evil_next.data)

        bad_login = ac.post('/api/v1/admin/login', json={'email': 'owner@autofrag.example', 'password': 'wrong'})
        self.assertEqual(bad_login.status_code, 401)

        ok_login = ac.post('/api/v1/admin/login', json={'email': 'owner@autofrag.example', 'password': 'owner-secret-password'})
        self.assertEqual(ok_login.status_code, 200)
        self.assertEqual(ac.get('/admin').status_code, 200)

        ac.post('/admin/logout')
        self.assertEqual(ac.get('/admin').status_code, 302)

    def test_health_endpoint(self):
        resp = self.client.get('/health')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json(), {'ok': True, 'status': 'healthy'})

    def test_cod_checkout_confirmation_and_cod_max_amount(self):
        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 1})
        self.client.post('/api/v1/cart/coupon', json={'code': 'WELCOME10'})

        cod_res = self.client.post('/api/v1/checkout/orders', json={
            'full_name': 'Priya Sharma',
            'email': 'priya@example.com',
            'phone': '9876543210',
            'address_line1': '12 MG Road',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'pincode': '560001',
            'payment_method': 'cod',
            'idempotency_key': 'cod-idem-1',
        })
        self.assertEqual(cod_res.status_code, 201)
        data = cod_res.get_json()['data']
        self.assertEqual(data['payment_method'], 'cod')
        self.assertEqual(data['payment_status'], 'cod_pending')
        self.assertEqual(self.db.tables['inventory'][0]['stock_quantity'], 9)

        conf = self.client.get(f"/order-confirmation/{data['order_number']}?token={data['confirmation_token']}")
        self.assertEqual(conf.status_code, 200)
        self.assertIn(data['order_number'].encode('utf-8'), conf.data)

        # Exceeding cod_max_amount (default 15000) must be rejected with 422
        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 7})
        cod_reject = self.client.post('/api/v1/checkout/orders', json={
            'full_name': 'Priya Sharma',
            'email': 'priya@example.com',
            'phone': '9876543210',
            'address_line1': '12 MG Road',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'pincode': '560001',
            'payment_method': 'cod',
        })
        self.assertEqual(cod_reject.status_code, 422)

    def test_payment_failed_page_razorpay_unconfigured_and_order_create_failure(self):
        fail_page = self.client.get('/checkout/payment-failed?order_number=AF-FAIL-1&reason=Cancelled')
        self.assertEqual(fail_page.status_code, 200)
        self.assertIn(b'AF-FAIL-1', fail_page.data)

        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 1})
        payload = {
            'full_name': 'Aarav Patel',
            'email': 'aarav@example.com',
            'phone': '9876543210',
            'address_line1': '88 Ring Road',
            'city': 'Ahmedabad',
            'state': 'Gujarat',
            'pincode': '380015',
            'payment_method': 'razorpay',
        }

        # Razorpay unconfigured -> 503
        self.app.extensions['razorpay_client'] = None
        with patch('app.extensions.razorpay_client', None):
            unconf = self.client.post('/api/v1/checkout/orders', json=payload)
            self.assertEqual(unconf.status_code, 503)

        # Razorpay order.create failure -> 502 and reserved stock released via cancel_order_atomic
        class FailingOrders:
            def create(self, _p):
                raise RuntimeError('Razorpay gateway timeout')

        class FailingRzp:
            order = FailingOrders()

        self.app.extensions['razorpay_client'] = FailingRzp()
        fail_res = self.client.post('/api/v1/checkout/orders', json=payload)
        self.assertEqual(fail_res.status_code, 502)
        self.assertEqual(self.db.tables['inventory'][0]['reserved_quantity'], 0)
        self.assertEqual(self.db.tables['orders'][-1]['status'], 'cancelled')

    def test_checkout_idempotency_verify_replay_and_admin_cancel_restores_stock_and_coupon(self):
        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 2})
        self.client.post('/api/v1/cart/coupon', json={'code': 'WELCOME10'})

        payload = {
            'full_name': 'Neha Kulkarni',
            'email': 'neha@example.com',
            'phone': '9876543210',
            'address_line1': '10 FC Road',
            'city': 'Pune',
            'state': 'Maharashtra',
            'pincode': '411004',
            'payment_method': 'razorpay',
            'idempotency_key': 'rzp-idem-replay-1',
        }
        r1 = self.client.post('/api/v1/checkout/orders', json=payload)
        self.assertEqual(r1.status_code, 201)
        r2 = self.client.post('/api/v1/checkout/orders', json=payload)
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r1.get_json()['data']['order_id'], r2.get_json()['data']['order_id'])
        self.assertEqual(r2.get_json()['data']['razorpay']['order_id'], 'order_rzp_mock_123')

        sig = hmac.new(
            b'rzp_test_secret_123',
            b'order_rzp_mock_123|pay_replay_1',
            hashlib.sha256,
        ).hexdigest()
        v1 = self.client.post('/api/v1/payments/razorpay/verify', json={
            'razorpay_order_id': 'order_rzp_mock_123',
            'razorpay_payment_id': 'pay_replay_1',
            'razorpay_signature': sig,
        })
        self.assertEqual(v1.status_code, 200)
        v2 = self.client.post('/api/v1/payments/razorpay/verify', json={
            'razorpay_order_id': 'order_rzp_mock_123',
            'razorpay_payment_id': 'pay_replay_1',
            'razorpay_signature': sig,
        })
        self.assertEqual(v2.status_code, 200)
        self.assertEqual(v2.get_json()['data']['payment_status'], 'paid')

        # Stock was deducted on verify (10 -> 8), coupon redemption_count is 1
        self.assertEqual(self.db.tables['inventory'][0]['stock_quantity'], 8)
        self.assertEqual(self.db.tables['coupons'][0]['redemption_count'], 1)

        # Admin cancels the order -> stock & coupon restored
        self.db.tables['admin_roles'].append({'user_id': 'admin-1', 'role': 'super_admin'})
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@example.com'}
        cancel = self.client.patch(
            f"/api/v1/admin/orders/{r1.get_json()['data']['order_id']}/status",
            json={'status': 'cancelled', 'note': 'Customer requested cancellation'},
        )
        self.assertEqual(cancel.status_code, 200)
        self.assertEqual(self.db.tables['inventory'][0]['stock_quantity'], 10)
        self.assertEqual(self.db.tables['coupons'][0]['redemption_count'], 0)

    def test_catalog_shop_collections_pincodes_and_fragrance_finder(self):
        shop = self.client.get('/shop?q=Velvet&family=Oriental&sort=price_asc&page=1')
        self.assertEqual(shop.status_code, 200)
        self.assertIn(b'Velvet Saffron', shop.data)

        col = self.client.get('/collections/signature-reserve')
        self.assertEqual(col.status_code, 200)
        self.assertIn(b'Signature Reserve', col.data)

        prods = self.client.get('/api/v1/products?ids=prod-1,prod-draft')
        self.assertEqual(prods.status_code, 200)
        items = prods.get_json()['data']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['id'], 'prod-1')

        facets = self.client.get('/api/v1/products/facets')
        self.assertEqual(facets.status_code, 200)
        self.assertIn('families', facets.get_json()['data'])

        pin_ok = self.client.get('/api/v1/pincodes/560001/check')
        self.assertEqual(pin_ok.status_code, 200)
        self.assertTrue(pin_ok.get_json()['data']['serviceable'])

        pin_bad = self.client.get('/api/v1/pincodes/012345/check')
        self.assertEqual(pin_bad.status_code, 422)

        rec = self.client.post('/api/v1/fragrance-finder/recommend', json={
            'family': 'oriental',
            'intensity': 'bold',
            'occasion': 'dates',
            'notes': ['saffron'],
            'budget': '2000_3500',
        })
        self.assertEqual(rec.status_code, 200)
        matches = rec.get_json()['data']['matches']
        self.assertGreaterEqual(len(matches), 1)
        for match in matches:
            self.assertIn('in_stock', match['product'])
            self.assertIsInstance(match['product']['in_stock'], bool)
            self.assertIn('default_variant', match['product'])
            if match['product']['default_variant'] is not None:
                self.assertIn('id', match['product']['default_variant'])
                self.assertIn('size_label', match['product']['default_variant'])
        self.assertTrue(matches[0]['product']['in_stock'])
        self.assertIsNotNone(matches[0]['product']['default_variant'])

    def test_cart_mutations_coupons_and_reviews_moderation(self):
        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 1})

        # PATCH valid & invalid
        bad_patch = self.client.patch('/api/v1/cart/items/var-1', json={'quantity': 'abc'})
        self.assertEqual(bad_patch.status_code, 422)

        ok_patch = self.client.patch('/api/v1/cart/items/var-1', json={'quantity': 2})
        self.assertEqual(ok_patch.status_code, 200)
        self.assertEqual(ok_patch.get_json()['data']['item_count'], 2)

        # Validate coupon & remove coupon
        val_coup = self.client.post('/api/v1/coupons/validate', json={'code': 'WELCOME10'})
        self.assertEqual(val_coup.status_code, 200)
        self.assertEqual(val_coup.get_json()['data']['discount_total'], 499.8)

        rem_coup = self.client.post('/api/v1/cart/coupon', json={'code': ''})
        self.assertEqual(rem_coup.status_code, 200)
        self.assertEqual(rem_coup.get_json()['data']['discount_total'], 0.0)

        # DELETE cart item
        del_item = self.client.delete('/api/v1/cart/items/var-1')
        self.assertEqual(del_item.status_code, 200)
        self.assertEqual(del_item.get_json()['data']['item_count'], 0)

        # Public reviews & admin moderation
        self.db.tables['reviews'].append({
            'id': 'rev-1',
            'product_id': 'prod-1',
            'user_id': 'cust-1',
            'rating': 5,
            'title': 'Long lasting',
            'body': 'Projects well all evening.',
            'status': 'pending',
            'is_verified_purchase': True,
            'created_at': '2026-12-04T00:00:00Z',
        })
        pub_before = self.client.get('/api/v1/products/prod-1/reviews')
        self.assertEqual(pub_before.status_code, 200)
        self.assertEqual(pub_before.get_json()['data'], [])

        self.db.tables['admin_roles'].append({'user_id': 'admin-1', 'role': 'super_admin'})
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@example.com'}
        mod_res = self.client.patch('/api/v1/admin/reviews/rev-1', json={'status': 'approved'})
        self.assertEqual(mod_res.status_code, 200)

        pub_after = self.client.get('/api/v1/products/prod-1/reviews')
        self.assertEqual(pub_after.status_code, 200)
        self.assertEqual(len(pub_after.get_json()['data']), 1)

    def test_collections_index_guest_review_and_admin_archive_coupon_delete(self):
        # /collections index renders active house collections
        col_resp = self.client.get('/collections')
        self.assertEqual(col_resp.status_code, 200)
        self.assertIn(b'Signature Reserve', col_resp.data)

        # Shop quick-filter highlights Discovery Sets without highlighting All
        ds_resp = self.client.get('/shop?category=discovery-sets')
        self.assertEqual(ds_resp.status_code, 200)
        ds_html = ds_resp.get_data(as_text=True)
        self.assertIn('<a href="/shop" class="">All</a>', ds_html)
        self.assertIn('<a href="/shop?category=discovery-sets" class="active">Discovery Sets</a>', ds_html)

        # Shop category or family filters do not give the All link class="active"
        for url in ('/shop?category=gift-collections', '/shop?family=Woody'):
            filtered_resp = self.client.get(url)
            self.assertEqual(filtered_resp.status_code, 200)
            filtered_html = filtered_resp.get_data(as_text=True)
            self.assertNotIn('<a href="/shop" class="active">All</a>', filtered_html)
            self.assertIn('<a href="/shop" class="">All</a>', filtered_html)

        # Guest review submission enters pending moderation
        rev_post = self.client.post('/api/v1/products/prod-1/reviews', json={
            'reviewer_name': 'Ananya QA',
            'reviewer_email': 'ananya.qa@example.com',
            'rating': 5,
            'title': 'Rich saffron drydown',
            'body': 'Lasts over eight hours on skin and feels refined.',
        })
        self.assertEqual(rev_post.status_code, 201)
        self.assertEqual(rev_post.get_json()['data']['status'], 'pending')

        # Duplicate guest review from same email is rejected
        rev_dup = self.client.post('/api/v1/products/prod-1/reviews', json={
            'reviewer_name': 'Ananya QA',
            'reviewer_email': 'ananya.qa@example.com',
            'rating': 4,
            'body': 'Trying to submit a duplicate review here.',
        })
        self.assertEqual(rev_dup.status_code, 422)

        # Admin product archive, unarchive to draft, & permanent delete + coupon delete + newsletter list
        self.db.tables['admin_roles'].append({'user_id': 'admin-1', 'role': 'super_admin'})
        with self.client.session_transaction() as sess:
            sess['test_user'] = {'id': 'admin-1', 'email': 'admin@example.com'}

        arch_resp = self.client.delete('/api/v1/admin/products/prod-1')
        self.assertEqual(arch_resp.status_code, 200)
        prod_row = next(p for p in self.db.tables['products'] if p['id'] == 'prod-1')
        self.assertTrue(prod_row['is_archived'])
        self.assertFalse(prod_row['is_published'])

        unarch_resp = self.client.patch(
            '/api/v1/admin/products/prod-1',
            json={'is_archived': False, 'is_published': False},
        )
        self.assertEqual(unarch_resp.status_code, 200)
        self.assertFalse(prod_row['is_archived'])
        self.assertFalse(prod_row['is_published'])

        perm_resp = self.client.delete('/api/v1/admin/products/prod-1?permanent=1')
        self.assertEqual(perm_resp.status_code, 200)
        self.assertFalse(any(p['id'] == 'prod-1' for p in self.db.tables['products']))

        coup_del = self.client.delete('/api/v1/admin/coupons/coup-1')
        self.assertEqual(coup_del.status_code, 200)
        self.assertFalse(any(c['id'] == 'coup-1' for c in self.db.tables['coupons']))

        news_list = self.client.get('/api/v1/admin/newsletter')
        self.assertEqual(news_list.status_code, 200)

    def test_home_reviews_route_aliases_shop_per_page_and_cod_idempotency(self):
        # 1. Approved guest review renders reviewer_name on homepage and caches cleanly
        self.db.tables['reviews'].append({
            'id': 'rev-guest-home',
            'product_id': 'prod-1',
            'reviewer_name': 'Meera Guest',
            'reviewer_email': 'meera.guest@example.com',
            'rating': 5,
            'title': 'Exquisite Longevity',
            'body': 'Lasted all evening with warm saffron.',
            'is_verified_purchase': True,
            'status': 'approved',
            'created_at': '2026-12-05T10:00:00Z',
        })
        home = self.client.get('/')
        self.assertEqual(home.status_code, 200)
        self.assertIn(b'Meera Guest', home.data)
        self.assertIn(b'Exquisite Longevity', home.data)

        # 2. Route aliases /story and /products/<slug> redirect cleanly
        self.assertEqual(self.client.get('/story').status_code, 301)
        self.assertEqual(self.client.get('/products/velvet-saffron').status_code, 301)

        # 3. /shop honors per_page and renders pagination links when needed
        shop_paged = self.client.get('/shop?per_page=1&page=1')
        self.assertEqual(shop_paged.status_code, 200)
        self.assertIn(b'Showing 1 of', shop_paged.data)

        # 4. COD idempotent replay works even after cart is cleared by initial COD checkout
        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 1})
        cod_payload = {
            'full_name': 'Karan Rao',
            'email': 'karan@example.com',
            'phone': '9876543210',
            'address_line1': '15 Brigade Road',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'pincode': '560001',
            'payment_method': 'cod',
            'idempotency_key': 'cod-replay-after-clear',
        }
        first = self.client.post('/api/v1/checkout/orders', json=cod_payload)
        self.assertEqual(first.status_code, 201)
        replay = self.client.post('/api/v1/checkout/orders', json=cod_payload)
        self.assertEqual(replay.status_code, 201)
        self.assertEqual(first.get_json()['data']['order_id'], replay.get_json()['data']['order_id'])

        # 5. Zero-total Razorpay order is rejected cleanly with 422 instead of 502
        self.db.tables['site_settings'].append({
            'key': 'commerce_rules',
            'value': {'shipping_fee': 0, 'free_shipping_threshold': 0, 'gst_rate': 0.18, 'gst_inclusive': True, 'cod_enabled': True, 'cod_max_amount': 15000},
            'is_public': True,
        })
        self.db.tables['coupons'].append({
            'id': 'coup-free',
            'code': 'FREE100',
            'discount_type': 'percentage',
            'discount_value': 100,
            'min_purchase_amount': 0,
            'per_customer_limit': 5,
            'redemption_count': 0,
            'is_active': True,
        })
        self.client.post('/api/v1/cart/items', json={'variant_id': 'var-1', 'quantity': 1})
        self.client.post('/api/v1/cart/coupon', json={'code': 'FREE100'})
        zero_rzp = self.client.post('/api/v1/checkout/orders', json={
            **cod_payload,
            'payment_method': 'razorpay',
            'idempotency_key': 'zero-rzp-1',
        })
        self.assertEqual(zero_rzp.status_code, 422)


if __name__ == '__main__':
    unittest.main()
