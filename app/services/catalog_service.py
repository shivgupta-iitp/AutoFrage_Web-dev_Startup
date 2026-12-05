"""Catalogue, filtering, scent-pyramid hydration, reviews, and PIN delivery service."""

import logging
import math
from app.extensions import get_supabase_admin
from app.utils.cache import storefront_cache
from app.utils.formatting import safe_int
from app.utils.responses import NotFoundError
from app.validators.schemas import parse_bool_flag, validate_pincode

logger = logging.getLogger('autofrag.catalog')


def _hydrate_products(raw_products, sb):
    """Attach variants, live stock, images, notes, and approved review aggregates."""
    if not raw_products:
        return []

    product_ids = [p['id'] for p in raw_products]

    variants_res = (
        sb.table('product_variants')
        .select('*')
        .in_('product_id', product_ids)
        .eq('is_active', True)
        .order('sort_order')
        .execute()
    )
    variants = variants_res.data or []
    variant_ids = [v['id'] for v in variants]

    inv_map = {}
    if variant_ids:
        inv_res = sb.table('inventory').select('*').in_('variant_id', variant_ids).execute()
        for row in inv_res.data or []:
            available = max(0, int(row.get('stock_quantity', 0)) - int(row.get('reserved_quantity', 0)))
            inv_map[row['variant_id']] = {
                'stock_quantity': int(row.get('stock_quantity', 0)),
                'reserved_quantity': int(row.get('reserved_quantity', 0)),
                'available_quantity': available,
                'low_stock_threshold': int(row.get('low_stock_threshold', 5)),
                'in_stock': available > 0,
            }

    images_res = (
        sb.table('product_images')
        .select('*')
        .in_('product_id', product_ids)
        .order('sort_order')
        .execute()
    )
    images_by_product = {}
    for img in images_res.data or []:
        images_by_product.setdefault(img['product_id'], []).append(img)

    notes_res = (
        sb.table('product_notes')
        .select('product_id, layer, sort_order, fragrance_notes(id, name, slug, note_category)')
        .in_('product_id', product_ids)
        .order('sort_order')
        .execute()
    )
    notes_by_product = {}
    for row in notes_res.data or []:
        note_obj = row.get('fragrance_notes')
        if not note_obj:
            continue
        bucket = notes_by_product.setdefault(row['product_id'], {'top': [], 'heart': [], 'base': []})
        layer = row.get('layer')
        if layer in bucket:
            bucket[layer].append(note_obj)

    reviews_res = (
        sb.table('reviews')
        .select('product_id, rating')
        .in_('product_id', product_ids)
        .eq('status', 'approved')
        .execute()
    )
    ratings_by_product = {}
    for rev in reviews_res.data or []:
        ratings_by_product.setdefault(rev['product_id'], []).append(int(rev['rating']))

    variants_by_product = {}
    for v in variants:
        v_copy = dict(v)
        v_copy['inventory'] = inv_map.get(
            v['id'],
            {'stock_quantity': 0, 'reserved_quantity': 0, 'available_quantity': 0, 'in_stock': False},
        )
        variants_by_product.setdefault(v['product_id'], []).append(v_copy)

    hydrated = []
    for p in raw_products:
        item = dict(p)
        p_variants = variants_by_product.get(p['id'], [])
        item['variants'] = p_variants
        item['images'] = images_by_product.get(p['id'], [])
        if not item.get('image_url') and item['images']:
            item['image_url'] = item['images'][0].get('image_url')
        if not item.get('image_url'):
            item['image_url'] = '/static/images/placeholder-bottle.svg'

        item['notes_by_layer'] = notes_by_product.get(p['id'], {'top': [], 'heart': [], 'base': []})
        item['in_stock'] = any(v['inventory']['in_stock'] for v in p_variants) if p_variants else False
        item['min_price'] = min((float(v['price']) for v in p_variants), default=float(p.get('base_price') or 0))
        item['available_sizes'] = [v['size_label'] for v in p_variants]

        p_ratings = ratings_by_product.get(p['id'], [])
        item['review_count'] = len(p_ratings)
        item['average_rating'] = round(sum(p_ratings) / len(p_ratings), 1) if p_ratings else None
        hydrated.append(item)

    return hydrated


