"""Strict validation routines for customer, Indian address, checkout, and admin payloads."""

import re
from app.utils.responses import ValidationError

EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
INDIAN_PHONE_RE = re.compile(r'^(?:\+91[\-\s]?|0)?([6-9]\d{9})$')
INDIAN_PIN_RE = re.compile(r'^[1-9]\d{5}$')

INDIAN_STATES = {
    'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh',
    'Goa', 'Gujarat', 'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka',
    'Kerala', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram',
    'Nagaland', 'Odisha', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu',
    'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand', 'West Bengal',
    'Andaman and Nicobar Islands', 'Chandigarh',
    'Dadra and Nagar Haveli and Daman and Diu', 'Delhi', 'Jammu and Kashmir',
    'Ladakh', 'Lakshadweep', 'Puducherry',
}


def validate_email(email, field='email'):
    cleaned = str(email or '').strip().lower()
    if not cleaned or len(cleaned) > 254 or not EMAIL_RE.match(cleaned):
        raise ValidationError('Please enter a valid email address.', details={field: 'Invalid email'})
    return cleaned


def validate_indian_phone(phone, field='phone'):
    raw = re.sub(r'[\s()-]', '', str(phone or '').strip())
    match = INDIAN_PHONE_RE.match(raw)
    if not match:
        raise ValidationError(
            'Please enter a valid 10-digit Indian mobile number.',
            details={field: 'Must be a valid 10-digit Indian mobile number starting with 6–9'},
        )
    return f'+91{match.group(1)}'


def validate_pincode(pincode, field='pincode'):
    cleaned = str(pincode or '').strip()
    if not INDIAN_PIN_RE.match(cleaned):
        raise ValidationError(
            'Please enter a valid 6-digit Indian PIN code.',
            details={field: 'Must be a 6-digit PIN code not starting with 0'},
        )
    return cleaned


def validate_non_empty(value, label, min_len=1, max_len=250, field=None):
    cleaned = str(value or '').strip()
    if len(cleaned) < min_len or len(cleaned) > max_len:
        raise ValidationError(
            f'{label} must be between {min_len} and {max_len} characters.',
            details={field or label.lower(): f'Length must be {min_len}–{max_len}'},
        )
    return cleaned


def validate_address_payload(data):
    """Validate an Indian shipping address payload."""
    if not isinstance(data, dict):
        raise ValidationError('Address data is required.')

    full_name = validate_non_empty(data.get('full_name'), 'Full name', 2, 120, 'full_name')
    phone = validate_indian_phone(data.get('phone'), 'phone')
    line1 = validate_non_empty(data.get('address_line1'), 'Address line 1', 4, 240, 'address_line1')
    line2 = str(data.get('address_line2') or '').strip()[:240]
    city = validate_non_empty(data.get('city'), 'City', 2, 80, 'city')
    state = validate_non_empty(data.get('state'), 'State', 2, 80, 'state')
    if state not in INDIAN_STATES:
        raise ValidationError('Please select a valid Indian state or Union Territory.', details={'state': 'Invalid state'})
    pincode = validate_pincode(data.get('pincode'), 'pincode')
    country = str(data.get('country') or 'India').strip() or 'India'

    return {
        'label': str(data.get('label') or 'Home').strip()[:40],
        'full_name': full_name,
        'phone': phone,
        'address_line1': line1,
        'address_line2': line2,
        'city': city,
        'state': state,
        'pincode': pincode,
        'country': country,
    }


def parse_bool_flag(value, default=False):
    """Parse boolean values safely without treating 'false' or '0' as True."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    cleaned = str(value).strip().lower()
    if cleaned in {'1', 'true', 'yes', 'on'}:
        return True
    if cleaned in {'0', 'false', 'no', 'off', ''}:
        return False
    return default


def validate_quantity(value, max_qty=20):
    if isinstance(value, (bool, float)):
        raise ValidationError('Quantity must be a whole number.')
    try:
        qty = int(value)
    except (TypeError, ValueError):
        raise ValidationError('Quantity must be a whole number.')
    if qty < 1 or qty > max_qty:
        raise ValidationError(f'Quantity must be between 1 and {max_qty}.')
    return qty


def validate_review_payload(data):
    if not isinstance(data, dict):
        raise ValidationError('Invalid review payload.')
    try:
        rating = int(data.get('rating'))
    except (TypeError, ValueError):
        raise ValidationError('Rating must be between 1 and 5.')
    if rating < 1 or rating > 5:
        raise ValidationError('Rating must be between 1 and 5.')
    title = str(data.get('title') or '').strip()[:120]
    body = validate_non_empty(data.get('body'), 'Review', 10, 1500, 'body')
    return {'rating': rating, 'title': title, 'body': body}
