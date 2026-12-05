"""Server-side pricing, coupon validation, shipping, tax, and COD rules engine."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from app.utils.formatting import to_decimal
from app.utils.responses import ValidationError
from app.validators.schemas import parse_bool_flag


def _parse_iso_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def evaluate_coupon(coupon, line_items, subtotal, customer_redemptions_count=0, now=None):
    """Validate a coupon record against cart items and return discount Decimal.

    Raises ValidationError with a clear user-facing reason if ineligible.
    """
    if not coupon:
        raise ValidationError('Invalid coupon code.')
    if not coupon.get('is_active', False):
        raise ValidationError('This coupon is no longer active.')

    now = now or datetime.now(timezone.utc)
    starts_at = _parse_iso_dt(coupon.get('starts_at'))
    expires_at = _parse_iso_dt(coupon.get('expires_at'))
    if starts_at and now < starts_at:
        raise ValidationError('This coupon is not active yet.')
    if expires_at and now > expires_at:
        raise ValidationError('This coupon has expired.')

    max_redemptions = coupon.get('max_redemptions')
    redemption_count = int(coupon.get('redemption_count') or 0)
    if max_redemptions is not None and redemption_count >= int(max_redemptions):
        raise ValidationError('This coupon has reached its maximum redemption limit.')

    per_customer_limit = int(coupon.get('per_customer_limit') or 1)
    if customer_redemptions_count >= per_customer_limit:
        raise ValidationError('You have already used this coupon the maximum number of times.')

    subtotal_dec = to_decimal(subtotal)
    min_purchase = to_decimal(coupon.get('min_purchase_amount') or 0)
    if subtotal_dec < min_purchase:
        raise ValidationError(
            f'Minimum order value of ₹{int(min_purchase)} is required for this coupon.'
        )

    # Filter eligible amount if restricted to product or category
    req_product_id = coupon.get('applicable_product_id')
    req_category_id = coupon.get('applicable_category_id')
    eligible_subtotal = Decimal('0.00')
    for item in line_items:
        if req_product_id and str(item.get('product_id')) != str(req_product_id):
            continue
        if req_category_id and str(item.get('category_id')) != str(req_category_id):
            continue
        eligible_subtotal += to_decimal(item['line_total'])

    if (req_product_id or req_category_id) and eligible_subtotal <= Decimal('0.00'):
        raise ValidationError('This coupon does not apply to the items in your bag.')

    base_amount = eligible_subtotal if (req_product_id or req_category_id) else subtotal_dec
    discount_type = coupon.get('discount_type')
    discount_value = to_decimal(coupon.get('discount_value') or 0)

    if discount_type == 'percentage':
        discount = (base_amount * discount_value / Decimal('100')).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        max_cap = coupon.get('max_discount_amount')
        if max_cap is not None:
            discount = min(discount, to_decimal(max_cap))
    elif discount_type == 'fixed':
        discount = discount_value
    else:
        raise ValidationError('Unsupported coupon configuration.')

    discount = min(discount, subtotal_dec)
    return max(Decimal('0.00'), discount)


def _rule_decimal(commerce_rules, key, default, quantize_to='0.01'):
    """Safely parse a Decimal value from commerce_rules with a fallback default."""
    raw = commerce_rules.get(key) if isinstance(commerce_rules, dict) else None
    if raw is None or raw == '' or isinstance(raw, bool):
        return Decimal(default)
    try:
        val = Decimal(str(raw))
        return val.quantize(Decimal(quantize_to), rounding=ROUND_HALF_UP) if quantize_to else val
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def calculate_order_totals(line_items, commerce_rules, coupon=None, customer_redemptions_count=0):
    """Compute authoritative server-side pricing totals in INR.

    `line_items` must contain server-fetched `unit_price`, `quantity`, `product_id`, `category_id`.
    """
    normalized_items = []
    subtotal = Decimal('0.00')
    for item in line_items:
        unit_price = to_decimal(item['unit_price'])
        qty = int(item['quantity'])
        line_total = (unit_price * qty).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        subtotal += line_total
        normalized_items.append({**item, 'unit_price': float(unit_price), 'line_total': float(line_total)})

    discount_total = Decimal('0.00')
    applied_coupon = None
    if coupon:
        discount_total = evaluate_coupon(
            coupon,
            normalized_items,
            subtotal,
            customer_redemptions_count=customer_redemptions_count,
        )
        applied_coupon = coupon

    taxable_after_discount = max(Decimal('0.00'), subtotal - discount_total)

    commerce_rules = commerce_rules if isinstance(commerce_rules, dict) else {}
    free_threshold = _rule_decimal(commerce_rules, 'free_shipping_threshold', '1999.00')
    base_shipping = _rule_decimal(commerce_rules, 'shipping_fee', '99.00')
    if subtotal == Decimal('0.00') or taxable_after_discount >= free_threshold:
        shipping_fee = Decimal('0.00')
    else:
        shipping_fee = base_shipping

    gst_rate = _rule_decimal(commerce_rules, 'gst_rate', '0.18', quantize_to=None)
    gst_inclusive = parse_bool_flag(commerce_rules.get('gst_inclusive'), True)

    if gst_inclusive:
        # Extract GST component already included in retail MRP/selling prices
        divisor = Decimal('1.00') + gst_rate
        tax_total = (taxable_after_discount - (taxable_after_discount / divisor)).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        grand_total = (taxable_after_discount + shipping_fee).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
    else:
        tax_total = (taxable_after_discount * gst_rate).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )
        grand_total = (taxable_after_discount + shipping_fee + tax_total).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP
        )

    cod_enabled = parse_bool_flag(commerce_rules.get('cod_enabled'), False)
    cod_max = _rule_decimal(commerce_rules, 'cod_max_amount', '5000.00')
    cod_eligible = cod_enabled and (Decimal('0.00') <= grand_total <= cod_max)

    return {
        'items': normalized_items,
        'subtotal': float(subtotal),
        'discount_total': float(discount_total),
        'shipping_fee': float(shipping_fee),
        'free_shipping_threshold': float(free_threshold),
        'amount_for_free_shipping': float(max(Decimal('0.00'), free_threshold - taxable_after_discount)),
        'tax_total': float(tax_total),
        'gst_inclusive': gst_inclusive,
        'gst_rate_percent': int((gst_rate * 100).quantize(Decimal('1'))),
        'grand_total': float(grand_total),
        'cod_eligible': cod_eligible,
        'cod_max_amount': float(cod_max),
        'applied_coupon': applied_coupon,
    }
