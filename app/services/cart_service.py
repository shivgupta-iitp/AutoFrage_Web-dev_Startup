"""Shopping cart service supporting guest sessions, authenticated users, and login merges."""

import logging
from app.extensions import get_supabase_admin
from app.services.content_service import get_public_site_settings
from app.services.pricing_service import calculate_order_totals
from app.utils.responses import ConflictError, NotFoundError, ValidationError
from app.validators.schemas import parse_bool_flag, validate_quantity

logger = logging.getLogger('autofrag.cart')


def _find_or_create_cart(user_id=None, guest_token=None, create=True):
    sb = get_supabase_admin()
    if user_id:
        res = sb.table('carts').select('*').eq('user_id', user_id).limit(1).execute()
        if res.data:
            return res.data[0]
        if not create:
            return None
        created = sb.table('carts').insert({'user_id': user_id}).execute()
        return created.data[0]

    if guest_token:
        res = sb.table('carts').select('*').eq('guest_token', guest_token).limit(1).execute()
        if res.data:
            return res.data[0]
        if not create:
            return None
        created = sb.table('carts').insert({'guest_token': guest_token}).execute()
        return created.data[0]

    return None


def merge_guest_cart_into_user(user_id, guest_token):
    """Merge guest cart items into the authenticated customer's cart upon login."""
    if not user_id or not guest_token:
        return
    try:
        sb = get_supabase_admin()
        guest_cart = _find_or_create_cart(guest_token=guest_token, create=False)
        if not guest_cart:
            return
        user_cart = _find_or_create_cart(user_id=user_id, create=True)
        if guest_cart['id'] == user_cart['id']:
            return

        guest_items = sb.table('cart_items').select('*').eq('cart_id', guest_cart['id']).execute().data or []
        user_items = sb.table('cart_items').select('*').eq('cart_id', user_cart['id']).execute().data or []
        user_by_variant = {i['variant_id']: i for i in user_items}

        for g_item in guest_items:
            vid = g_item['variant_id']
            if vid in user_by_variant:
                merged_qty = min(20, int(user_by_variant[vid]['quantity']) + int(g_item['quantity']))
                sb.table('cart_items').update({'quantity': merged_qty}).eq('id', user_by_variant[vid]['id']).execute()
            else:
                sb.table('cart_items').insert({
                    'cart_id': user_cart['id'],
                    'variant_id': vid,
                    'quantity': g_item['quantity'],
                }).execute()

        if guest_cart.get('applied_coupon_code') and not user_cart.get('applied_coupon_code'):
            sb.table('carts').update({'applied_coupon_code': guest_cart['applied_coupon_code']}).eq('id', user_cart['id']).execute()

        sb.table('carts').delete().eq('id', guest_cart['id']).execute()
    except Exception as exc:
        logger.warning('Failed merging guest cart into user cart: %s', exc)


