"""Razorpay signature verification and idempotent webhook endpoints."""

from flask import Blueprint, g, request, session
from app.middleware.auth import csrf_protect, read_guest_cart_token
from app.services.order_payment_service import (
    process_razorpay_webhook,
    verify_and_complete_razorpay_payment,
)
from app.utils.rate_limit import rate_limit
from app.utils.responses import api_ok

payments_bp = Blueprint('payments_api', __name__, url_prefix='/api/v1/payments')


@payments_bp.route('/razorpay/verify', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=20, window_seconds=300, scope='payment_verify')
def verify_razorpay_payment():
    data = request.get_json(silent=True) or {}
    guest_token = read_guest_cart_token()
    result = verify_and_complete_razorpay_payment(data, user_id=None, guest_token=guest_token)
    if result.get('order_number'):
        session['last_order_number'] = result['order_number']
    return api_ok(result, message='Payment verified successfully.')


@payments_bp.route('/razorpay/webhook', methods=['POST'])
def razorpay_webhook():
    raw_body = request.get_data()
    sig = request.headers.get('X-Razorpay-Signature', '')
    event_payload = request.get_json(silent=True) or {}
    result = process_razorpay_webhook(raw_body, sig, event_payload)
    return api_ok(result, message='Webhook processed.')
