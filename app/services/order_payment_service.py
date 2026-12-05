"""Order creation, Razorpay signature verification, and webhook reconciliation service."""

from datetime import datetime, timezone
import hashlib
import hmac
import logging
import secrets
from flask import current_app
from app.extensions import get_razorpay_client, get_supabase_admin
from app.services.cart_service import get_cart_summary
from app.services.content_service import get_public_site_settings
from app.services.pricing_service import calculate_order_totals
from app.utils.cache import storefront_cache
from app.utils.responses import AppError, ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.validators.schemas import validate_address_payload, validate_email

logger = logging.getLogger('autofrag.payments')


def generate_order_number():
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d')
    suffix = secrets.token_hex(3).upper()
    return f'AF-{stamp}-{suffix}'


def verify_razorpay_payment_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature, secret):
    """Verify Razorpay checkout HMAC-SHA256 signature."""
    if not (razorpay_order_id and razorpay_payment_id and razorpay_signature and secret):
        return False
    message = f'{razorpay_order_id}|{razorpay_payment_id}'.encode('utf-8')
    expected = hmac.new(secret.encode('utf-8'), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(razorpay_signature))


def verify_razorpay_webhook_signature(raw_body, signature_header, webhook_secret):
    """Verify Razorpay webhook X-Razorpay-Signature header against raw payload bytes."""
    if not (raw_body and signature_header and webhook_secret):
        return False
    body_bytes = raw_body if isinstance(raw_body, bytes) else str(raw_body).encode('utf-8')
    expected = hmac.new(webhook_secret.encode('utf-8'), body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(signature_header))


