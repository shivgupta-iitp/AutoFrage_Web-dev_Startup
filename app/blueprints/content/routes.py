"""Editorial, legal policy, contact/grievance, newsletter, and SEO endpoints."""

from xml.sax.saxutils import escape as xml_escape
from flask import Blueprint, Response, current_app, redirect, render_template, request, url_for
from app.middleware.auth import csrf_protect
from app.services.catalog_service import list_all_published_for_sitemap, list_filter_facets
from app.services.content_service import (
    get_public_site_settings,
    submit_contact_message,
    subscribe_newsletter,
)
from app.utils.rate_limit import rate_limit
from app.utils.responses import NotFoundError, api_ok

content_bp = Blueprint('content', __name__, template_folder='../../templates')

POLICIES = {
    'shipping': {
        'title': 'Shipping & Delivery Policy',
        'summary': 'How AUTOFRAG dispatches fragrances safely across serviceable Indian PIN codes.',
    },
    'returns': {
        'title': 'Return & Refund Policy',
        'summary': 'Eligibility, damaged-in-transit replacements, and refund timelines.',
    },
    'cancellation': {
        'title': 'Cancellation Policy',
        'summary': 'When and how an order can be cancelled prior to dispatch.',
    },
    'privacy': {
        'title': 'Privacy Policy (DPDP Act Compliant)',
        'summary': 'How personal data is collected, used, protected, and erased upon request.',
    },
    'terms': {
        'title': 'Terms & Conditions',
        'summary': 'Terms governing purchases and use of the AUTOFRAG storefront.',
    },
    'grievance': {
        'title': 'Grievance Redressal & Customer Support',
        'summary': 'Consumer Protection (E-Commerce) Rules contact details and resolution timelines.',
    },
}


@content_bp.route('/about')
def about_page():
    return render_template('content/about.html')


@content_bp.route('/our-story')
def story_page():
    return render_template('content/story.html')


@content_bp.route('/story')
def story_page_alias():
    return redirect(url_for('content.story_page'), code=301)


@content_bp.route('/faq')
def faq_page():
    settings = get_public_site_settings()
    return render_template('content/faq.html', faqs=settings.get('faqs', []))


@content_bp.route('/contact')
def contact_page():
    settings = get_public_site_settings()
    return render_template('content/contact.html', grievance=settings.get('grievance_officer', {}))


@content_bp.route('/policies/<slug>')
def policy_page(slug):
    meta = POLICIES.get(slug)
    if not meta:
        raise NotFoundError('Policy page not found.')
    settings = get_public_site_settings()
    custom_policies = settings.get('policies', {})
    return render_template(
        'content/policy.html',
        policy_slug=slug,
        policy=meta,
        custom_policy_body=(custom_policies.get(slug) or '').strip() if isinstance(custom_policies, dict) else '',
        grievance=settings.get('grievance_officer', {}),
        commerce_rules=settings.get('commerce_rules', {}),
    )


@content_bp.route('/robots.txt')
def robots_txt():
    if not current_app.config.get('ALLOW_INDEXING', False):
        return Response('User-agent: *\nDisallow: /\n', mimetype='text/plain')
    base_url = current_app.config.get('APP_BASE_URL', 'http://127.0.0.1:5051')
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin',
        'Disallow: /checkout',
        'Disallow: /cart',
        'Disallow: /api/',
        f'Sitemap: {base_url}/sitemap.xml',
    ]
    return Response('\n'.join(lines) + '\n', mimetype='text/plain')


@content_bp.route('/sitemap.xml')
def sitemap_xml():
    base_url = current_app.config.get('APP_BASE_URL', 'http://127.0.0.1:5051')
    static_paths = [
        '/', '/shop', '/collections', '/fragrance-finder', '/track-order', '/about', '/our-story', '/faq', '/contact',
        '/policies/shipping', '/policies/returns', '/policies/cancellation',
        '/policies/privacy', '/policies/terms', '/policies/grievance',
    ]
    products = list_all_published_for_sitemap()
    collections = list_filter_facets()['collections']

    xml_entries = [f'<url><loc>{xml_escape(f"{base_url}{p}")}</loc></url>' for p in static_paths]
    xml_entries.extend(
        f"<url><loc>{xml_escape(base_url + '/collections/' + c['slug'])}</loc></url>"
        for c in collections
    )
    for p in products:
        loc = xml_escape(f"{base_url}/product/{p['slug']}")
        lastmod = str(p.get('updated_at') or '')[:10]
        if lastmod:
            xml_entries.append(f'<url><loc>{loc}</loc><lastmod>{xml_escape(lastmod)}</lastmod></url>')
        else:
            xml_entries.append(f'<url><loc>{loc}</loc></url>')

    xml_items = ''.join(xml_entries)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'{xml_items}'
        '</urlset>'
    )
    return Response(xml, mimetype='application/xml')


@content_bp.route('/api/v1/newsletter/subscribe', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=10, window_seconds=300, scope='newsletter')
def api_newsletter_subscribe():
    data = request.get_json(silent=True) or {}
    res = subscribe_newsletter(data.get('email'), data.get('consent_source', 'footer'))
    return api_ok(res, message='Thank you for subscribing to AUTOFRAG.', status_code=201)


@content_bp.route('/api/v1/contact', methods=['POST'])
@csrf_protect
@rate_limit(max_requests=8, window_seconds=300, scope='contact')
def api_contact_submit():
    data = request.get_json(silent=True) or {}
    res = submit_contact_message(data)
    return api_ok(res, message='Your message has been received. Our team will respond shortly.', status_code=201)