def list_filter_facets():
    """Return active categories, collections, fragrance families, notes, and sizes."""
    cached = storefront_cache.get('catalog:facets')
    if cached is not None:
        return cached

    facets = {'categories': [], 'collections': [], 'families': [], 'notes': [], 'sizes': []}
    try:
        sb = get_supabase_admin()
        facets['categories'] = (
            sb.table('categories').select('id, name, slug').eq('is_active', True).order('sort_order').execute().data
            or []
        )
        facets['collections'] = (
            sb.table('collections')
            .select('id, name, slug, description, image_url, is_featured')
            .eq('is_active', True)
            .order('sort_order')
            .execute()
            .data
            or []
        )
        facets['notes'] = (
            sb.table('fragrance_notes').select('id, name, slug, note_category').order('name').execute().data or []
        )
        prod_rows = (
            sb.table('products').select('fragrance_family').eq('is_published', True).execute().data or []
        )
        facets['families'] = sorted({r['fragrance_family'] for r in prod_rows if r.get('fragrance_family')})
        var_rows = sb.table('product_variants').select('size_ml, size_label').eq('is_active', True).execute().data or []
        seen_sizes = {}
        for v in var_rows:
            seen_sizes[v['size_ml']] = v['size_label']
        facets['sizes'] = [{'size_ml': k, 'size_label': seen_sizes[k]} for k in sorted(seen_sizes)]
        storefront_cache.set('catalog:facets', facets, ttl=30)
    except RuntimeError:
        pass
    except Exception as exc:
        logger.warning('Failed to load filter facets: %s', exc)
    return facets


def _get_all_published_hydrated():
    """Fetch and hydrate all published products once per TTL window."""
    cached = storefront_cache.get('catalog:all_published')
    if cached is not None:
        return cached

    sb = get_supabase_admin()
    raw = (
        sb.table('products')
        .select('*, categories(id, name, slug), collections(id, name, slug)')
        .eq('is_published', True)
        .execute()
        .data
        or []
    )
    hydrated = _hydrate_products(raw, sb)
    storefront_cache.set('catalog:all_published', hydrated, ttl=30)
    return hydrated


def list_all_published_for_sitemap():
    """Return lightweight slug and updated_at metadata for all published products."""
    try:
        hydrated = _get_all_published_hydrated()
    except RuntimeError:
        return []
    except Exception as exc:
        logger.error('Failed to load published products for sitemap: %s', exc)
        return []
    return [
        {
            'slug': p.get('slug', ''),
            'updated_at': p.get('updated_at') or p.get('created_at') or '',
        }
        for p in hydrated
        if p.get('slug')
    ]


def list_published_products(filters=None, page=1, per_page=12):
    """Query, filter, sort, and paginate published products from Supabase."""
    filters = filters or {}
    page = safe_int(page, default=1, minimum=1, maximum=200)
    per_page = safe_int(per_page, default=12, minimum=1, maximum=200)

    try:
        hydrated = _get_all_published_hydrated()
    except RuntimeError:
        return {'items': [], 'total': 0, 'page': page, 'per_page': per_page, 'total_pages': 1}
    except Exception as exc:
        logger.error('Failed to query published products: %s', exc)
        return {'items': [], 'total': 0, 'page': page, 'per_page': per_page, 'total_pages': 1}

    # Filter on hydrated attributes
    q = str(filters.get('q') or '').strip().lower()
    gender = str(filters.get('gender') or '').strip().lower()
    family = str(filters.get('family') or '').strip().lower()
    cat_slug = str(filters.get('category') or '').strip().lower()
    col_slug = str(filters.get('collection') or '').strip().lower()
    note_slug = str(filters.get('note') or '').strip().lower()
    size_ml = safe_int(filters.get('size_ml'), default=0)
    min_price = filters.get('min_price')
    max_price = filters.get('max_price')
    in_stock_only = str(filters.get('in_stock') or '').lower() in {'1', 'true', 'yes'}
    raw_ids = filters.get('ids')
    id_set = None
    if raw_ids:
        if isinstance(raw_ids, (list, tuple, set)):
            parsed_ids = {str(x).strip() for x in raw_ids if str(x).strip()}
        else:
            parsed_ids = {x.strip() for x in str(raw_ids).split(',') if x.strip()}
        if parsed_ids:
            id_set = parsed_ids

    filtered = []
    for p in hydrated:
        if id_set is not None and str(p.get('id') or '') not in id_set:
            continue
        if gender in {'men', 'women', 'unisex'} and str(p.get('gender') or '').lower() != gender:
            continue
        if family and str(p.get('fragrance_family') or '').lower() != family:
            continue
        if filters.get('best_seller') and not p.get('is_best_seller'):
            continue
        if filters.get('new_arrival') and not p.get('is_new_arrival'):
            continue
        if filters.get('gift_set') and not p.get('is_gift_set'):
            continue
        if filters.get('discovery_set') and not p.get('is_discovery_set'):
            continue
        if cat_slug:
            p_cat = (p.get('categories') or {}).get('slug', '').lower()
            if p_cat != cat_slug:
                continue
        if col_slug:
            p_col = (p.get('collections') or {}).get('slug', '').lower()
            if p_col != col_slug:
                continue
        if note_slug:
            all_notes = [
                n.get('slug', '').lower()
                for layer in ('top', 'heart', 'base')
                for n in p['notes_by_layer'].get(layer, [])
            ] + [
                n.get('name', '').lower()
                for layer in ('top', 'heart', 'base')
                for n in p['notes_by_layer'].get(layer, [])
            ]
            if note_slug not in all_notes:
                continue
        if size_ml and not any(int(v.get('size_ml', 0)) == size_ml for v in p['variants']):
            continue
        if min_price is not None and min_price != '':
            try:
                if float(p['min_price']) < float(min_price):
                    continue
            except ValueError:
                pass
        if max_price is not None and max_price != '':
            try:
                if float(p['min_price']) > float(max_price):
                    continue
            except ValueError:
                pass
        if in_stock_only and not p['in_stock']:
            continue
        if q:
            haystack = ' '.join([
                str(p.get('name', '')),
                str(p.get('short_description', '')),
                str(p.get('fragrance_family', '')),
                str(p.get('scent_profile', '')),
                ' '.join(
                    n.get('name', '')
                    for layer in ('top', 'heart', 'base')
                    for n in p['notes_by_layer'].get(layer, [])
                ),
            ]).lower()
            if q not in haystack:
                continue
        filtered.append(p)

    sort_by = filters.get('sort', 'featured')
    if sort_by == 'price_asc':
        filtered.sort(key=lambda x: float(x['min_price']))
    elif sort_by == 'price_desc':
        filtered.sort(key=lambda x: -float(x['min_price']))
    elif sort_by == 'newest':
        filtered.sort(key=lambda x: str(x.get('created_at', '')), reverse=True)
    elif sort_by == 'popularity':
        filtered.sort(key=lambda x: (-int(x.get('popularity_score') or 0), not x.get('is_best_seller', False)))
    elif sort_by == 'rating':
        filtered.sort(key=lambda x: (-(x.get('average_rating') or 0), -int(x.get('review_count') or 0)))
    else:
        filtered.sort(key=lambda x: (not x.get('is_featured', False), not x.get('is_best_seller', False), x.get('name', '')))

    total = len(filtered)
    total_pages = max(1, math.ceil(total / per_page))
    page = min(page, total_pages)
    start = (page - 1) * per_page
    end = start + per_page

    return {
        'items': filtered[start:end],
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': total_pages,
    }