def create_checkout_order(payload, user_id=None, guest_token=None):
    """Validate address/cart server-side and atomically create order + Razorpay order."""
    if not isinstance(payload, dict):
        raise ValidationError('Checkout details are required.')

    email = validate_email(payload.get('email'))
    address = validate_address_payload(payload)
    payment_method = str(payload.get('payment_method') or 'razorpay').strip().lower()
    if payment_method not in {'razorpay', 'cod'}:
        raise ValidationError('Unsupported payment method selected.')

    idempotency_key = str(payload.get('idempotency_key') or '').strip()[:100] or None
    order_notes = str(payload.get('order_notes') or '').strip()[:500]
    sb = get_supabase_admin()

    cart_summary = get_cart_summary(user_id=user_id, guest_token=guest_token, customer_email=email)
    if not cart_summary['items']:
        if idempotency_key:
            existing_res = (
                sb.table('orders')
                .select('id, order_number, payment_method, payment_status, grand_total, guest_email')
                .eq('idempotency_key', idempotency_key)
                .limit(1)
                .execute()
            )
            existing = existing_res.data[0] if existing_res.data else None
            if existing and str(existing.get('guest_email') or '').strip().lower() == email:
                replay_res = {
                    'order_id': existing['id'],
                    'order_number': existing['order_number'],
                    'payment_method': existing.get('payment_method') or payment_method,
                    'payment_status': existing.get('payment_status') or 'cod_pending',
                    'grand_total': float(existing.get('grand_total') or 0),
                    'currency': 'INR',
                }
                if replay_res['payment_method'] == 'razorpay':
                    rzp_key_id = current_app.config.get('RAZORPAY_KEY_ID', '')
                    pay_res = (
                        sb.table('payments')
                        .select('razorpay_order_id, currency')
                        .eq('order_id', existing['id'])
                        .eq('gateway', 'razorpay')
                        .order('created_at', desc=True)
                        .limit(1)
                        .execute()
                    )
                    if pay_res.data and pay_res.data[0].get('razorpay_order_id'):
                        replay_res['razorpay'] = {
                            'key_id': rzp_key_id,
                            'order_id': pay_res.data[0]['razorpay_order_id'],
                            'amount_paise': int(round(replay_res['grand_total'] * 100)),
                            'currency': pay_res.data[0].get('currency') or 'INR',
                            'prefill': {
                                'name': address['full_name'],
                                'email': email,
                                'contact': address['phone'],
                            },
                        }
                return replay_res
        raise ValidationError('Your shopping bag is empty.')

    # Verify stock availability on every item before calling RPC
    for item in cart_summary['items']:
        if item['quantity'] > item['available_stock']:
            raise ConflictError(
                f"Insufficient stock for {item['product_name']} ({item['size_label']}). Available: {item['available_stock']}."
            )

    settings = get_public_site_settings()
    commerce_rules = settings.get('commerce_rules', {})

    coupon_obj = cart_summary.get('applied_coupon')
    customer_redemptions = 0
    if coupon_obj:
        red_q = sb.table('coupon_redemptions').select('id').eq('coupon_id', coupon_obj['id'])
        if user_id:
            red_q = red_q.eq('user_id', user_id)
        else:
            red_q = red_q.eq('customer_email', email)
        customer_redemptions = len(red_q.execute().data or [])

    totals = calculate_order_totals(
        cart_summary['items'],
        commerce_rules,
        coupon=coupon_obj,
        customer_redemptions_count=customer_redemptions,
    )

    if payment_method == 'cod' and not totals['cod_eligible']:
        raise ValidationError('Cash on Delivery is not available for this order.')

    rzp = None
    rzp_key_id = ''
    if payment_method == 'razorpay':
        if int(round(float(totals['grand_total']) * 100)) < 100:
            raise ValidationError(
                'Online Razorpay payment requires a payable total of at least ₹1. Please select Cash on Delivery or adjust your coupon.'
            )
        rzp = get_razorpay_client()
        rzp_key_id = current_app.config.get('RAZORPAY_KEY_ID', '')
        if rzp is None or not rzp_key_id or rzp_key_id.startswith('rzp_test_your'):
            raise AppError(
                'Online payments are temporarily unavailable. Please try again shortly or choose Cash on Delivery.',
                status_code=503,
                code='payment_gateway_unavailable',
            )

    rpc_items = [
        {
            'product_id': i['product_id'],
            'variant_id': i['variant_id'],
            'product_name': i['product_name'],
            'product_slug': i['product_slug'],
            'sku': i['sku'],
            'size_label': i['size_label'],
            'unit_price': i['unit_price'],
            'quantity': i['quantity'],
            'line_total': i['line_total'],
            'image_url': i['image_url'],
        }
        for i in totals['items']
    ]

    order_number = generate_order_number()
    try:
        rpc_res = sb.rpc(
            'create_order_atomic',
            {
                'p_order_number': order_number,
                'p_user_id': user_id,
                'p_guest_email': email,
                'p_customer_name': address['full_name'],
                'p_customer_phone': address['phone'],
                'p_payment_method': payment_method,
                'p_subtotal': totals['subtotal'],
                'p_discount_total': totals['discount_total'],
                'p_shipping_fee': totals['shipping_fee'],
                'p_tax_total': totals['tax_total'],
                'p_grand_total': totals['grand_total'],
                'p_coupon_id': coupon_obj['id'] if coupon_obj else None,
                'p_coupon_code': coupon_obj['code'] if coupon_obj else None,
                'p_shipping_address': address,
                'p_order_notes': order_notes,
                'p_idempotency_key': idempotency_key,
                'p_items': rpc_items,
                'p_cart_id': cart_summary['cart_id'],
            },
        ).execute()
    except Exception as exc:
        msg = str(exc)
        if 'INSUFFICIENT_STOCK' in msg:
            raise ConflictError('One or more items just went out of stock. Please review your bag.')
        if 'COUPON_' in msg:
            raise ValidationError('The applied coupon is no longer valid or has reached its limit.')
        logger.error('Atomic order creation failed: %s', exc)
        raise AppError(
            'We could not finalize your order right now. Please try again or contact support.',
            status_code=500,
            code='order_creation_failed',
        )

    order_result = rpc_res.data
    storefront_cache.invalidate('catalog:')
    result = {
        'order_id': order_result['order_id'],
        'order_number': order_result['order_number'],
        'payment_method': payment_method,
        'payment_status': order_result['payment_status'],
        'grand_total': float(order_result['grand_total']),
        'currency': 'INR',
    }

    if payment_method == 'razorpay':
        if order_result.get('idempotent_replay'):
            existing_pay_res = (
                sb.table('payments')
                .select('razorpay_order_id, currency')
                .eq('order_id', order_result['order_id'])
                .eq('gateway', 'razorpay')
                .order('created_at', desc=True)
                .limit(1)
                .execute()
            )
            existing_pay = existing_pay_res.data[0] if existing_pay_res.data else None
            if existing_pay and existing_pay.get('razorpay_order_id'):
                amount_paise = int(round(float(order_result['grand_total']) * 100))
                result['razorpay'] = {
                    'key_id': rzp_key_id,
                    'order_id': existing_pay['razorpay_order_id'],
                    'amount_paise': amount_paise,
                    'currency': existing_pay.get('currency') or 'INR',
                    'prefill': {
                        'name': address['full_name'],
                        'email': email,
                        'contact': address['phone'],
                    },
                }
            return result

        amount_paise = int(round(float(order_result['grand_total']) * 100))
        try:
            rzp_order = rzp.order.create({
                'amount': amount_paise,
                'currency': 'INR',
                'receipt': order_result['order_number'],
                'notes': {'order_id': str(order_result['order_id'])},
            })
        except Exception as exc:
            logger.error('Razorpay order creation failed for order %s: %s', order_result['order_id'], exc)
            try:
                sb.rpc(
                    'cancel_order_atomic',
                    {
                        'p_order_id': order_result['order_id'],
                        'p_actor_user_id': user_id,
                        'p_note': 'Auto-cancelled after Razorpay order creation failure',
                    },
                ).execute()
            except Exception as cancel_exc:
                logger.warning('Best-effort cancel_order_atomic failed for %s: %s', order_result['order_id'], cancel_exc)
            storefront_cache.invalidate('catalog:')
            raise AppError(
                'Unable to initialize online payment right now. Please try again.',
                status_code=502,
                code='razorpay_order_failed',
            )

        sb.table('payments').insert({
            'order_id': order_result['order_id'],
            'gateway': 'razorpay',
            'razorpay_order_id': rzp_order['id'],
            'amount': order_result['grand_total'],
            'currency': 'INR',
            'status': 'created',
        }).execute()
        result['razorpay'] = {
            'key_id': rzp_key_id,
            'order_id': rzp_order['id'],
            'amount_paise': amount_paise,
            'currency': 'INR',
            'prefill': {
                'name': address['full_name'],
                'email': email,
                'contact': address['phone'],
            },
        }

    return result


