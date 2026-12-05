"""Protected Admin Dashboard routes and /api/v1/admin management endpoints."""

from datetime import datetime, timezone
import hmac
import os
import secrets
from flask import Blueprint, current_app, g, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename
from app.extensions import get_supabase_admin
from app.middleware.auth import admin_required, csrf_protect
from app.services.content_service import DEFAULT_SITE_SETTINGS
from app.utils.cache import storefront_cache
from app.utils.formatting import slugify
from app.utils.rate_limit import limiter, rate_limit
from app.utils.responses import ConflictError, NotFoundError, UnauthorizedError, ValidationError, api_ok
from app.validators.schemas import parse_bool_flag

admin_bp = Blueprint('admin', __name__, template_folder='../../templates')

ALLOWED_IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.avif'}
ALLOWED_IMAGE_MIMES = {'image/jpeg', 'image/png', 'image/webp', 'image/avif'}
ALLOWED_BANNER_PLACEMENTS = {'hero', 'promo', 'editorial', 'discovery'}
ALLOWED_GENDERS = {'men', 'women', 'unisex'}
ALLOWED_INTENSITIES = {'subtle', 'moderate', 'bold'}
ALLOWED_SETTING_KEYS = {
    'commerce_rules',
    'brand_profile',
    'store_policies',
    'announcement_bar',
    'grievance_officer',
    'brand_story',
    'policies',
    'faqs',
}


def _validate_safe_url(url, field_name):
    """Allow only http(s) URLs or single-slash relative paths."""
    cleaned = str(url or '').strip()
    if not cleaned:
        return ''
    lowered = cleaned.lower()
    if lowered.startswith('https://') or lowered.startswith('http://'):
        return cleaned
    if cleaned.startswith('/') and not cleaned.startswith('//') and not cleaned.startswith('/\\'):
        return cleaned
    raise ValidationError(f'{field_name} must be an http(s) URL or a relative path starting with /.')


def _parse_int(value, field_name, *, min_value=None, max_value=None):
    """Parse an integer field cleanly, raising ValidationError on invalid input."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f'{field_name} must be a valid integer.')
    if min_value is not None and parsed < min_value:
        raise ValidationError(f'{field_name} must be at least {min_value}.')
    if max_value is not None and parsed > max_value:
        raise ValidationError(f'{field_name} must be at most {max_value}.')
    return parsed


def _parse_float(value, field_name, *, min_value=None, max_value=None, allow_zero=True):
    """Parse a numeric field cleanly, raising ValidationError on invalid input."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f'{field_name} must be a valid number.')
    if min_value is not None and (parsed < min_value or (not allow_zero and parsed == min_value)):
        op = 'at least' if allow_zero else 'greater than'
        raise ValidationError(f'{field_name} must be {op} {min_value}.')
    if max_value is not None and parsed > max_value:
        raise ValidationError(f'{field_name} must be at most {max_value}.')
    return parsed


def _admin_actor_id():
    user = getattr(g, 'current_user', None)
    return user.get('id') if user else None


def _safe_admin_next(raw_next):
    val = str(raw_next or '').strip()
    if val.startswith('/admin') and not val.startswith('//') and not val.startswith('/\\'):
        return val
    return '/admin'


def _establish_admin_session(email):
    """Rotate session state on admin login to prevent session fixation."""
    session.clear()
    session['_csrf_token'] = secrets.token_urlsafe(32)
    session.permanent = True
    session['admin_authenticated'] = True
    session['admin_email'] = email
    session['admin_role'] = 'super_admin'


def _is_valid_image_bytes(content, ext):
    """Verify magic bytes match an allowed image format."""
    if not content or len(content) < 12:
        return False
    if ext in {'.jpg', '.jpeg'}:
        return content.startswith(b'\xff\xd8\xff')
    if ext == '.png':
        return content.startswith(b'\x89PNG\r\n\x1a\n')
    if ext == '.webp':
        return content[:4] == b'RIFF' and content[8:12] == b'WEBP'
    if ext == '.avif':
        return b'ftypavif' in content[:32] or b'ftypavis' in content[:32]
    return False


def _verify_admin_credentials(email, password):
    cfg_email = (current_app.config.get('ADMIN_LOGIN_EMAIL') or '').strip().lower()
    cfg_pw = current_app.config.get('ADMIN_LOGIN_PASSWORD') or ''
    if not cfg_pw:
        raise ValidationError('Admin login password is not configured. Set ADMIN_LOGIN_PASSWORD in .env.')
    email_ok = hmac.compare_digest((email or '').strip().lower(), cfg_email)
    pw_ok = hmac.compare_digest(str(password or ''), str(cfg_pw))
    return email_ok and pw_ok


@admin_bp.route('/admin/login', methods=['GET', 'POST'])
def admin_login_page():
    if getattr(g, 'is_admin', False):
        return redirect(url_for('admin.dashboard'))
    next_url = _safe_admin_next(request.args.get('next'))
    error_message = ''
    prefill_email = ''
    status_code = 200
    if request.method == 'POST':
        if not current_app.config.get('TESTING'):
            ip = request.remote_addr or 'unknown'
            if not limiter.is_allowed(f'admin_login:{ip}', max_requests=20, window_seconds=300):
                return render_template(
                    'admin/login.html',
                    next_url=next_url,
                    error_message='Too many login attempts. Please wait a few minutes and try again.',
                    prefill_email=str(request.form.get('email') or '').strip().lower(),
                ), 429
        csrf_required = current_app.config.get('WTF_CSRF_ENABLED', True) is not False
        csrf_expected = session.get('_csrf_token')
        csrf_provided = request.form.get('csrf_token', '')
        if csrf_required and (not csrf_expected or not csrf_provided or not hmac.compare_digest(str(csrf_expected), str(csrf_provided))):
            error_message = 'Invalid security token. Please refresh and try again.'
            status_code = 403
        else:
            prefill_email = str(request.form.get('email') or '').strip().lower()
            password = str(request.form.get('password') or '')
            try:
                if _verify_admin_credentials(prefill_email, password):
                    _establish_admin_session(prefill_email)
                    return redirect(next_url)
                error_message = 'Invalid administrator email or password.'
                status_code = 401
            except ValidationError as exc:
                error_message = exc.message
                status_code = 401
    return render_template(
        'admin/login.html',
        next_url=next_url,
        error_message=error_message,
        prefill_email=prefill_email,
    ), status_code


