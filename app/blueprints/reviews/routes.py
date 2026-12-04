"""Customer review listing API endpoint (public approved reviews only)."""

from flask import Blueprint
from app.extensions import get_supabase_admin
from app.utils.responses import api_ok

reviews_bp = Blueprint('reviews_api', __name__, url_prefix='/api/v1')


@reviews_bp.route('/products/<product_id>/reviews', methods=['GET'])
def list_product_reviews(product_id):
    sb = get_supabase_admin()
    res = (
        sb.table('reviews')
        .select('id, rating, title, body, is_verified_purchase, created_at, profiles(full_name)')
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
            'author_name': prof.get('full_name') or 'Customer',
        })
    return api_ok(items)