def verify_and_complete_razorpay_payment(payload, user_id=None, guest_token=None):
    """Verify Razorpay client signature server-side and mark payment paid idempotently."""
    rzp_order_id = str(payload.get('razorpay_order_id') or '').strip()
    rzp_payment_id = str(payload.get('razorpay_payment_id') or '').strip()
    rzp_signature = str(payload.get('razorpay_signature') or '').strip()

    secret = current_app.config.get('RAZORPAY_KEY_SECRET', '')
    if not verify_razorpay_payment_signature(rzp_order_id, rzp_payment_id, rzp_signature, secret):
        raise ForbiddenError('Payment signature verification failed.')

    sb = get_supabase_admin()
    event_id = f'checkout_verify:{rzp_payment_id}'
    rpc_res = sb.rpc(
        'verify_payment_atomic',
        {
            'p_event_id': event_id,
            'p_event_type': 'checkout.signature_verified',
            'p_razorpay_order_id': rzp_order_id,
            'p_razorpay_payment_id': rzp_payment_id,
            'p_signature_verified': True,
            'p_payload': {'razorpay_order_id': rzp_order_id, 'razorpay_payment_id': rzp_payment_id},
        },
    ).execute()

    data = rpc_res.data or {}
    if data.get('already_cancelled'):
        raise ConflictError('This order has already been cancelled.')

    if data.get('already_processed'):
        order_id = data.get('order_id')
        if not order_id:
            pay_row = sb.table('payments').select('order_id').eq('razorpay_order_id', rzp_order_id).limit(1).execute()
            if pay_row.data:
                order_id = pay_row.data[0].get('order_id')
        if not order_id:
            raise NotFoundError('Payment record not found for this Razorpay order.')
    else:
        if not data.get('payment_found'):
            raise NotFoundError('Payment record not found for this Razorpay order.')
        order_id = data.get('order_id')
        if not order_id:
            raise NotFoundError('Order record not found for this payment.')

    # Clear cart after verified payment
    try:
        cart = get_cart_summary(user_id=user_id, guest_token=guest_token)
        if cart.get('cart_id'):
            sb.table('cart_items').delete().eq('cart_id', cart['cart_id']).execute()
            sb.table('carts').update({'applied_coupon_code': None}).eq('id', cart['cart_id']).execute()
    except Exception as exc:
        logger.warning('Cart clear after verified payment failed: %s', exc)

    storefront_cache.invalidate('catalog:')
    order_row = sb.table('orders').select('order_number, status, payment_status').eq('id', order_id).limit(1).execute()
    order_info = order_row.data[0] if order_row.data else {}
    return {
        'order_id': order_id,
        'order_number': order_info.get('order_number'),
        'status': order_info.get('status', 'confirmed'),
        'payment_status': order_info.get('payment_status', 'paid'),
    }