@admin_bp.route('/api/v1/admin/login', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=15, window_seconds=300, scope='admin_login')
def api_admin_login():
    data = request.get_json(silent=True) or {}
    email = str(data.get('email') or '').strip().lower()
    password = str(data.get('password') or '')
    if not _verify_admin_credentials(email, password):
        raise UnauthorizedError('Invalid administrator email or password.')
    _establish_admin_session(email)
    return api_ok({'authenticated': True, 'is_admin': True}, message='Admin signed in.')


@admin_bp.route('/admin/logout', methods=['POST'])
@csrf_protect
def admin_logout():
    session.clear()
    session['_csrf_token'] = secrets.token_urlsafe(32)
    return redirect(url_for('store.home'))


def _audit(sb, action, entity_type, entity_id=None, metadata=None):
    storefront_cache.invalidate()
    meta = dict(metadata or {})
    admin_email = session.get('admin_email')
    if admin_email:
        meta.setdefault('admin_email', admin_email)
    sb.table('audit_logs').insert({
        'actor_user_id': _admin_actor_id(),
        'action': action,
        'entity_type': entity_type,
        'entity_id': str(entity_id) if entity_id else None,
        'metadata': meta,
        'ip_address': request.remote_addr,
    }).execute()


_ORDER_SELECT = (
    'id, order_number, user_id, customer_name, guest_email, customer_phone, '
    'shipping_address_snapshot, status, payment_method, payment_status, '
    'subtotal, discount_total, shipping_fee, tax_total, grand_total, '
    'courier_name, tracking_number, tracking_url, order_notes, created_at, '
    'order_items(*), payments(*), shipment_events(*)'
)


def _aggregate_customers(orders, profiles):
    """Build unified customer list combining registered profiles and guest buyers."""
    by_key = {}
    for p in profiles or []:
        key = p.get('id') or str(p.get('email') or '').strip().lower()
        if not key:
            continue
        by_key[key] = {
            'id': p.get('id'),
            'email': p.get('email') or '',
            'full_name': p.get('full_name') or '',
            'phone': p.get('phone') or '',
            'order_count': 0,
            'total_spent': 0.0,
            'last_order_at': None,
            'created_at': p.get('created_at') or '',
        }
    for o in orders or []:
        key = o.get('user_id') or str(o.get('guest_email') or '').strip().lower()
        if not key:
            continue
        rec = by_key.setdefault(key, {
            'id': o.get('user_id'),
            'email': o.get('guest_email') or '',
            'full_name': o.get('customer_name') or '',
            'phone': o.get('customer_phone') or '',
            'order_count': 0,
            'total_spent': 0.0,
            'last_order_at': None,
            'created_at': o.get('created_at') or '',
        })
        if not rec['full_name'] and o.get('customer_name'):
            rec['full_name'] = o.get('customer_name')
        if not rec['phone'] and o.get('customer_phone'):
            rec['phone'] = o.get('customer_phone')
        rec['order_count'] += 1
        if o.get('status') not in {'cancelled', 'refunded'}:
            rec['total_spent'] = round(rec['total_spent'] + float(o.get('grand_total') or 0), 2)
        created = o.get('created_at')
        if created and (not rec['last_order_at'] or created > rec['last_order_at']):
            rec['last_order_at'] = created
        if created and (not rec['created_at'] or created < rec['created_at']):
            rec['created_at'] = created
    return sorted(by_key.values(), key=lambda c: (c['total_spent'], c['order_count']), reverse=True)


def _compute_overview_metrics(sb, orders=None):
    if orders is None:
        orders = sb.table('orders').select(_ORDER_SELECT).order('created_at', desc=True).execute().data or []
    products = sb.table('products').select('*').execute().data or []
    profiles = sb.table('profiles').select('id, email, full_name, phone, created_at').execute().data or []
    customers = _aggregate_customers(orders, profiles)
    variants = sb.table('product_variants').select('id, sku, size_label, product_id, products(name)').execute().data or []
    inv_rows = sb.table('inventory').select('*').execute().data or []
    inv_map = {r['variant_id']: r for r in inv_rows}

    paid_orders = [o for o in orders if o.get('payment_status') == 'paid']
    total_revenue = sum(float(o.get('grand_total') or 0) for o in paid_orders)
    aov = round(total_revenue / len(paid_orders), 2) if paid_orders else 0.0

    low_stock = []
    for v in variants:
        inv = inv_map.get(v['id'], {'stock_quantity': 0, 'reserved_quantity': 0, 'low_stock_threshold': 5})
        avail = max(0, int(inv['stock_quantity']) - int(inv['reserved_quantity']))
        if avail <= int(inv.get('low_stock_threshold') or 5):
            low_stock.append({
                'variant_id': v['id'],
                'sku': v['sku'],
                'size_label': v['size_label'],
                'product_name': (v.get('products') or {}).get('name', ''),
                'available_quantity': avail,
            })

    return {
        'total_revenue': total_revenue,
        'total_orders': len(orders),
        'total_products': len([p for p in products if not p.get('is_archived')]),
        'total_customers': len(customers),
        'average_order_value': aov,
        'pending_orders': sum(1 for o in orders if o.get('status') in {'pending', 'confirmed', 'packed'}),
        'delivered_orders': sum(1 for o in orders if o.get('status') == 'delivered'),
        'cancelled_orders': sum(1 for o in orders if o.get('status') == 'cancelled'),
        'low_stock_products': low_stock,
        'recent_orders': orders[:10],
    }