def get_cart_summary(user_id=None, guest_token=None, customer_email=None):
    """Return full server-calculated cart contents, live stock, and totals."""
    settings = get_public_site_settings()
    commerce_rules = settings.get('commerce_rules', {})

    empty = {
        'cart_id': None,
        'item_count': 0,
        'items': [],
        'subtotal': 0.0,
        'discount_total': 0.0,
        'shipping_fee': 0.0,
        'free_shipping_threshold': float(commerce_rules.get('free_shipping_threshold', 1999)),
        'amount_for_free_shipping': float(commerce_rules.get('free_shipping_threshold', 1999)),
        'tax_total': 0.0,
        'gst_inclusive': parse_bool_flag(commerce_rules.get('gst_inclusive'), True),
        'gst_rate_percent': int(float(commerce_rules.get('gst_rate', 0.18)) * 100),
        'grand_total': 0.0,
        'cod_eligible': False,
        'applied_coupon': None,
        'coupon_error': None,
    }

    try:
        sb = get_supabase_admin()
        cart = _find_or_create_cart(user_id=user_id, guest_token=guest_token, create=False)
    except RuntimeError:
        return empty

    if not cart:
        return empty

    raw_items = (
        sb.table('cart_items')
        .select('id, variant_id, quantity, product_variants(id, sku, size_label, size_ml, price, compare_at_price, is_active, product_id, products(id, name, slug, image_url, category_id, is_published))')
        .eq('cart_id', cart['id'])
        .order('created_at')
        .execute()
        .data
        or []
    )
    if not raw_items:
        return {**empty, 'cart_id': cart['id']}

    variant_ids = [r['variant_id'] for r in raw_items]
    inv_rows = sb.table('inventory').select('*').in_('variant_id', variant_ids).execute().data or []
    inv_map = {
        r['variant_id']: max(0, int(r.get('stock_quantity', 0)) - int(r.get('reserved_quantity', 0)))
        for r in inv_rows
    }

    line_items = []
    for row in raw_items:
        variant = row.get('product_variants') or {}
        product = variant.get('products') or {}
        if not variant.get('is_active') or not product.get('is_published'):
            continue
        available_stock = inv_map.get(row['variant_id'], 0)
        line_items.append({
            'cart_item_id': row['id'],
            'variant_id': row['variant_id'],
            'product_id': product['id'],
            'category_id': product.get('category_id'),
            'product_name': product['name'],
            'product_slug': product['slug'],
            'sku': variant['sku'],
            'size_label': variant['size_label'],
            'unit_price': float(variant['price']),
            'compare_at_price': float(variant['compare_at_price']) if variant.get('compare_at_price') else None,
            'quantity': int(row['quantity']),
            'available_stock': available_stock,
            'image_url': product.get('image_url') or '/static/images/placeholder-bottle.svg',
        })

    coupon_obj = None
    coupon_error = None
    customer_redemptions = 0
    coupon_code = cart.get('applied_coupon_code')
    if coupon_code:
        c_res = sb.table('coupons').select('*').eq('code', coupon_code.upper()).limit(1).execute()
        if c_res.data:
            coupon_obj = c_res.data[0]
            if user_id:
                red_res = (
                    sb.table('coupon_redemptions')
                    .select('id')
                    .eq('coupon_id', coupon_obj['id'])
                    .eq('user_id', user_id)
                    .execute()
                )
                customer_redemptions = len(red_res.data or [])
            elif customer_email:
                red_res = (
                    sb.table('coupon_redemptions')
                    .select('id')
                    .eq('coupon_id', coupon_obj['id'])
                    .eq('customer_email', customer_email.lower())
                    .execute()
                )
                customer_redemptions = len(red_res.data or [])
        else:
            coupon_error = 'Applied coupon could not be found.'

    try:
        totals = calculate_order_totals(
            line_items,
            commerce_rules,
            coupon=coupon_obj,
            customer_redemptions_count=customer_redemptions,
        )
    except ValidationError as exc:
        coupon_error = exc.message
        totals = calculate_order_totals(line_items, commerce_rules, coupon=None)

    totals['cart_id'] = cart['id']
    totals['item_count'] = sum(i['quantity'] for i in totals['items'])
    totals['coupon_error'] = coupon_error
    return totals


def add_item_to_cart(variant_id, quantity, user_id=None, guest_token=None):
    """Add or increment a variant in the cart after verifying published status and stock."""
    qty = validate_quantity(quantity)
    sb = get_supabase_admin()

    var_res = (
        sb.table('product_variants')
        .select('id, is_active, product_id, products(id, name, is_published)')
        .eq('id', variant_id)
        .limit(1)
        .execute()
    )
    if not var_res.data:
        raise NotFoundError('Selected size variant does not exist.')
    variant = var_res.data[0]
    product = variant.get('products') or {}
    if not variant.get('is_active') or not product.get('is_published'):
        raise ValidationError('This fragrance variant is currently unavailable.')

    inv_res = sb.table('inventory').select('stock_quantity, reserved_quantity').eq('variant_id', variant_id).limit(1).execute()
    available = 0
    if inv_res.data:
        available = max(0, int(inv_res.data[0]['stock_quantity']) - int(inv_res.data[0]['reserved_quantity']))

    cart = _find_or_create_cart(user_id=user_id, guest_token=guest_token, create=True)
    existing = (
        sb.table('cart_items')
        .select('id, quantity')
        .eq('cart_id', cart['id'])
        .eq('variant_id', variant_id)
        .limit(1)
        .execute()
    )
    current_qty = int(existing.data[0]['quantity']) if existing.data else 0
    new_qty = current_qty + qty

    if new_qty > available:
        raise ConflictError(
            f'Only {available} unit(s) available in stock for {product.get("name", "this item")}.'
        )
    if new_qty > 20:
        raise ValidationError('Maximum 20 units per variant can be added to a single order.')

    if existing.data:
        sb.table('cart_items').update({'quantity': new_qty}).eq('id', existing.data[0]['id']).execute()
    else:
        sb.table('cart_items').insert({'cart_id': cart['id'], 'variant_id': variant_id, 'quantity': new_qty}).execute()

    return get_cart_summary(user_id=user_id, guest_token=guest_token)