def process_razorpay_webhook(raw_body, signature_header, event_payload):
    """Verify Razorpay webhook signature and process payment events idempotently."""
    webhook_secret = current_app.config.get('RAZORPAY_WEBHOOK_SECRET', '')
    if not verify_razorpay_webhook_signature(raw_body, signature_header, webhook_secret):
        raise ForbiddenError('Invalid Razorpay webhook signature.')

    event_type = event_payload.get('event', '')
    payment_entity = ((event_payload.get('payload') or {}).get('payment') or {}).get('entity') or {}
    rzp_order_id = payment_entity.get('order_id') or ''
    rzp_payment_id = payment_entity.get('id') or ''
    body_bytes = raw_body if isinstance(raw_body, bytes) else str(raw_body or '').encode('utf-8')
    suffix_id = rzp_payment_id or str(event_payload.get('created_at', '')) or hashlib.sha256(body_bytes).hexdigest()[:16]
    event_id = event_payload.get('account_id', '') + ':' + event_type + ':' + suffix_id

    sb = get_supabase_admin()
    if event_type in {'payment.captured', 'order.paid'}:
        if rzp_order_id and (payment_entity.get('amount') is not None or payment_entity.get('currency') is not None):
            pay_lookup = (
                sb.table('payments')
                .select('id, amount, currency')
                .eq('razorpay_order_id', rzp_order_id)
                .limit(1)
                .execute()
            )
            if pay_lookup.data:
                expected_paise = int(round(float(pay_lookup.data[0].get('amount') or 0) * 100))
                expected_currency = str(pay_lookup.data[0].get('currency') or 'INR').upper()
                actual_amount = payment_entity.get('amount')
                actual_currency = str(payment_entity.get('currency') or expected_currency).upper()
                if actual_amount is not None:
                    try:
                        actual_paise = int(actual_amount)
                    except (TypeError, ValueError):
                        raise ValidationError('Invalid payment amount in webhook payload.')
                    if actual_paise != expected_paise:
                        logger.warning(
                            'Razorpay webhook amount mismatch for order %s: expected=%s got=%s',
                            rzp_order_id,
                            expected_paise,
                            actual_amount,
                        )
                        raise ForbiddenError('Payment amount mismatch.')
                if actual_currency != expected_currency:
                    logger.warning(
                        'Razorpay webhook currency mismatch for order %s: expected=%s got=%s',
                        rzp_order_id,
                        expected_currency,
                        actual_currency,
                    )
                    raise ForbiddenError('Payment currency mismatch.')
        res = sb.rpc(
            'verify_payment_atomic',
            {
                'p_event_id': event_id,
                'p_event_type': event_type,
                'p_razorpay_order_id': rzp_order_id,
                'p_razorpay_payment_id': rzp_payment_id,
                'p_signature_verified': True,
                'p_payload': event_payload,
            },
        ).execute()
        storefront_cache.invalidate('catalog:')
        return res.data
    elif event_type == 'payment.failed' and rzp_order_id:
        existing = sb.table('payment_events').select('id').eq('event_id', event_id).limit(1).execute()
        if existing.data:
            return {'already_processed': True}
        pay_row = sb.table('payments').select('id, order_id, status').eq('razorpay_order_id', rzp_order_id).limit(1).execute()
        pay = pay_row.data[0] if pay_row.data else None
        sb.table('payment_events').insert({
            'payment_id': pay['id'] if pay else None,
            'event_id': event_id,
            'event_type': event_type,
            'razorpay_order_id': rzp_order_id,
            'razorpay_payment_id': rzp_payment_id,
            'signature_verified': True,
            'payload': event_payload,
        }).execute()
        if pay and pay['status'] != 'paid':
            reason = payment_entity.get('error_description') or 'Payment failed at gateway'
            sb.table('payments').update({'status': 'failed', 'failure_reason': reason}).eq('id', pay['id']).execute()
            sb.table('orders').update({'payment_status': 'failed'}).eq('id', pay['order_id']).execute()
        return {'already_processed': False, 'event': 'payment.failed'}

    return {'ignored': True, 'event': event_type}