@admin_bp.route('/admin')
@admin_required()
def dashboard():
    sb = get_supabase_admin()
    all_orders = sb.table('orders').select(_ORDER_SELECT).order('created_at', desc=True).execute().data or []
    metrics = _compute_overview_metrics(sb, orders=all_orders)
    products = sb.table('products').select('*, product_variants(*, inventory(*))').order('created_at', desc=True).execute().data or []
    try:
        all_images = sb.table('product_images').select('*').order('sort_order').execute().data or []
    except Exception:
        all_images = []
    try:
        all_prod_notes = sb.table('product_notes').select('product_id, note_id, layer').execute().data or []
    except Exception:
        all_prod_notes = []

    images_by_prod = {}
    for img in all_images:
        images_by_prod.setdefault(img.get('product_id'), []).append(img)
    notes_by_prod = {}
    for pn in all_prod_notes:
        pid = pn.get('product_id')
        layer = pn.get('layer')
        if pid and layer in {'top', 'heart', 'base'}:
            notes_by_prod.setdefault(pid, {'top': [], 'heart': [], 'base': []})[layer].append(pn.get('note_id'))
    for p in products:
        p['gallery_images'] = images_by_prod.get(p['id'], [])
        p['note_ids_by_layer'] = notes_by_prod.get(p['id'], {'top': [], 'heart': [], 'base': []})

    categories = sb.table('categories').select('id, name, slug').order('sort_order').execute().data or []
    collections = sb.table('collections').select('id, name, slug').order('sort_order').execute().data or []
    notes = sb.table('fragrance_notes').select('id, name, slug, note_category').order('name').execute().data or []
    coupons = sb.table('coupons').select('*').order('created_at', desc=True).execute().data or []
    reviews = sb.table('reviews').select('*, products(name), profiles(full_name, email)').order('created_at', desc=True).execute().data or []
    profiles = sb.table('profiles').select('*').order('created_at', desc=True).execute().data or []
    customers = _aggregate_customers(all_orders, profiles)
    messages = sb.table('contact_messages').select('*').order('created_at', desc=True).limit(100).execute().data or []
    banners = sb.table('homepage_banners').select('*').order('sort_order').execute().data or []
    try:
        newsletter_subscribers = sb.table('newsletter_subscribers').select('*').order('created_at', desc=True).limit(200).execute().data or []
    except Exception:
        newsletter_subscribers = []
    try:
        audit_logs = sb.table('audit_logs').select('*').order('created_at', desc=True).limit(100).execute().data or []
    except Exception:
        audit_logs = []
    settings_rows = sb.table('site_settings').select('*').execute().data or []
    settings_map = {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in DEFAULT_SITE_SETTINGS.items()}
    rules = settings_map.setdefault('commerce_rules', {})
    rules['gst_rate'] = current_app.config.get('DEFAULT_GST_RATE', rules.get('gst_rate', 0.18))
    rules['shipping_fee'] = current_app.config.get('DEFAULT_SHIPPING_FEE', rules.get('shipping_fee', 99))
    rules['free_shipping_threshold'] = current_app.config.get('FREE_SHIPPING_THRESHOLD', rules.get('free_shipping_threshold', 1999))
    rules['cod_enabled'] = current_app.config.get('COD_ENABLED', rules.get('cod_enabled', False))
    rules['cod_max_amount'] = current_app.config.get('COD_MAX_ORDER_AMOUNT', rules.get('cod_max_amount', 5000))
    for r in settings_rows:
        if r.get('key') and r.get('value') is not None:
            if r['key'] == 'commerce_rules' and isinstance(r['value'], dict):
                settings_map['commerce_rules'] = {**rules, **r['value']}
            else:
                settings_map[r['key']] = r['value']

    return render_template(
        'admin/dashboard.html',
        metrics=metrics,
        orders=all_orders,
        products=products,
        categories=categories,
        collections=collections,
        notes=notes,
        coupons=coupons,
        reviews=reviews,
        customers=customers,
        messages=messages,
        banners=banners,
        newsletter_subscribers=newsletter_subscribers,
        audit_logs=audit_logs,
        settings_map=settings_map,
    )


@admin_bp.route('/api/v1/admin/overview', methods=['GET'])
@admin_required()
def api_admin_overview():
    sb = get_supabase_admin()
    return api_ok(_compute_overview_metrics(sb))


