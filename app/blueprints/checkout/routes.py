"""Checkout SSR pages and /api/v1/checkout endpoints."""

from flask import Blueprint, current_app, g, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from app.extensions import get_razorpay_client, get_supabase_admin
from app.middleware.auth import csrf_protect, read_guest_cart_token
from app.services.cart_service import get_cart_summary
from app.services.order_payment_service import create_checkout_order
from app.utils.rate_limit import rate_limit
from app.utils.responses import ForbiddenError, NotFoundError, api_ok
from app.validators.schemas import INDIAN_STATES

checkout_bp = Blueprint('checkout', __name__, template_folder='../../templates')


def _sign_order_access(order_number):
    ser = URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='autofrag-order-view')
    return ser.dumps(order_number)


def _verify_order_access(order_number, token):
    ser = URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='autofrag-order-view')
    try:
        return ser.loads(token, max_age=60 * 60 * 24) == order_number
    except (BadSignature, SignatureExpired):
        return False


@checkout_bp.route('/checkout')
def checkout_page():
    guest_token = read_guest_cart_token()
    cart = get_cart_summary(user_id=None, guest_token=guest_token)
    if not cart['items']:
        return redirect(url_for('cart.cart_page'))

    rzp_key = current_app.config.get('RAZORPAY_KEY_ID', '')
    razorpay_configured = bool(
        get_razorpay_client() is not None and rzp_key and not rzp_key.startswith('rzp_test_your')
    )

    return render_template(
        'checkout/checkout.html',
        cart=cart,
        razorpay_configured=razorpay_configured,
        indian_states=sorted(INDIAN_STATES),
    )


@checkout_bp.route('/order-confirmation/<order_number>')
def order_confirmation_page(order_number):
    token = request.args.get('token', '')
    sb = get_supabase_admin()
    res = (
        sb.table('orders')
        .select('*, order_items(*), payments(*)')
        .eq('order_number', order_number)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise NotFoundError('Order not found.')
    order = res.data[0]

    allowed = (
        getattr(g, 'is_admin', False)
        or (token and _verify_order_access(order_number, token))
        or session.get('last_order_number') == order_number
    )
    if not allowed:
        raise ForbiddenError('You do not have access to view this order confirmation.')

    return render_template('checkout/confirmation.html', order=order)


@checkout_bp.route('/checkout/payment-failed')
def payment_failed_page():
    order_number = request.args.get('order_number', '')
    reason = request.args.get('reason', 'Your payment could not be completed. No charge was confirmed.')
    return render_template('checkout/payment_failed.html', order_number=order_number, reason=reason)


@checkout_bp.route('/api/v1/checkout/orders', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=10, window_seconds=120, scope='checkout_create')
def api_create_order():
    data = request.get_json(silent=True) or {}
    guest_token = read_guest_cart_token()
    result = create_checkout_order(data, user_id=None, guest_token=guest_token)
    session['last_order_number'] = result['order_number']
    result['confirmation_token'] = _sign_order_access(result['order_number'])
    return api_ok(result, message='Order initialized.', status_code=201)
