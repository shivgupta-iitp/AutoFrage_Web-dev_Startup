"""Storefront SSR routes for AUTOFRAG."""

from flask import Blueprint, current_app, redirect, render_template, request, url_for
from app.extensions import get_supabase_admin
from app.middleware.auth import csrf_protect
from app.services.catalog_service import (
    list_filter_facets,
    list_published_products,
    get_published_product_by_slug,
)
from app.services.content_service import get_homepage_banners
from app.utils.cache import storefront_cache
from app.utils.formatting import safe_int
from app.utils.rate_limit import limiter
from app.utils.responses import NotFoundError
from app.validators.schemas import validate_email, validate_indian_phone

store_bp = Blueprint('store', __name__, template_folder='../../templates')


def _get_approved_review_highlights(limit=3):
    cache_key = f'approved_review_highlights:{int(limit)}'
    cached = storefront_cache.get(cache_key)
    if cached is not None:
        return cached
    try:
        sb = get_supabase_admin()
        res = (
            sb.table('reviews')
            .select('id, rating, title, body, reviewer_name, is_verified_purchase, products(name, slug), profiles(full_name)')
            .eq('status', 'approved')
            .order('created_at', desc=True)
            .limit(limit)
            .execute()
        )
        rows = res.data or []
        storefront_cache.set(cache_key, rows, ttl=30)
        return rows
    except Exception:
        return []


@store_bp.route('/favicon.ico')
def favicon():
    return redirect(url_for('static', filename='images/favicon.svg'))


@store_bp.route('/')
def home():
    banners = get_homepage_banners()
    hero_banner = next((b for b in banners if b.get('placement') == 'hero'), banners[0] if banners else {})

    all_featured = list_published_products({}, page=1, per_page=200)['items']
    best_sellers = [p for p in all_featured if p.get('is_best_seller')][:4] or all_featured[:4]
    new_arrivals = [p for p in all_featured if p.get('is_new_arrival')][:4] or all_featured[:4]
    discovery_sets = [p for p in all_featured if p.get('is_discovery_set')][:4]

    perfume_of_month = next((p for p in all_featured if p.get('is_perfume_of_month')), all_featured[0] if all_featured else None)
    facets = list_filter_facets()
    review_highlights = _get_approved_review_highlights(3)

    return render_template(
        'store/home.html',
        hero_banner=hero_banner,
        best_sellers=best_sellers,
        new_arrivals=new_arrivals,
        discovery_sets=discovery_sets,
        perfume_of_month=perfume_of_month,
        collections=facets['collections'][:3],
        families=facets['families'][:6],
        notes=facets['notes'][:12],
        review_highlights=review_highlights,
    )


@store_bp.route('/shop')
def shop():
    filters = {
        'q': request.args.get('q', '').strip(),
        'gender': request.args.get('gender', '').strip().lower(),
        'category': request.args.get('category', '').strip().lower(),
        'collection': request.args.get('collection', '').strip().lower(),
        'family': request.args.get('family', '').strip(),
        'note': request.args.get('note', '').strip(),
        'size_ml': request.args.get('size_ml', '').strip(),
        'min_price': request.args.get('min_price', '').strip(),
        'max_price': request.args.get('max_price', '').strip(),
        'in_stock': request.args.get('in_stock', '').strip(),
        'sort': request.args.get('sort', 'featured').strip(),
        'gift_set': request.args.get('gift_set') in {'1', 'true'},
        'discovery_set': request.args.get('discovery_set') in {'1', 'true'},
    }
    page = request.args.get('page', 1)
    per_page = safe_int(request.args.get('per_page', 12), default=12, minimum=1, maximum=48)
    catalog = list_published_products(filters=filters, page=page, per_page=per_page)
    facets = list_filter_facets()

    return render_template(
        'store/shop.html',
        products=catalog['items'],
        pagination=catalog,
        facets=facets,
        filters=filters,
        active_gender=filters['gender'],
    )


@store_bp.route('/collections')
def collections_index():
    facets = list_filter_facets()
    return render_template('store/collections.html', collections=facets['collections'])


@store_bp.route('/collections/<slug>')
def collection_detail(slug):
    facets = list_filter_facets()
    collection = next((c for c in facets['collections'] if c['slug'] == slug), None)
    if not collection:
        raise NotFoundError('Collection not found.')
    catalog = list_published_products(filters={'collection': slug, 'sort': request.args.get('sort', 'featured')}, page=request.args.get('page', 1), per_page=12)
    return render_template(
        'store/collection.html',
        collection=collection,
        products=catalog['items'],
        pagination=catalog,
    )


@store_bp.route('/product/<slug>')
def product_detail(slug):
    product = get_published_product_by_slug(slug)
    return render_template('store/product.html', product=product)


@store_bp.route('/products/<slug>')
def product_detail_alias(slug):
    return redirect(url_for('store.product_detail', slug=slug), code=301)


@store_bp.route('/fragrance-finder')
def fragrance_finder():
    facets = list_filter_facets()
    return render_template('store/fragrance_finder.html', facets=facets)


@store_bp.route('/track-order', methods=['GET', 'POST'])
def track_order():
    order = None
    error_message = ''
    order_number = str(request.values.get('order_number') or '').strip().upper()
    contact = str(request.values.get('contact') or '').strip()

    if request.method == 'POST' or order_number:
        if not current_app.config.get('TESTING'):
            ip = request.remote_addr or 'unknown'
            if not limiter.is_allowed(f'track_order:{ip}', max_requests=25, window_seconds=300):
                return render_template(
                    'store/track_order.html',
                    order=None,
                    order_number=order_number,
                    contact=contact,
                    error_message='Too many order lookup attempts. Please wait a few minutes and try again.',
                ), 429

    if request.method == 'POST':
        csrf_protect(lambda: None)()
        if not order_number or not contact:
            error_message = 'Please enter both your order number and the email or mobile number used at checkout.'
        else:
            norm_email = None
            norm_phone = None
            try:
                if '@' in contact:
                    norm_email = validate_email(contact)
                else:
                    norm_phone = validate_indian_phone(contact)
            except Exception:
                error_message = 'Please enter a valid email address or 10-digit Indian mobile number.'

            if not error_message:
                try:
                    sb = get_supabase_admin()
                    res = (
                        sb.table('orders')
                        .select('*, order_items(*), shipment_events(*), payments(*)')
                        .eq('order_number', order_number)
                        .limit(1)
                        .execute()
                    )
                    candidate = res.data[0] if res.data else None
                    matched = False
                    if candidate:
                        if norm_email and str(candidate.get('guest_email') or '').strip().lower() == norm_email:
                            matched = True
                        elif norm_phone and str(candidate.get('customer_phone') or '').strip() == norm_phone:
                            matched = True
                    if matched:
                        order = candidate
                    else:
                        error_message = 'No matching order was found for that order number and contact detail.'
                except Exception:
                    error_message = 'Unable to look up orders right now. Please try again shortly.'

    return render_template(
        'store/track_order.html',
        order=order,
        order_number=order_number,
        contact=contact,
        error_message=error_message,
    )
