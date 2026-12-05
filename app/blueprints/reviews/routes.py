"""Customer review listing and guest review submission API endpoints."""

from flask import Blueprint, request
from app.extensions import get_supabase_admin
from app.middleware.auth import csrf_protect
from app.utils.rate_limit import rate_limit
from app.utils.responses import NotFoundError, ValidationError, api_ok
from app.validators.schemas import validate_email

reviews_bp = Blueprint('reviews_api', __name__, url_prefix='/api/v1')


@reviews_bp.route('/products/<product_id>/reviews', methods=['GET'])
def list_product_reviews(product_id):
    sb = get_supabase_admin()
    res = (
        sb.table('reviews')
        .select('id, rating, title, body, is_verified_purchase, created_at, reviewer_name, profiles(full_name)')
        .eq('product_id', product_id)
        .eq('status', 'approved')
        .order('created_at', desc=True)
        .execute()
    )
    items = []
    for r in res.data or []:
        prof = r.get('profiles') or {}
        items.append({
            'id': r['id'],
            'rating': r['rating'],
            'title': r.get('title', ''),
            'body': r['body'],
            'is_verified_purchase': r.get('is_verified_purchase', False),
            'created_at': r.get('created_at'),
            'author_name': prof.get('full_name') or r.get('reviewer_name') or 'Customer',
        })
    return api_ok(items)


@reviews_bp.route('/products/<product_id>/reviews', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=300, scope='submit_review')
@csrf_protect
def submit_product_review(product_id):
    data = request.get_json(silent=True) or {}
    name = str(data.get('reviewer_name') or '').strip()
    if len(name) < 2 or len(name) > 80:
        raise ValidationError('Please enter your name (2–80 characters).')

    email = validate_email(data.get('reviewer_email'))
    raw_rating = data.get('rating')
    if isinstance(raw_rating, bool):
        raise ValidationError('Rating must be between 1 and 5.')
    try:
        rating = int(raw_rating)
    except (TypeError, ValueError):
        raise ValidationError('Rating must be between 1 and 5.')
    if rating < 1 or rating > 5:
        raise ValidationError('Rating must be between 1 and 5.')

    title = str(data.get('title') or '').strip()[:120]
    body = str(data.get('body') or '').strip()
    if len(body) < 10 or len(body) > 1500:
        raise ValidationError('Review must be between 10 and 1,500 characters.')

    order_number = str(data.get('order_number') or '').strip().upper()
    sb = get_supabase_admin()

    prod_res = sb.table('products').select('id').eq('id', product_id).eq('is_published', True).limit(1).execute()
    if not prod_res.data:
        raise NotFoundError('Product not found.')

    existing = (
        sb.table('reviews')
        .select('id')
        .eq('product_id', product_id)
        .eq('reviewer_email', email)
        .limit(1)
        .execute()
    )
    if existing.data:
        raise ValidationError('You have already submitted a review for this fragrance.')

    verified_purchase = False
    order_id = None
    if order_number:
        order_res = (
            sb.table('orders')
            .select('id, guest_email, status, payment_method, payment_status, order_items(product_id)')
            .eq('order_number', order_number)
            .limit(1)
            .execute()
        )
        candidate = order_res.data[0] if order_res.data else None
        if (
            candidate
            and str(candidate.get('guest_email') or '').strip().lower() == email
            and candidate.get('status') not in {'cancelled', 'refunded'}
            and (candidate.get('payment_status') == 'paid' or candidate.get('payment_method') == 'cod')
            and any(str(oi.get('product_id')) == str(product_id) for oi in (candidate.get('order_items') or []))
        ):
            verified_purchase = True
            order_id = candidate['id']

    row = {
        'product_id': product_id,
        'order_id': order_id,
        'reviewer_name': name,
        'reviewer_email': email,
        'rating': rating,
        'title': title,
        'body': body,
        'is_verified_purchase': verified_purchase,
        'status': 'pending',
    }
    try:
        res = sb.table('reviews').insert(row).execute()
    except Exception as exc:
        pg_code = getattr(exc, 'code', None) or (exc.args[0].get('code') if exc.args and isinstance(exc.args[0], dict) else None)
        if pg_code == '23505':
            raise ValidationError('You have already submitted a review for this fragrance.')
        raise
    created = res.data[0] if res.data else row
    return api_ok(
        {'id': created.get('id'), 'status': 'pending', 'is_verified_purchase': verified_purchase},
        message='Thank you! Your review has been submitted for moderation.',
        status_code=201,
    )