@admin_bp.route('/api/v1/admin/products', methods=['POST'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_create_product():
    data = request.get_json(silent=True) or {}
    name = str(data.get('name') or '').strip()
    if len(name) < 2:
        raise ValidationError('Product name is required.')
    slug = slugify(data.get('slug') or name)
    if not slug:
        raise ValidationError('Product name or slug must contain alphanumeric characters.')
    gender = str(data.get('gender') or 'unisex').strip().lower()
    if gender not in ALLOWED_GENDERS:
        raise ValidationError('Gender must be men, women, or unisex.')
    intensity = str(data.get('intensity') or 'moderate').strip().lower()
    if intensity not in ALLOWED_INTENSITIES:
        raise ValidationError('Intensity must be subtle, moderate, or bold.')
    image_url = _validate_safe_url(data.get('image_url') or '/static/images/placeholder-bottle.svg', 'Image URL') or '/static/images/placeholder-bottle.svg'
    base_price = _parse_float(data.get('base_price') if data.get('base_price') not in (None, '') else 0, 'Base price', min_value=0)
    compare_at_price = (
        _parse_float(data['compare_at_price'], 'Compare-at price', min_value=0)
        if data.get('compare_at_price') not in (None, '')
        else None
    )

    sb = get_supabase_admin()
    try:
        prod_res = sb.table('products').insert({
            'name': name,
            'slug': slug,
            'short_description': str(data.get('short_description') or '').strip(),
            'description': str(data.get('description') or '').strip(),
            'fragrance_family': str(data.get('fragrance_family') or '').strip(),
            'concentration': str(data.get('concentration') or 'Eau de Parfum').strip(),
            'gender': gender,
            'intensity': intensity,
            'category_id': data.get('category_id') or None,
            'collection_id': data.get('collection_id') or None,
            'base_price': base_price,
            'compare_at_price': compare_at_price,
            'image_url': image_url,
            'seo_title': str(data.get('seo_title') or '').strip(),
            'seo_description': str(data.get('seo_description') or '').strip(),
            'is_published': parse_bool_flag(data.get('is_published'), False),
            'is_featured': parse_bool_flag(data.get('is_featured'), False),
            'is_best_seller': parse_bool_flag(data.get('is_best_seller'), False),
            'is_new_arrival': parse_bool_flag(data.get('is_new_arrival'), False),
            'is_discovery_set': parse_bool_flag(data.get('is_discovery_set'), False),
            'is_gift_set': parse_bool_flag(data.get('is_gift_set'), False),
            'is_perfume_of_month': parse_bool_flag(data.get('is_perfume_of_month'), False),
        }).execute()
    except Exception as exc:
        pg_code = getattr(exc, 'code', None) or (exc.args[0].get('code') if exc.args and isinstance(exc.args[0], dict) else None)
        if pg_code == '23505':
            raise ConflictError('A fragrance with this slug already exists.')
        raise
    product = prod_res.data[0]

    # Create default variant if provided
    sku = str(data.get('sku') or f"AF-{slug[:8].upper()}-50").strip().upper()
    size_ml = _parse_int(data.get('size_ml') if data.get('size_ml') not in (None, '') else 50, 'Size (ml)', min_value=1)
    stock_qty = _parse_int(data.get('stock_quantity') if data.get('stock_quantity') not in (None, '') else 0, 'Stock quantity', min_value=0)
    try:
        var_res = sb.table('product_variants').insert({
            'product_id': product['id'],
            'sku': sku,
            'size_ml': size_ml,
            'size_label': f'{size_ml} ml',
            'price': base_price,
            'compare_at_price': compare_at_price,
            'is_active': True,
        }).execute()
    except Exception as exc:
        pg_code = getattr(exc, 'code', None) or (exc.args[0].get('code') if exc.args and isinstance(exc.args[0], dict) else None)
        sb.table('products').delete().eq('id', product['id']).execute()
        if pg_code == '23505':
            raise ConflictError('A variant with this SKU already exists.')
        raise
    variant = var_res.data[0]
    sb.table('inventory').insert({'variant_id': variant['id'], 'stock_quantity': stock_qty, 'reserved_quantity': 0}).execute()
    sb.table('inventory_movements').insert({
        'variant_id': variant['id'],
        'delta': stock_qty,
        'reason': 'initial',
        'actor_user_id': _admin_actor_id(),
        'note': 'Initial product creation',
    }).execute()

    _audit(sb, 'create_product', 'products', product['id'], {'name': name, 'sku': sku})
    return api_ok(product, message='Product created.', status_code=201)


@admin_bp.route('/api/v1/admin/products/<product_id>', methods=['PATCH', 'DELETE'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_update_or_archive_product(product_id):
    sb = get_supabase_admin()
    if request.method == 'DELETE':
        if request.args.get('permanent') in {'1', 'true'}:
            used = sb.table('order_items').select('id').eq('product_id', product_id).limit(1).execute().data or []
            if used:
                raise ValidationError('Cannot permanently delete a product with existing orders; archive it instead.')
            res = sb.table('products').delete().eq('id', product_id).execute()
            if not res.data:
                raise NotFoundError('Product not found.')
            _audit(sb, 'delete_product', 'products', product_id)
            return api_ok({}, message='Product permanently deleted.')

        try:
            res = sb.table('products').update({'is_published': False, 'is_archived': True}).eq('id', product_id).execute()
        except Exception:
            res = sb.table('products').update({'is_published': False}).eq('id', product_id).execute()
        if not res.data:
            raise NotFoundError('Product not found.')
        _audit(sb, 'archive_product', 'products', product_id)
        return api_ok({}, message='Product archived.')

    data = request.get_json(silent=True) or {}
    allowed_fields = {
        'name', 'subtitle', 'short_description', 'description', 'fragrance_story', 'how_it_smells',
        'who_might_enjoy', 'how_to_apply', 'ingredients_warnings', 'fragrance_family',
        'scent_profile', 'concentration', 'gender', 'intensity', 'longevity', 'projection',
        'base_price', 'compare_at_price', 'image_url', 'is_published', 'is_archived', 'is_featured',
        'is_best_seller', 'is_new_arrival', 'is_perfume_of_month', 'is_gift_set', 'is_discovery_set',
        'category_id', 'collection_id', 'seo_title', 'seo_description',
    }
    updates = {}
    for k, v in data.items():
        if k not in allowed_fields:
            continue
        if k == 'base_price':
            updates[k] = _parse_float(v, 'Base price', min_value=0)
        elif k == 'compare_at_price':
            updates[k] = _parse_float(v, 'Compare-at price', min_value=0) if (v not in (None, '')) else None
        elif k == 'gender':
            g_val = str(v or '').strip().lower()
            if g_val not in ALLOWED_GENDERS:
                raise ValidationError('Gender must be men, women, or unisex.')
            updates[k] = g_val
        elif k == 'intensity':
            i_val = str(v or '').strip().lower()
            if i_val not in ALLOWED_INTENSITIES:
                raise ValidationError('Intensity must be subtle, moderate, or bold.')
            updates[k] = i_val
        elif k == 'image_url':
            updates[k] = _validate_safe_url(v, 'Image URL') or '/static/images/placeholder-bottle.svg'
        elif k in {'category_id', 'collection_id'}:
            updates[k] = v or None
        elif k in {'is_published', 'is_archived', 'is_featured', 'is_best_seller', 'is_new_arrival', 'is_perfume_of_month', 'is_gift_set', 'is_discovery_set'}:
            updates[k] = parse_bool_flag(v, False)
        else:
            updates[k] = v
    if not updates:
        raise ValidationError('No valid fields supplied.')
    if updates.get('is_published') is True:
        updates['is_archived'] = False
    elif updates.get('is_archived') is True:
        updates['is_published'] = False
    try:
        res = sb.table('products').update(updates).eq('id', product_id).execute()
    except Exception:
        updates.pop('is_archived', None)
        res = sb.table('products').update(updates).eq('id', product_id).execute()
    if not res.data:
        raise NotFoundError('Product not found.')
    _audit(sb, 'update_product', 'products', product_id, {'fields': list(updates.keys())})
    return api_ok(res.data[0], message='Product updated.')


@admin_bp.route('/api/v1/admin/products/<product_id>/variants', methods=['POST'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_create_variant(product_id):
    data = request.get_json(silent=True) or {}
    try:
        size_ml = int(data.get('size_ml') or 0)
        price = float(data.get('price') or 0)
        stock_qty = max(0, int(data.get('stock_quantity') or 0))
    except (TypeError, ValueError):
        raise ValidationError('Size (ml), price, and stock must be valid numbers.')
    if size_ml <= 0 or price < 0:
        raise ValidationError('Size must be positive and price cannot be negative.')

    sku = str(data.get('sku') or '').strip().upper()
    if len(sku) < 2:
        raise ValidationError('SKU is required.')

    sb = get_supabase_admin()
    prod_res = sb.table('products').select('id').eq('id', product_id).limit(1).execute()
    if not prod_res.data:
        raise NotFoundError('Product not found.')

    compare_at = (
        _parse_float(data['compare_at_price'], 'Compare-at price', min_value=0)
        if data.get('compare_at_price') not in (None, '')
        else None
    )
    size_label = str(data.get('size_label') or f'{size_ml} ml').strip()
    try:
        var_res = sb.table('product_variants').insert({
            'product_id': product_id,
            'sku': sku,
            'size_ml': size_ml,
            'size_label': size_label,
            'price': price,
            'compare_at_price': compare_at,
            'is_active': parse_bool_flag(data.get('is_active'), True),
        }).execute()
    except Exception as exc:
        pg_code = getattr(exc, 'code', None) or (exc.args[0].get('code') if exc.args and isinstance(exc.args[0], dict) else None)
        if pg_code == '23505':
            raise ConflictError('A variant with this SKU or size already exists for this fragrance.')
        raise
    variant = var_res.data[0]
    sb.table('inventory').insert({
        'variant_id': variant['id'],
        'stock_quantity': stock_qty,
        'reserved_quantity': 0,
    }).execute()
    sb.table('inventory_movements').insert({
        'variant_id': variant['id'],
        'delta': stock_qty,
        'reason': 'initial',
        'actor_user_id': _admin_actor_id(),
        'note': 'Variant created in admin',
    }).execute()
    _audit(sb, 'create_variant', 'product_variants', variant['id'], {'product_id': product_id, 'sku': sku})
    return api_ok(variant, message='Variant added.', status_code=201)


@admin_bp.route('/api/v1/admin/variants/<variant_id>', methods=['PATCH'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_update_variant(variant_id):
    data = request.get_json(silent=True) or {}
    updates = {}
    if 'price' in data:
        updates['price'] = _parse_float(data['price'], 'Price', min_value=0)
    if 'compare_at_price' in data:
        updates['compare_at_price'] = (
            _parse_float(data['compare_at_price'], 'Compare-at price', min_value=0)
            if data['compare_at_price'] not in (None, '')
            else None
        )
    if 'size_label' in data and str(data['size_label']).strip():
        updates['size_label'] = str(data['size_label']).strip()
    if 'is_active' in data:
        updates['is_active'] = bool(data['is_active'])
    if not updates:
        raise ValidationError('No valid variant fields supplied.')

    sb = get_supabase_admin()
    res = sb.table('product_variants').update(updates).eq('id', variant_id).execute()
    if not res.data:
        raise NotFoundError('Variant not found.')
    _audit(sb, 'update_variant', 'product_variants', variant_id, updates)
    return api_ok(res.data[0], message='Variant updated.')


@admin_bp.route('/api/v1/admin/products/<product_id>/notes', methods=['PUT'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_assign_product_notes(product_id):
    data = request.get_json(silent=True) or {}
    sb = get_supabase_admin()
    prod_res = sb.table('products').select('id').eq('id', product_id).limit(1).execute()
    if not prod_res.data:
        raise NotFoundError('Product not found.')

    sb.table('product_notes').delete().eq('product_id', product_id).execute()
    rows = []
    for layer in ('top', 'heart', 'base'):
        note_ids = data.get(layer) or []
        if not isinstance(note_ids, list):
            raise ValidationError(f'Notes for {layer} layer must be a list.')
        for idx, note_id in enumerate(note_ids):
            if note_id:
                rows.append({
                    'product_id': product_id,
                    'note_id': note_id,
                    'layer': layer,
                    'sort_order': idx,
                })
    if rows:
        sb.table('product_notes').insert(rows).execute()
    _audit(sb, 'assign_product_notes', 'products', product_id, {'count': len(rows)})
    return api_ok({'product_id': product_id, 'assigned': len(rows)}, message='Fragrance notes updated.')


@admin_bp.route('/api/v1/admin/images/<image_id>/primary', methods=['PATCH'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_set_primary_image(image_id):
    sb = get_supabase_admin()
    img_res = sb.table('product_images').select('*').eq('id', image_id).limit(1).execute()
    if not img_res.data:
        raise NotFoundError('Image not found.')
    img = img_res.data[0]
    product_id = img['product_id']
    sb.table('product_images').update({'is_primary': False}).eq('product_id', product_id).execute()
    sb.table('product_images').update({'is_primary': True}).eq('id', image_id).execute()
    sb.table('products').update({'image_url': img['image_url']}).eq('id', product_id).execute()
    _audit(sb, 'set_primary_image', 'product_images', image_id, {'product_id': product_id})
    return api_ok({'image_id': image_id, 'image_url': img['image_url']}, message='Primary image updated.')


@admin_bp.route('/api/v1/admin/images/<image_id>', methods=['DELETE'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_delete_product_image(image_id):
    sb = get_supabase_admin()
    img_res = sb.table('product_images').select('*').eq('id', image_id).limit(1).execute()
    if not img_res.data:
        raise NotFoundError('Image not found.')
    img = img_res.data[0]
    sb.table('product_images').delete().eq('id', image_id).execute()
    if img.get('is_primary') and img.get('product_id'):
        remaining = (
            sb.table('product_images')
            .select('id, image_url')
            .eq('product_id', img['product_id'])
            .order('sort_order')
            .limit(1)
            .execute()
            .data
            or []
        )
        if remaining:
            next_img = remaining[0]
            sb.table('product_images').update({'is_primary': True}).eq('id', next_img['id']).execute()
            sb.table('products').update({'image_url': next_img['image_url']}).eq('id', img['product_id']).execute()
        else:
            sb.table('products').update({'image_url': '/static/images/placeholder-bottle.svg'}).eq('id', img['product_id']).execute()
    if img.get('storage_path'):
        try:
            sb.storage.from_('product-images').remove([img['storage_path']])
        except Exception:
            pass
    _audit(sb, 'delete_product_image', 'product_images', image_id, {'product_id': img.get('product_id')})
    return api_ok({}, message='Image removed.')


@admin_bp.route('/api/v1/admin/products/<product_id>/upload-image', methods=['POST'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_upload_product_image(product_id):
    if 'file' not in request.files:
        raise ValidationError('Image file is required.')
    file = request.files['file']
    filename = secure_filename(file.filename or '')
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTS or file.mimetype not in ALLOWED_IMAGE_MIMES:
        raise ValidationError('Only JPG, PNG, WebP, or AVIF images are permitted.')

    content = file.read()
    if len(content) > 4 * 1024 * 1024:
        raise ValidationError('Image must be under 4 MB.')
    if not _is_valid_image_bytes(content, ext):
        raise ValidationError('Uploaded file content does not match a valid image format.')

    sb = get_supabase_admin()
    prod_res = sb.table('products').select('id').eq('id', product_id).limit(1).execute()
    if not prod_res.data:
        raise NotFoundError('Product not found.')
    storage_path = f'products/{product_id}/{secrets.token_hex(8)}{ext}'
    sb.storage.from_('product-images').upload(
        storage_path,
        content,
        {'content-type': file.mimetype, 'upsert': 'true'},
    )
    public_url = sb.storage.from_('product-images').get_public_url(storage_path)

    is_primary = request.form.get('is_primary') in {'1', 'true', 'yes'}
    if is_primary:
        sb.table('product_images').update({'is_primary': False}).eq('product_id', product_id).execute()
        sb.table('products').update({'image_url': public_url}).eq('id', product_id).execute()

    img_row = sb.table('product_images').insert({
        'product_id': product_id,
        'storage_path': storage_path,
        'image_url': public_url,
        'alt_text': request.form.get('alt_text', ''),
        'is_primary': is_primary,
    }).execute()
    _audit(sb, 'upload_product_image', 'products', product_id, {'storage_path': storage_path})
    return api_ok(img_row.data[0] if img_row.data else {'image_url': public_url}, message='Image uploaded.', status_code=201)


@admin_bp.route('/api/v1/admin/inventory/<variant_id>', methods=['PATCH'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_adjust_inventory(variant_id):
    data = request.get_json(silent=True) or {}
    try:
        new_stock = int(data.get('stock_quantity'))
    except (TypeError, ValueError):
        raise ValidationError('Valid stock quantity is required.')
    if new_stock < 0:
        raise ValidationError('Stock cannot be negative.')

    sb = get_supabase_admin()
    inv_res = sb.table('inventory').select('*').eq('variant_id', variant_id).limit(1).execute()
    if not inv_res.data:
        raise NotFoundError('Inventory record not found.')
    current = inv_res.data[0]
    if new_stock < int(current['reserved_quantity']):
        raise ConflictError('Stock cannot be lower than currently reserved quantity.')

    delta = new_stock - int(current['stock_quantity'])
    low_stock_threshold = _parse_int(
        data.get('low_stock_threshold', current.get('low_stock_threshold', 5)),
        'Low stock threshold',
        min_value=0,
    )
    sb.table('inventory').update({
        'stock_quantity': new_stock,
        'low_stock_threshold': low_stock_threshold,
    }).eq('variant_id', variant_id).execute()
    sb.table('inventory_movements').insert({
        'variant_id': variant_id,
        'delta': delta,
        'reason': 'manual_adjustment',
        'actor_user_id': _admin_actor_id(),
        'note': str(data.get('note') or 'Admin stock adjustment')[:200],
    }).execute()
    _audit(sb, 'adjust_inventory', 'inventory', variant_id, {'delta': delta, 'new_stock': new_stock})
    return api_ok({'variant_id': variant_id, 'stock_quantity': new_stock}, message='Inventory updated.')


@admin_bp.route('/api/v1/admin/orders', methods=['GET'])
@admin_required()
def api_list_orders():
    sb = get_supabase_admin()
    q = str(request.args.get('q') or '').strip().lower()
    status = str(request.args.get('status') or '').strip().lower()
    query = sb.table('orders').select(_ORDER_SELECT).order('created_at', desc=True)
    if status:
        query = query.eq('status', status)
    orders = query.execute().data or []
    if q:
        orders = [
            o for o in orders
            if q in str(o.get('order_number') or '').lower()
            or q in str(o.get('customer_name') or '').lower()
            or q in str(o.get('guest_email') or '').lower()
            or q in str(o.get('customer_phone') or '').lower()
        ]
    if request.args.get('limit') is not None or request.args.get('offset') is not None:
        offset = _parse_int(request.args.get('offset', 0), 'Offset', min_value=0)
        limit = _parse_int(request.args.get('limit', 50), 'Limit', min_value=1)
        limit = min(limit, 200)
        orders = orders[offset:offset + limit]
    return api_ok(orders)


@admin_bp.route('/api/v1/admin/orders/<order_id>/status', methods=['PATCH'])
@admin_required()
@csrf_protect
def api_update_order_status(order_id):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get('status') or '').strip().lower()
    valid_statuses = {'pending', 'confirmed', 'packed', 'shipped', 'delivered', 'cancelled', 'refunded'}
    if new_status not in valid_statuses:
        raise ValidationError('Invalid order status.')

    sb = get_supabase_admin()
    if new_status == 'cancelled':
        try:
            res = sb.rpc(
                'cancel_order_atomic',
                {
                    'p_order_id': order_id,
                    'p_actor_user_id': _admin_actor_id(),
                    'p_note': str(data.get('note') or 'Cancelled by admin')[:250],
                },
            ).execute()
        except Exception as exc:
            msg = str(exc)
            if 'ORDER_NOT_FOUND' in msg:
                raise NotFoundError('Order not found.')
            if 'ORDER_NOT_CANCELLABLE' in msg:
                raise ConflictError('This order cannot be cancelled in its current status.')
            raise ValidationError('Unable to cancel order right now.')
        _audit(sb, 'cancel_order', 'orders', order_id)
        return api_ok(res.data, message='Order cancelled and stock restored.')

    updates = {'status': new_status}
    for field in ('courier_name', 'tracking_number', 'tracking_url'):
        if data.get(field) is not None:
            val = str(data[field]).strip()
            if field == 'tracking_url':
                val = _validate_safe_url(val, 'Tracking URL')
            updates[field] = val
    if data.get('payment_status') in {'paid', 'refunded', 'cod_pending'}:
        updates['payment_status'] = data['payment_status']

    existing_order_res = (
        sb.table('orders')
        .select('id, status, payment_method, payment_status')
        .eq('id', order_id)
        .limit(1)
        .execute()
    )
    if not existing_order_res.data:
        raise NotFoundError('Order not found.')
    existing_order = existing_order_res.data[0]

    if (
        updates.get('payment_status') == 'paid'
        and existing_order.get('payment_method') == 'razorpay'
        and existing_order.get('payment_status') != 'paid'
    ):
        pay_res = (
            sb.table('payments')
            .select('razorpay_order_id, razorpay_payment_id')
            .eq('order_id', order_id)
            .eq('gateway', 'razorpay')
            .order('created_at', desc=True)
            .limit(1)
            .execute()
        )
        if pay_res.data and pay_res.data[0].get('razorpay_order_id'):
            sb.rpc(
                'verify_payment_atomic',
                {
                    'p_event_id': f'admin_mark_paid:{order_id}',
                    'p_event_type': 'admin.manual_paid',
                    'p_razorpay_order_id': pay_res.data[0]['razorpay_order_id'],
                    'p_razorpay_payment_id': pay_res.data[0].get('razorpay_payment_id') or f'manual_{order_id[:8]}',
                    'p_signature_verified': True,
                    'p_payload': {'admin_email': session.get('admin_email')},
                },
            ).execute()

    res = sb.table('orders').update(updates).eq('id', order_id).execute()
    if not res.data:
        raise NotFoundError('Order not found.')

    sb.table('shipment_events').insert({
        'order_id': order_id,
        'status': new_status,
        'courier_name': updates.get('courier_name'),
        'tracking_number': updates.get('tracking_number'),
        'tracking_url': updates.get('tracking_url'),
        'note': str(data.get('note') or f'Status updated to {new_status}')[:250],
        'actor_user_id': _admin_actor_id(),
    }).execute()
    _audit(sb, 'update_order_status', 'orders', order_id, updates)
    return api_ok(res.data[0], message='Order updated.')


def _parse_optional_iso_datetime(raw, field_name):
    if raw in (None, ''):
        return None
    val = str(raw).strip()
    try:
        datetime.fromisoformat(val.replace('Z', '+00:00'))
    except ValueError:
        raise ValidationError(f'{field_name} must be a valid ISO date/time.')
    return val


@admin_bp.route('/api/v1/admin/coupons', methods=['POST'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_create_coupon():
    data = request.get_json(silent=True) or {}
    code = str(data.get('code') or '').strip().upper()
    if len(code) < 3:
        raise ValidationError('Coupon code must be at least 3 characters.')
    discount_type = data.get('discount_type', 'percentage')
    if discount_type not in {'percentage', 'fixed'}:
        raise ValidationError('Invalid discount type.')
    discount_value = _parse_float(
        data.get('discount_value'),
        'Discount value',
        min_value=0,
        max_value=100 if discount_type == 'percentage' else None,
        allow_zero=False,
    )
    min_purchase = _parse_float(
        data.get('min_purchase_amount') if data.get('min_purchase_amount') not in (None, '') else 0,
        'Minimum purchase amount',
        min_value=0,
    )
    max_discount = (
        _parse_float(data['max_discount_amount'], 'Maximum discount amount', min_value=0, allow_zero=False)
        if data.get('max_discount_amount') not in (None, '')
        else None
    )
    max_redemptions = (
        _parse_int(data['max_redemptions'], 'Max redemptions', min_value=1)
        if data.get('max_redemptions') not in (None, '')
        else None
    )
    per_customer_limit = _parse_int(
        data.get('per_customer_limit') if data.get('per_customer_limit') not in (None, '') else 1,
        'Per-customer limit',
        min_value=1,
    )
    starts_at = _parse_optional_iso_datetime(data.get('starts_at'), 'Start date')
    expires_at = _parse_optional_iso_datetime(data.get('expires_at'), 'Expiry date')

    sb = get_supabase_admin()
    coupon_row = {
        'code': code,
        'description': str(data.get('description') or ''),
        'discount_type': discount_type,
        'discount_value': discount_value,
        'min_purchase_amount': min_purchase,
        'max_discount_amount': max_discount,
        'max_redemptions': max_redemptions,
        'per_customer_limit': per_customer_limit,
        'expires_at': expires_at,
        'is_active': parse_bool_flag(data.get('is_active'), True),
    }
    if starts_at is not None:
        coupon_row['starts_at'] = starts_at
    res = sb.table('coupons').upsert(coupon_row, on_conflict='code').execute()
    _audit(sb, 'save_coupon', 'coupons', code)
    return api_ok(res.data[0], message='Coupon saved.', status_code=201)


@admin_bp.route('/api/v1/admin/coupons/<coupon_id>', methods=['PATCH', 'DELETE'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_update_coupon(coupon_id):
    sb = get_supabase_admin()
    if request.method == 'DELETE':
        res = sb.table('coupons').delete().eq('id', coupon_id).execute()
        if not res.data:
            raise NotFoundError('Coupon not found.')
        _audit(sb, 'delete_coupon', 'coupons', coupon_id)
        return api_ok({}, message='Coupon deleted.')

    data = request.get_json(silent=True) or {}
    updates = {}
    if 'is_active' in data:
        updates['is_active'] = parse_bool_flag(data['is_active'], True)
    if 'starts_at' in data:
        updates['starts_at'] = _parse_optional_iso_datetime(data['starts_at'], 'Start date')
    if 'expires_at' in data:
        updates['expires_at'] = _parse_optional_iso_datetime(data['expires_at'], 'Expiry date')
    if 'max_redemptions' in data:
        updates['max_redemptions'] = (
            _parse_int(data['max_redemptions'], 'Max redemptions', min_value=1)
            if data['max_redemptions'] not in (None, '')
            else None
        )
    if 'per_customer_limit' in data and data['per_customer_limit'] not in (None, ''):
        updates['per_customer_limit'] = _parse_int(data['per_customer_limit'], 'Per-customer limit', min_value=1)
    if not updates:
        raise ValidationError('No valid coupon updates supplied.')
    sb = get_supabase_admin()
    res = sb.table('coupons').update(updates).eq('id', coupon_id).execute()
    if not res.data:
        raise NotFoundError('Coupon not found.')
    _audit(sb, 'update_coupon', 'coupons', coupon_id, updates)
    return api_ok(res.data[0], message='Coupon updated.')


@admin_bp.route('/api/v1/admin/reviews/<review_id>', methods=['PATCH'])
@admin_required()
@csrf_protect
def api_moderate_review(review_id):
    data = request.get_json(silent=True) or {}
    status = data.get('status')
    if status not in {'approved', 'rejected', 'pending'}:
        raise ValidationError('Invalid review moderation status.')
    sb = get_supabase_admin()
    res = sb.table('reviews').update({
        'status': status,
        'moderated_by': _admin_actor_id(),
        'moderated_at': datetime.now(timezone.utc).isoformat(),
    }).eq('id', review_id).execute()
    if not res.data:
        raise NotFoundError('Review not found.')
    _audit(sb, 'moderate_review', 'reviews', review_id, {'status': status})
    return api_ok(res.data[0], message=f'Review marked {status}.')


@admin_bp.route('/api/v1/admin/settings/<key>', methods=['PUT'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_update_setting(key):
    if key not in ALLOWED_SETTING_KEYS:
        raise ValidationError('Invalid setting key.')
    data = request.get_json(silent=True) or {}
    value = data.get('value')
    if value is None:
        raise ValidationError('Setting value is required.')
    if key == 'commerce_rules':
        if not isinstance(value, dict):
            raise ValidationError('Commerce rules must be a JSON object.')
        value = dict(value)
        if 'gst_rate' in value:
            value['gst_rate'] = _parse_float(value['gst_rate'], 'GST rate', min_value=0, max_value=0.5)
        if 'shipping_fee' in value:
            value['shipping_fee'] = _parse_float(value['shipping_fee'], 'Shipping fee', min_value=0)
        if 'free_shipping_threshold' in value:
            value['free_shipping_threshold'] = _parse_float(value['free_shipping_threshold'], 'Free shipping threshold', min_value=0)
        if 'cod_max_amount' in value:
            value['cod_max_amount'] = _parse_float(value['cod_max_amount'], 'COD max amount', min_value=0)
        if 'gst_inclusive' in value:
            value['gst_inclusive'] = parse_bool_flag(value['gst_inclusive'], True)
        if 'cod_enabled' in value:
            value['cod_enabled'] = parse_bool_flag(value['cod_enabled'], False)
    sb = get_supabase_admin()
    res = sb.table('site_settings').upsert({
        'key': key,
        'value': value,
        'is_public': bool(data.get('is_public', True)),
        'updated_by': _admin_actor_id(),
    }, on_conflict='key').execute()
    _audit(sb, 'update_site_setting', 'site_settings', key)
    return api_ok(res.data[0] if res.data else {'key': key, 'value': value}, message='Setting saved.')


@admin_bp.route('/api/v1/admin/banners', methods=['POST'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_create_banner():
    data = request.get_json(silent=True) or {}
    title = str(data.get('title') or '').strip()
    if len(title) < 2:
        raise ValidationError('Banner title is required.')
    placement = data.get('placement', 'hero')
    if placement not in ALLOWED_BANNER_PLACEMENTS:
        raise ValidationError('Invalid banner placement.')
    sort_order = _parse_int(data.get('sort_order') if data.get('sort_order') not in (None, '') else 0, 'Sort order')

    cta_url = _validate_safe_url(data.get('cta_url') or '/shop', 'CTA URL') or '/shop'
    secondary_cta_url = _validate_safe_url(data.get('secondary_cta_url') or '', 'Secondary CTA URL')
    image_url = _validate_safe_url(data.get('image_url') or '/static/images/hero-placeholder.svg', 'Image URL') or '/static/images/hero-placeholder.svg'

    sb = get_supabase_admin()
    res = sb.table('homepage_banners').insert({
        'placement': placement,
        'eyebrow': str(data.get('eyebrow') or '').strip(),
        'title': title,
        'subtitle': str(data.get('subtitle') or '').strip(),
        'cta_label': str(data.get('cta_label') or '').strip(),
        'cta_url': cta_url,
        'secondary_cta_label': str(data.get('secondary_cta_label') or '').strip(),
        'secondary_cta_url': secondary_cta_url,
        'image_url': image_url,
        'sort_order': sort_order,
        'is_active': bool(data.get('is_active', True)),
    }).execute()
    banner = res.data[0]
    _audit(sb, 'create_banner', 'homepage_banners', banner.get('id'), {'title': title})
    return api_ok(banner, message='Banner created.', status_code=201)


@admin_bp.route('/api/v1/admin/banners/<banner_id>', methods=['PATCH', 'DELETE'])
@admin_required({'super_admin', 'manager'})
@csrf_protect
def api_update_or_delete_banner(banner_id):
    sb = get_supabase_admin()
    if request.method == 'DELETE':
        res = sb.table('homepage_banners').delete().eq('id', banner_id).execute()
        if not res.data:
            raise NotFoundError('Banner not found.')
        _audit(sb, 'delete_banner', 'homepage_banners', banner_id)
        return api_ok({}, message='Banner deleted.')

    data = request.get_json(silent=True) or {}
    allowed = {
        'placement', 'eyebrow', 'title', 'subtitle', 'cta_label', 'cta_url',
        'secondary_cta_label', 'secondary_cta_url', 'image_url', 'sort_order', 'is_active',
    }
    updates = {}
    for k, v in data.items():
        if k not in allowed:
            continue
        if k == 'placement':
            if v not in ALLOWED_BANNER_PLACEMENTS:
                raise ValidationError('Invalid banner placement.')
            updates[k] = v
        elif k == 'title':
            title = str(v or '').strip()
            if len(title) < 2:
                raise ValidationError('Banner title is required.')
            updates[k] = title
        elif k == 'sort_order':
            updates[k] = _parse_int(v, 'Sort order')
        elif k == 'is_active':
            updates[k] = bool(v)
        elif k in {'cta_url', 'secondary_cta_url', 'image_url'}:
            updates[k] = _validate_safe_url(v, k.replace('_', ' ').title())
        else:
            updates[k] = str(v or '').strip()
    if not updates:
        raise ValidationError('No valid banner fields supplied.')
    res = sb.table('homepage_banners').update(updates).eq('id', banner_id).execute()
    if not res.data:
        raise NotFoundError('Banner not found.')
    _audit(sb, 'update_banner', 'homepage_banners', banner_id, updates)
    return api_ok(res.data[0], message='Banner updated.')


@admin_bp.route('/api/v1/admin/messages/<message_id>', methods=['PATCH'])
@admin_required()
@csrf_protect
def api_update_contact_message(message_id):
    data = request.get_json(silent=True) or {}
    status = str(data.get('status') or '').strip().lower()
    if status not in {'open', 'in_progress', 'resolved', 'closed'}:
        raise ValidationError('Invalid message status.')
    updates = {'status': status}
    if 'admin_notes' in data:
        updates['admin_notes'] = str(data.get('admin_notes') or '')[:1000]
    sb = get_supabase_admin()
    res = sb.table('contact_messages').update(updates).eq('id', message_id).execute()
    if not res.data:
        raise NotFoundError('Message not found.')
    _audit(sb, 'update_contact_message', 'contact_messages', message_id, {'status': status})
    return api_ok(res.data[0], message='Message updated.')


@admin_bp.route('/api/v1/admin/newsletter', methods=['GET'])
@admin_required()
def api_list_newsletter_subscribers():
    sb = get_supabase_admin()
    rows = sb.table('newsletter_subscribers').select('*').order('created_at', desc=True).limit(200).execute().data or []
    return api_ok(rows)


@admin_bp.route('/api/v1/admin/audit-logs', methods=['GET'])
@admin_required()
def api_list_audit_logs():
    sb = get_supabase_admin()
    limit = _parse_int(request.args.get('limit', 100), 'Limit', min_value=1)
    limit = min(limit, 250)
    rows = sb.table('audit_logs').select('*').order('created_at', desc=True).limit(limit).execute().data or []
    return api_ok(rows)


@admin_bp.route('/api/v1/admin/customers', methods=['GET'])
@admin_required()
def api_list_customers():
    sb = get_supabase_admin()
    orders = sb.table('orders').select('user_id, guest_email, customer_name, customer_phone, status, grand_total, created_at').execute().data or []
    profiles = sb.table('profiles').select('id, email, full_name, phone, created_at').order('created_at', desc=True).execute().data or []
    return api_ok(_aggregate_customers(orders, profiles))