def update_cart_item_quantity(variant_id, quantity, user_id=None, guest_token=None):
    """Set exact quantity (or remove if 0) for a cart item with live stock check."""
    if isinstance(quantity, (bool, float)):
        raise ValidationError('Quantity must be a whole number.')
    try:
        parsed_qty = int(quantity)
    except (TypeError, ValueError):
        raise ValidationError('Quantity must be a whole number.')

    sb = get_supabase_admin()
    cart = _find_or_create_cart(user_id=user_id, guest_token=guest_token, create=False)
    if not cart:
        raise NotFoundError('Cart not found.')

    if parsed_qty <= 0:
        sb.table('cart_items').delete().eq('cart_id', cart['id']).eq('variant_id', variant_id).execute()
        return get_cart_summary(user_id=user_id, guest_token=guest_token)

    qty = validate_quantity(parsed_qty)
    var_res = (
        sb.table('product_variants')
        .select('id, is_active, products(id, is_published)')
        .eq('id', variant_id)
        .limit(1)
        .execute()
    )
    if not var_res.data:
        raise NotFoundError('Selected size variant does not exist.')
    variant = var_res.data[0]
    product = variant.get('products') or {}
    if not variant.get('is_active') or not product.get('is_published'):
        raise ValidationError('This fragrance variant is currently unavailable.')

    inv_res = sb.table('inventory').select('stock_quantity, reserved_quantity').eq('variant_id', variant_id).limit(1).execute()
    available = 0
    if inv_res.data:
        available = max(0, int(inv_res.data[0]['stock_quantity']) - int(inv_res.data[0]['reserved_quantity']))

    if qty > available:
        raise ConflictError(f'Only {available} unit(s) currently available in stock.')

    sb.table('cart_items').update({'quantity': qty}).eq('cart_id', cart['id']).eq('variant_id', variant_id).execute()
    return get_cart_summary(user_id=user_id, guest_token=guest_token)


def apply_coupon_to_cart(code, user_id=None, guest_token=None):
    """Validate and store a coupon code on the cart."""
    cleaned = str(code or '').strip().upper()
    sb = get_supabase_admin()
    cart = _find_or_create_cart(user_id=user_id, guest_token=guest_token, create=False)
    if not cart:
        raise ValidationError('Your shopping bag is empty.')

    if not cleaned:
        sb.table('carts').update({'applied_coupon_code': None}).eq('id', cart['id']).execute()
        return get_cart_summary(user_id=user_id, guest_token=guest_token)

    c_res = sb.table('coupons').select('*').eq('code', cleaned).limit(1).execute()
    if not c_res.data:
        raise ValidationError('Coupon code not recognized.')

    # Temporarily validate using calculate_order_totals before persisting
    summary = get_cart_summary(user_id=user_id, guest_token=guest_token)
    if not summary['items']:
        raise ValidationError('Add items to your bag before applying a coupon.')

    settings = get_public_site_settings()
    customer_redemptions = 0
    if user_id:
        red_res = (
            sb.table('coupon_redemptions')
            .select('id')
            .eq('coupon_id', c_res.data[0]['id'])
            .eq('user_id', user_id)
            .execute()
        )
        customer_redemptions = len(red_res.data or [])

    calculate_order_totals(
        summary['items'],
        settings.get('commerce_rules', {}),
        coupon=c_res.data[0],
        customer_redemptions_count=customer_redemptions,
    )
    sb.table('carts').update({'applied_coupon_code': cleaned}).eq('id', cart['id']).execute()
    return get_cart_summary(user_id=user_id, guest_token=guest_token)
