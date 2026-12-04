"""Unit tests for server-side pricing, coupons, Indian validators, and quiz scoring."""

import unittest
from app.services.order_payment_service import (
    verify_razorpay_payment_signature,
    verify_razorpay_webhook_signature,
)
from app.services.pricing_service import calculate_order_totals, evaluate_coupon
from app.services.quiz_service import score_products_for_quiz
from app.utils.formatting import format_inr
from app.utils.responses import ValidationError
from app.validators.schemas import (
    validate_address_payload,
    validate_email,
    validate_indian_phone,
    validate_pincode,
)


class PricingAndValidationTests(unittest.TestCase):
    def test_format_inr_indian_grouping(self):
        self.assertEqual(format_inr(999), '₹999')
        self.assertEqual(format_inr(2499), '₹2,499')
        self.assertEqual(format_inr(125000), '₹1,25,000')
        self.assertEqual(format_inr(1999.5), '₹1,999.50')

    def test_indian_validators(self):
        self.assertEqual(validate_email('  Test@Autofrag.IN '), 'test@autofrag.in')
        self.assertEqual(validate_indian_phone('9876543210'), '+919876543210')
        self.assertEqual(validate_indian_phone('+91 98765 43210'), '+919876543210')
        self.assertEqual(validate_pincode('400001'), '400001')

        with self.assertRaises(ValidationError):
            validate_indian_phone('1234567890')
        with self.assertRaises(ValidationError):
            validate_pincode('012345')
        with self.assertRaises(ValidationError):
            validate_address_payload({
                'full_name': 'Aarav Mehta',
                'phone': '9876543210',
                'address_line1': '12 Marine Drive',
                'city': 'Mumbai',
                'state': 'InvalidState',
                'pincode': '400001',
            })

    def test_server_side_pricing_and_coupon_caps(self):
        items = [{'product_id': 'p1', 'category_id': 'c1', 'unit_price': 2499.0, 'quantity': 1}]
        rules = {
            'gst_rate': 0.18,
            'gst_inclusive': True,
            'shipping_fee': 99,
            'free_shipping_threshold': 1999,
            'cod_enabled': True,
            'cod_max_amount': 5000,
        }
        coupon = {
            'code': 'WELCOME10',
            'discount_type': 'percentage',
            'discount_value': 10,
            'min_purchase_amount': 1499,
            'max_discount_amount': 500,
            'per_customer_limit': 1,
            'redemption_count': 0,
            'is_active': True,
        }
        totals = calculate_order_totals(items, rules, coupon=coupon)
        self.assertEqual(totals['subtotal'], 2499.0)
        self.assertEqual(totals['discount_total'], 249.9)
        self.assertEqual(totals['shipping_fee'], 0.0)
        self.assertEqual(totals['grand_total'], 2249.1)
        self.assertTrue(totals['cod_eligible'])

    def test_coupon_min_spend_and_expiry(self):
        coupon = {
            'code': 'EXPIRED',
            'discount_type': 'fixed',
            'discount_value': 300,
            'min_purchase_amount': 2000,
            'expires_at': '2020-01-01T00:00:00+00:00',
            'is_active': True,
        }
        with self.assertRaises(ValidationError):
            evaluate_coupon(coupon, [{'line_total': 2500}], 2500)

        coupon['expires_at'] = None
        with self.assertRaises(ValidationError):
            evaluate_coupon(coupon, [{'line_total': 1000}], 1000)

    def test_quiz_scoring_explains_matches(self):
        products = [{
            'id': 'p1',
            'name': 'Velvet Saffron',
            'fragrance_family': 'Oriental',
            'intensity': 'bold',
            'occasions': ['dates'],
            'gender': 'unisex',
            'base_price': 2499,
            'min_price': 2499,
            'is_published': True,
            'notes_by_layer': {'top': [{'name': 'Saffron', 'slug': 'saffron'}], 'heart': [], 'base': []},
        }]
        matches = score_products_for_quiz(products, {
            'family': 'oriental',
            'intensity': 'bold',
            'occasion': 'dates',
            'notes': ['saffron'],
            'budget': '2000_3500',
        })
        self.assertEqual(len(matches), 1)
        self.assertGreaterEqual(matches[0]['score'], 80)
        self.assertTrue(any('Saffron' in r for r in matches[0]['reasons']))

    def test_razorpay_hmac_verification(self):
        import hashlib
        import hmac

        secret = 'rzp_test_secret_123'
        order_id = 'order_ABC'
        payment_id = 'pay_XYZ'
        sig = hmac.new(secret.encode(), f'{order_id}|{payment_id}'.encode(), hashlib.sha256).hexdigest()

        self.assertTrue(verify_razorpay_payment_signature(order_id, payment_id, sig, secret))
        self.assertFalse(verify_razorpay_payment_signature(order_id, payment_id, 'tampered', secret))

        body = b'{"event":"payment.captured"}'
        wh_secret = 'wh_secret_123'
        wh_sig = hmac.new(wh_secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertTrue(verify_razorpay_webhook_signature(body, wh_sig, wh_secret))
        self.assertFalse(verify_razorpay_webhook_signature(body, 'bad', wh_secret))

    def test_env_commerce_defaults_apply_when_db_not_overridden(self):
        from app import create_app
        from app.services.content_service import get_public_site_settings
        from app.utils.cache import storefront_cache
        from tests.fake_supabase import FakeSupabase

        db = FakeSupabase()
        app = create_app('testing', config_overrides={
            'DEFAULT_GST_RATE': 0.12,
            'DEFAULT_SHIPPING_FEE': 149.0,
            'FREE_SHIPPING_THRESHOLD': 2500.0,
            'COD_ENABLED': False,
            'COD_MAX_ORDER_AMOUNT': 3000.0,
        })
        app.extensions['supabase_admin'] = db
        app.extensions['supabase_anon'] = db
        storefront_cache.invalidate()

        with app.app_context():
            rules = get_public_site_settings()['commerce_rules']
            self.assertEqual(rules['gst_rate'], 0.12)
            self.assertEqual(rules['shipping_fee'], 149.0)
            self.assertEqual(rules['free_shipping_threshold'], 2500.0)
            self.assertFalse(rules['cod_enabled'])
            self.assertEqual(rules['cod_max_amount'], 3000.0)


if __name__ == '__main__':
    unittest.main()
