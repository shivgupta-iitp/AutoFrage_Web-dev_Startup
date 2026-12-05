"""REST API v1 endpoints for product catalogue, PIN check, and Fragrance Finder."""

from flask import Blueprint, request
from app.middleware.auth import csrf_protect
from app.services.catalog_service import (
    check_pincode_delivery,
    get_published_product_by_slug,
    list_filter_facets,
    list_published_products,
)
from app.services.content_service import get_public_site_settings
from app.services.quiz_service import score_products_for_quiz
from app.utils.rate_limit import rate_limit
from app.utils.responses import api_ok

products_bp = Blueprint('products_api', __name__, url_prefix='/api/v1')


@products_bp.route('/products', methods=['GET'])
def api_list_products():
    filters = {
        'ids': request.args.get('ids', ''),
        'q': request.args.get('q', ''),
        'gender': request.args.get('gender', ''),
        'category': request.args.get('category', ''),
        'collection': request.args.get('collection', ''),
        'family': request.args.get('family', ''),
        'note': request.args.get('note', ''),
        'size_ml': request.args.get('size_ml', ''),
        'min_price': request.args.get('min_price'),
        'max_price': request.args.get('max_price'),
        'in_stock': request.args.get('in_stock'),
        'sort': request.args.get('sort', 'featured'),
    }
    res = list_published_products(
        filters=filters,
        page=request.args.get('page', 1),
        per_page=request.args.get('per_page', 12),
    )
    return api_ok(res['items'], meta={
        'total': res['total'],
        'page': res['page'],
        'per_page': res['per_page'],
        'total_pages': res['total_pages'],
    })


@products_bp.route('/products/facets', methods=['GET'])
def api_product_facets():
    return api_ok(list_filter_facets())


@products_bp.route('/products/<slug>', methods=['GET'])
def api_product_detail(slug):
    product = get_published_product_by_slug(slug)
    return api_ok(product)


@products_bp.route('/pincodes/<pincode>/check', methods=['GET'])
def api_check_pincode(pincode):
    settings = get_public_site_settings()
    info = check_pincode_delivery(pincode, settings.get('commerce_rules', {}))
    return api_ok(info)


@products_bp.route('/fragrance-finder/recommend', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=20, window_seconds=300, scope='fragrance_finder')
def api_fragrance_finder():
    preferences = request.get_json(silent=True) or {}
    catalog = list_published_products(filters={}, page=1, per_page=200)
    matches = score_products_for_quiz(catalog['items'], preferences)
    matches_payload = []
    for m in matches:
        prod = m['product']
        variants = prod.get('variants') or []
        in_stock_var = next(
            (v for v in variants if (v.get('inventory') or {}).get('available_quantity', 0) > 0),
            variants[0] if variants else None,
        )
        matches_payload.append({
            'score': m['score'],
            'reasons': m['reasons'],
            'product': {
                'id': prod['id'],
                'name': prod['name'],
                'slug': prod['slug'],
                'short_description': prod.get('short_description', ''),
                'fragrance_family': prod.get('fragrance_family', ''),
                'concentration': prod.get('concentration', ''),
                'min_price': prod.get('min_price', 0),
                'image_url': prod.get('image_url'),
                'notes_by_layer': prod.get('notes_by_layer'),
                'in_stock': bool(prod.get('in_stock')),
                'default_variant': {
                    'id': in_stock_var['id'],
                    'size_label': in_stock_var.get('size_label', ''),
                } if in_stock_var else None,
            },
        })
    return api_ok({'matches': matches_payload})
