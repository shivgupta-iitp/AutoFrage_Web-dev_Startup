"""Server-side coupon validation endpoint."""

from flask import Blueprint, g, request
from app.middleware.auth import csrf_protect, read_guest_cart_token
from app.services.cart_service import apply_coupon_to_cart
from app.utils.rate_limit import rate_limit
from app.utils.responses import api_ok

coupons_bp = Blueprint('coupons_api', __name__, url_prefix='/api/v1')


@coupons_bp.route('/coupons/validate', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=20, window_seconds=300, scope='coupon')
def validate_coupon_endpoint():
    data = request.get_json(silent=True) or {}
    guest_token = read_guest_cart_token()
    summary = apply_coupon_to_cart(data.get('code', ''), user_id=None, guest_token=guest_token)
    return api_ok(summary, message='Coupon validated.')
