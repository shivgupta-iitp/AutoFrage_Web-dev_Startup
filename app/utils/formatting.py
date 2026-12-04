"""Formatting, sanitization, and pagination helpers."""

import re
from decimal import Decimal, ROUND_HALF_UP


def format_inr(amount):
    """Format a numeric INR value using Indian comma grouping (e.g., ₹1,299)."""
    if amount is None:
        return '₹0'
    try:
        dec = Decimal(str(amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except Exception:
        return '₹0'

    is_negative = dec < 0
    dec = abs(dec)
    whole, frac = f'{dec:.2f}'.split('.')

    if len(whole) > 3:
        last_three = whole[-3:]
        rest = whole[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        grouped = ','.join(reversed(groups)) + ',' + last_three
    else:
        grouped = whole

    prefix = '-₹' if is_negative else '₹'
    if frac == '00':
        return f'{prefix}{grouped}'
    return f'{prefix}{grouped}.{frac}'


def slugify(value):
    """Convert text into a URL-safe lowercase slug."""
    cleaned = re.sub(r'[^a-zA-Z0-9\s-]', '', str(value or '')).strip().lower()
    return re.sub(r'[-\s]+', '-', cleaned).strip('-')


def to_decimal(value, default='0.00'):
    """Safely convert numeric input to a 2-decimal-place Decimal."""
    try:
        return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal(default)


def safe_int(value, default=0, minimum=None, maximum=None):
    """Parse an integer with optional bounds."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    if minimum is not None and parsed < minimum:
        return minimum
    if maximum is not None and parsed > maximum:
        return maximum
    return parsed
