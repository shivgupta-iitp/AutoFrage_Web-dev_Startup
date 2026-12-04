"""CMS, site settings, policy content, FAQ, newsletter, and contact message service."""

import logging
from flask import current_app
from app.extensions import get_supabase_admin
from app.utils.cache import storefront_cache
from app.utils.responses import ValidationError
from app.validators.schemas import validate_email, validate_indian_phone, validate_non_empty

logger = logging.getLogger('autofrag.content')

DEFAULT_SITE_SETTINGS = {
    'announcement_bar': {
        'enabled': True,
        'text': 'Complimentary shipping on orders above ₹1,999 across serviceable Indian PIN codes',
        'highlight': 'Shop Discovery Sets',
        'link': '/shop?category=discovery-sets',
    },
    'commerce_rules': {
        'gst_rate': 0.18,
        'gst_inclusive': True,
        'shipping_fee': 99,
        'free_shipping_threshold': 1999,
        'cod_enabled': True,
        'cod_max_amount': 15000,
        'estimated_delivery_days': '3–6 business days via compliant surface courier (subject to PIN serviceability & SDS courier acceptance)',
    },
    'grievance_officer': {
        'company_legal_name': 'AUTOFRAG Perfumery',
        'officer_name': 'Customer Grievance Desk',
        'email': 'grievance@autofrag.in',
        'phone': '+91-00000-00000',
        'address': 'Mumbai, Maharashtra, India',
        'response_sla': 'Acknowledgement within 48 hours; resolution within 30 days under Consumer Protection (E-Commerce) Rules.',
    },
    'brand_story': {
        'headline': 'Crafted with Restraint, Built for Permanence',
        'summary': 'AUTOFRAG is an independent Indian fragrance house dedicated to expressive compositions, transparent note pyramids, and quiet luxury.',
    },
    'policies': {
        'shipping': '',
        'returns': '',
        'cancellation': '',
        'privacy': '',
        'terms': '',
        'grievance': '',
    },
    'faqs': [
        {
            'q': 'How do I choose a fragrance without smelling it first?',
            'a': 'Take our Fragrance Finder quiz or begin with a Discovery Set so you can wear each scent on your skin across a full day before committing to a full bottle.',
        },
        {
            'q': 'Where does AUTOFRAG ship?',
            'a': 'We ship across serviceable Indian PIN codes using courier partners approved for alcohol-based fragrances. Enter your PIN code on any product page to view serviceability.',
        },
        {
            'q': 'Are prices inclusive of GST?',
            'a': 'Yes, unless configured otherwise, displayed INR prices include applicable GST, with the full tax breakdown shown at checkout.',
        },
        {
            'q': 'What is your return and damage policy?',
            'a': 'Due to hygiene and safety regulations, opened fragrances cannot be returned. Damaged, defective, or incorrect deliveries are replaced or refunded upon prompt verification—see our Return & Refund Policy.',
        },
    ],
}


def get_public_site_settings():
    """Load public site settings from Supabase with safe fallbacks."""
    cached = storefront_cache.get('content:site_settings')
    if cached is not None:
        return cached

    settings = {k: dict(v) if isinstance(v, dict) else list(v) for k, v in DEFAULT_SITE_SETTINGS.items()}
    # Apply Flask config (.env) commerce defaults before DB site_settings overrides
    rules = settings.setdefault('commerce_rules', {})
    rules['gst_rate'] = current_app.config.get('DEFAULT_GST_RATE', rules.get('gst_rate', 0.18))
    rules['shipping_fee'] = current_app.config.get('DEFAULT_SHIPPING_FEE', rules.get('shipping_fee', 99))
    rules['free_shipping_threshold'] = current_app.config.get('FREE_SHIPPING_THRESHOLD', rules.get('free_shipping_threshold', 1999))
    rules['cod_enabled'] = current_app.config.get('COD_ENABLED', rules.get('cod_enabled', False))
    rules['cod_max_amount'] = current_app.config.get('COD_MAX_ORDER_AMOUNT', rules.get('cod_max_amount', 5000))

    try:
        sb = get_supabase_admin()
        res = sb.table('site_settings').select('key, value').eq('is_public', True).execute()
        for row in res.data or []:
            if row.get('key') and row.get('value') is not None:
                if row['key'] == 'commerce_rules' and isinstance(row['value'], dict):
                    settings['commerce_rules'] = {**rules, **row['value']}
                else:
                    settings[row['key']] = row['value']
    except RuntimeError:
        pass
    except Exception as exc:
        logger.warning('Could not load site_settings from Supabase; using defaults: %s', exc)

    storefront_cache.set('content:site_settings', settings, ttl=30)
    return settings


def get_homepage_banners():
    """Return active hero/promo banners with a clearly marked local placeholder fallback."""
    cached = storefront_cache.get('content:banners')
    if cached is not None:
        return cached

    fallback = [{
        'placement': 'hero',
        'eyebrow': 'AUTOFRAG ATELIER INDIA',
        'title': 'The Scent of Distinction',
        'subtitle': 'Small-batch fragrances composed with precision, warmth, and enduring clarity.',
        'cta_label': 'Shop Now',
        'cta_url': '/shop',
        'secondary_cta_label': 'Find Your Scent',
        'secondary_cta_url': '/fragrance-finder',
        'image_url': '/static/images/hero-placeholder.svg',
    }]
    try:
        sb = get_supabase_admin()
        res = (
            sb.table('homepage_banners')
            .select('*')
            .eq('is_active', True)
            .order('sort_order')
            .execute()
        )
        banners = res.data or fallback
    except RuntimeError:
        banners = fallback
    except Exception as exc:
        logger.warning('Could not fetch homepage_banners: %s', exc)
        banners = fallback

    storefront_cache.set('content:banners', banners, ttl=30)
    return banners


def subscribe_newsletter(email, consent_source='footer'):
    """Persist a newsletter subscription with explicit consent tracking."""
    cleaned_email = validate_email(email)
    sb = get_supabase_admin()
    sb.table('newsletter_subscribers').upsert(
        {
            'email': cleaned_email,
            'status': 'subscribed',
            'consent_source': str(consent_source or 'footer')[:60],
        },
        on_conflict='email',
    ).execute()
    return {'email': cleaned_email, 'status': 'subscribed'}


def submit_contact_message(payload):
    """Validate and persist a customer support or grievance inquiry."""
    if not isinstance(payload, dict):
        raise ValidationError('Invalid contact form submission.')
    name = validate_non_empty(payload.get('name'), 'Name', 2, 120, 'name')
    email = validate_email(payload.get('email'))
    phone = ''
    if payload.get('phone'):
        phone = validate_indian_phone(payload.get('phone'))
    subject = validate_non_empty(payload.get('subject'), 'Subject', 3, 180, 'subject')
    message = validate_non_empty(payload.get('message'), 'Message', 10, 3000, 'message')
    category = payload.get('category', 'general')
    if category not in {'general', 'order', 'grievance', 'privacy'}:
        category = 'general'

    sb = get_supabase_admin()
    res = sb.table('contact_messages').insert({
        'name': name,
        'email': email,
        'phone': phone or None,
        'subject': subject,
        'message': message,
        'category': category,
        'status': 'open',
    }).execute()
    return res.data[0] if res.data else {'status': 'open'}
