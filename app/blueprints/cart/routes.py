"""Shopping cart SSR page and /api/v1/cart endpoints."""

from flask import Blueprint, current_app, g, make_response, render_template, request
from app.middleware.auth import csrf_protect, generate_guest_cart_token, read_guest_cart_token
from app.services.cart_service import (
    add_item_to_cart,
    apply_coupon_to_cart,
    get_cart_summary,
    update_cart_item_quantity,
)
from app.utils.rate_limit import rate_limit
from app.utils.responses import ValidationError, api_ok

cart_bp = Blueprint('cart', __name__, template_folder='../../templates')


def _resolve_cart_actor():
    guest_token = read_guest_cart_token()
    new_signed_cookie = None
    if not guest_token:
        guest_token, new_signed_cookie = generate_guest_cart_token()
    return None, guest_token, new_signed_cookie


def _attach_guest_cookie(response, signed_cookie):
    if signed_cookie:
        response.set_cookie(
            current_app.config.get('GUEST_CART_COOKIE_NAME', 'af_cart_sid'),
            signed_cookie,
            max_age=current_app.config.get('GUEST_CART_COOKIE_MAX_AGE', 60 * 60 * 24 * 30),
            httponly=True,
            samesite='Lax',
            secure=current_app.config.get('SESSION_COOKIE_SECURE', False),
        )
    return response


@cart_bp.route('/cart')
def cart_page():
    guest_token = read_guest_cart_token()
    summary = get_cart_summary(user_id=None, guest_token=guest_token)
    return render_template('cart/cart.html', cart=summary)


@cart_bp.route('/api/v1/cart', methods=['GET'])
def api_get_cart():
    guest_token = read_guest_cart_token()
    summary = get_cart_summary(user_id=None, guest_token=guest_token)
    return api_ok(summary)


@cart_bp.route('/api/v1/cart/items', methods=['POST'])
@csrf_protect
def api_add_cart_item():
    data = request.get_json(silent=True) or {}
    variant_id = data.get('variant_id')
    if not variant_id:
        raise ValidationError('Please select a fragrance size.')
    quantity = data.get('quantity', 1)

    user_id, guest_token, signed_cookie = _resolve_cart_actor()
    summary = add_item_to_cart(variant_id, quantity, user_id=user_id, guest_token=guest_token)
    resp, code = api_ok(summary, message='Added to shopping bag.')
    return _attach_guest_cookie(make_response(resp, code), signed_cookie)


@cart_bp.route('/api/v1/cart/items/<variant_id>', methods=['PATCH'])
@csrf_protect
def api_update_cart_item(variant_id):
    data = request.get_json(silent=True) or {}
    if 'quantity' not in data:
        raise ValidationError('Quantity is required.')
    user_id, guest_token, signed_cookie = _resolve_cart_actor()
    summary = update_cart_item_quantity(variant_id, data['quantity'], user_id=user_id, guest_token=guest_token)
    resp, code = api_ok(summary, message='Shopping bag updated.')
    return _attach_guest_cookie(make_response(resp, code), signed_cookie)


@cart_bp.route('/api/v1/cart/items/<variant_id>', methods=['DELETE'])
@csrf_protect
def api_remove_cart_item(variant_id):
    user_id, guest_token, signed_cookie = _resolve_cart_actor()
    summary = update_cart_item_quantity(variant_id, 0, user_id=user_id, guest_token=guest_token)
    resp, code = api_ok(summary, message='Item removed from bag.')
    return _attach_guest_cookie(make_response(resp, code), signed_cookie)


@cart_bp.route('/api/v1/cart/coupon', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=20, window_seconds=300, scope='coupon')
def api_apply_cart_coupon():
    data = request.get_json(silent=True) or {}
    user_id, guest_token, signed_cookie = _resolve_cart_actor()
    summary = apply_coupon_to_cart(data.get('code', ''), user_id=user_id, guest_token=guest_token)
    msg = 'Coupon applied.' if data.get('code') else 'Coupon removed.'
    resp, code = api_ok(summary, message=msg)
    return _attach_guest_cookie(make_response(resp, code), signed_cookie)