def get_published_product_by_slug(slug, include_unpublished=False):
    """Fetch a single product with variants, stock, notes, images, and approved reviews."""
    sb = get_supabase_admin()
    query = (
        sb.table('products')
        .select('*, categories(id, name, slug), collections(id, name, slug)')
        .eq('slug', slug)
    )
    if not include_unpublished:
        query = query.eq('is_published', True)
    res = query.limit(1).execute()
    if not res.data:
        raise NotFoundError('Fragrance not found.')

    product = _hydrate_products(res.data, sb)[0]

    # Fetch approved reviews with reviewer display name
    rev_res = (
        sb.table('reviews')
        .select('*, profiles(full_name)')
        .eq('product_id', product['id'])
        .eq('status', 'approved')
        .order('created_at', desc=True)
        .execute()
    )
    reviews = []
    for r in rev_res.data or []:
        prof = r.get('profiles') or {}
        reviews.append({
            'id': r['id'],
            'rating': r['rating'],
            'title': r.get('title', ''),
            'body': r['body'],
            'is_verified_purchase': r.get('is_verified_purchase', False),
            'created_at': r.get('created_at'),
            'author_name': prof.get('full_name') or r.get('reviewer_name') or 'Verified Customer',
        })
    product['reviews'] = reviews

    # Related products: prioritize same fragrance family or collection, then fill up to 4
    rel_res = (
        sb.table('products')
        .select('*, categories(id, name, slug), collections(id, name, slug)')
        .eq('is_published', True)
        .neq('id', product['id'])
        .limit(24)
        .execute()
    )
    rel_candidates = _hydrate_products(rel_res.data or [], sb)
    p_family = str(product.get('fragrance_family') or '').strip().lower()
    p_col_id = product.get('collection_id')
    rel_candidates.sort(
        key=lambda cand: (
            0 if (p_col_id and cand.get('collection_id') == p_col_id) else 1,
            0 if (p_family and str(cand.get('fragrance_family') or '').strip().lower() == p_family) else 1,
            not cand.get('is_featured', False),
            cand.get('name', ''),
        )
    )
    product['related_products'] = rel_candidates[:4]
    return product


def check_pincode_delivery(pincode, commerce_rules=None):
    """Validate an Indian 6-digit PIN code and return conservative surface-courier estimate."""
    cleaned = validate_pincode(pincode)
    commerce_rules = commerce_rules or {}
    estimate = commerce_rules.get(
        'estimated_delivery_days',
        '3–6 business days via compliant surface courier (subject to courier hazmat/SDS acceptance)',
    )
    cod_enabled = parse_bool_flag(commerce_rules.get('cod_enabled'), False)
    return {
        'pincode': cleaned,
        'serviceable': True,
        'delivery_estimate': estimate,
        'transport_mode': 'Surface courier (fragrance-compliant)',
        'cod_available': cod_enabled,
        'note': 'Air express is not promised for alcohol-based perfumes unless approved under carrier Dangerous Goods/SDS documentation.',
    }
