"""Idempotent development seed script for AUTOFRAG.

Populates clearly labeled demonstration catalogue data, fragrance notes,
variants, inventory, coupons, homepage banners, and default site_settings.
Replace all demo records and placeholder images with real AUTOFRAG data
before launch.

Usage:
    python3 scripts/seed_dev.py
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import get_supabase_admin


DEMO_CATEGORIES = [
    {'name': 'Eau de Parfum', 'slug': 'eau-de-parfum', 'description': 'Concentrated signature fragrances.', 'sort_order': 1},
    {'name': 'Discovery Sets', 'slug': 'discovery-sets', 'description': 'Curated sample sets for exploring AUTOFRAG.', 'sort_order': 2},
    {'name': 'Gift Collections', 'slug': 'gift-collections', 'description': 'Presentation boxes crafted for gifting.', 'sort_order': 3},
]

DEMO_COLLECTIONS = [
    {'name': 'Signature Reserve', 'slug': 'signature-reserve', 'description': 'Core house compositions.', 'is_featured': True, 'sort_order': 1},
    {'name': 'Nocturne Edit', 'slug': 'nocturne-edit', 'description': 'Deep evening woods, amber, and spice.', 'is_featured': True, 'sort_order': 2},
    {'name': 'Botanical Dawn', 'slug': 'botanical-dawn', 'description': 'Crisp citrus, white tea, and fresh florals.', 'is_featured': True, 'sort_order': 3},
]

DEMO_NOTES = [
    ('Bergamot', 'bergamot', 'citrus'),
    ('Saffron', 'saffron', 'spicy'),
    ('Cardamom', 'cardamom', 'spicy'),
    ('Pink Pepper', 'pink-pepper', 'spicy'),
    ('Neroli', 'neroli', 'floral'),
    ('Damask Rose', 'damask-rose', 'floral'),
    ('Jasmine Sambac', 'jasmine-sambac', 'floral'),
    ('Iris', 'iris', 'floral'),
    ('Oud', 'oud', 'woody'),
    ('Mysore Sandalwood', 'mysore-sandalwood', 'woody'),
    ('Vetiver', 'vetiver', 'woody'),
    ('Cedarwood', 'cedarwood', 'woody'),
    ('Amber', 'amber', 'oriental'),
    ('Vanilla Bean', 'vanilla-bean', 'gourmand'),
    ('White Musk', 'white-musk', 'musk'),
    ('Sea Salt', 'sea-salt', 'aquatic'),
]

DEMO_PRODUCTS = [
    {
        'name': 'Velvet Saffron (Demo)',
        'slug': 'velvet-saffron-demo',
        'subtitle': 'Demonstration Fragrance — Replace With Real Catalogue',
        'short_description': 'Warm Kashmiri saffron layered over rose and Mysore sandalwood.',
        'description': 'Demonstration product entry showing how AUTOFRAG presents an amber-woody composition with genuine variant pricing and scent notes.',
        'fragrance_story': 'Composed as an evening study in warm saffron threads, velvet damask petals, and smooth sandalwood (demonstration entry).',
        'how_it_smells': 'Opens bright with saffron and bergamot before settling into velvety rose and creamy sandalwood.',
        'who_might_enjoy': 'Suited for evening wearers who gravitate toward warm spiced woods.',
        'how_to_apply': 'Mist once or twice onto clean pulse points (wrists and neck). Do not rub.',
        'ingredients_warnings': 'Demonstration ingredient placeholder. Replace with verified INCI list and IFRA/Cosmetics Rules labelling before sale. Flammable: keep away from open flame.',
        'fragrance_family': 'Oriental',
        'scent_profile': 'Warm, Spiced, Velvety',
        'concentration': 'Eau de Parfum',
        'gender': 'unisex',
        'intensity': 'bold',
        'occasions': ['dates', 'parties', 'special occasions'],
        'seasons': ['autumn', 'winter'],
        'base_price': 2499.00,
        'compare_at_price': 2999.00,
        'image_url': '/static/images/placeholder-bottle.svg',
        'category_slug': 'eau-de-parfum',
        'collection_slug': 'signature-reserve',
        'is_published': True,
        'is_featured': True,
        'is_best_seller': True,
        'is_new_arrival': False,
        'is_perfume_of_month': True,
        'variants': [
            {'sku': 'AF-DEMO-VS-30', 'size_ml': 30, 'size_label': '30 ml', 'price': 1699.00, 'compare_at_price': None, 'stock': 25},
            {'sku': 'AF-DEMO-VS-50', 'size_ml': 50, 'size_label': '50 ml', 'price': 2499.00, 'compare_at_price': 2999.00, 'stock': 40},
            {'sku': 'AF-DEMO-VS-100', 'size_ml': 100, 'size_label': '100 ml', 'price': 3899.00, 'compare_at_price': 4499.00, 'stock': 18},
        ],
        'notes': {
            'top': ['Bergamot', 'Saffron'],
            'heart': ['Damask Rose', 'Cardamom'],
            'base': ['Mysore Sandalwood', 'Amber'],
        },
    },
    {
        'name': 'Coastal Neroli (Demo)',
        'slug': 'coastal-neroli-demo',
        'subtitle': 'Demonstration Fragrance — Replace With Real Catalogue',
        'short_description': 'Sunlit bergamot, neroli blossom, and crisp sea salt over white musk.',
        'description': 'Demonstration product entry representing a clean daytime citrus-aquatic composition.',
        'fragrance_story': 'Composed as a sunlit coastal morning capturing crisp citrus zest, white neroli, and mineral sea air (demonstration entry).',
        'how_it_smells': 'Crisp citrus opening transitioning into airy orange blossom and mineral sea salt.',
        'who_might_enjoy': 'Ideal for warm Indian afternoons, office wear, and minimalists.',
        'how_to_apply': 'Spray lightly on collarbones and wrists after showering.',
        'ingredients_warnings': 'Demonstration ingredient placeholder. Replace with verified INCI list before sale.',
        'fragrance_family': 'Citrus',
        'scent_profile': 'Crisp, Airy, Solar',
        'concentration': 'Eau de Parfum',
        'gender': 'women',
        'intensity': 'subtle',
        'occasions': ['everyday', 'office'],
        'seasons': ['spring', 'summer'],
        'base_price': 1999.00,
        'compare_at_price': None,
        'image_url': '/static/images/placeholder-bottle.svg',
        'category_slug': 'eau-de-parfum',
        'collection_slug': 'botanical-dawn',
        'is_published': True,
        'is_featured': True,
        'is_best_seller': True,
        'is_new_arrival': True,
        'is_perfume_of_month': False,
        'variants': [
            {'sku': 'AF-DEMO-CN-50', 'size_ml': 50, 'size_label': '50 ml', 'price': 1999.00, 'compare_at_price': None, 'stock': 35},
            {'sku': 'AF-DEMO-CN-100', 'size_ml': 100, 'size_label': '100 ml', 'price': 3199.00, 'compare_at_price': None, 'stock': 20},
        ],
        'notes': {
            'top': ['Bergamot', 'Sea Salt'],
            'heart': ['Neroli', 'Jasmine Sambac'],
            'base': ['White Musk', 'Cedarwood'],
        },
    },
    {
        'name': 'Nocturne Oud (Demo)',
        'slug': 'nocturne-oud-demo',
        'subtitle': 'Demonstration Fragrance — Replace With Real Catalogue',
        'short_description': 'Smoky vetiver, roasted cardamom, and deep resinous oud.',
        'description': 'Demonstration product entry representing a structured evening woody fragrance.',
        'fragrance_story': 'Composed as a nocturnal study pairing dry spice and vetiver root with dark resinous oud (demonstration entry).',
        'how_it_smells': 'Spiced cardamom and pink pepper give way to dry vetiver and dark oud.',
        'who_might_enjoy': 'Crafted for formal evenings and lovers of rich woody compositions.',
        'how_to_apply': 'Apply 1–2 sprays on pulse points or outer fabric from 15cm.',
        'ingredients_warnings': 'Demonstration ingredient placeholder. Replace with verified INCI list before sale.',
        'fragrance_family': 'Woody',
        'scent_profile': 'Smoky, Resinous, Grounded',
        'concentration': 'Extrait de Parfum',
        'gender': 'men',
        'intensity': 'bold',
        'occasions': ['dates', 'parties', 'special occasions'],
        'seasons': ['autumn', 'winter'],
        'base_price': 2899.00,
        'compare_at_price': 3299.00,
        'image_url': '/static/images/placeholder-bottle.svg',
        'category_slug': 'eau-de-parfum',
        'collection_slug': 'nocturne-edit',
        'is_published': True,
        'is_featured': True,
        'is_best_seller': True,
        'is_new_arrival': False,
        'is_perfume_of_month': False,
        'variants': [
            {'sku': 'AF-DEMO-NO-50', 'size_ml': 50, 'size_label': '50 ml', 'price': 2899.00, 'compare_at_price': 3299.00, 'stock': 30},
            {'sku': 'AF-DEMO-NO-100', 'size_ml': 100, 'size_label': '100 ml', 'price': 4499.00, 'compare_at_price': 4999.00, 'stock': 12},
        ],
        'notes': {
            'top': ['Cardamom', 'Pink Pepper'],
            'heart': ['Iris', 'Vetiver'],
            'base': ['Oud', 'Amber'],
        },
    },
    {
        'name': 'Atelier Discovery Set (Demo)',
        'slug': 'atelier-discovery-set-demo',
        'subtitle': 'Demonstration Discovery Set — 4 x 5 ml Vials',
        'short_description': 'Experience the house signatures in travel atomizers before choosing your full bottle.',
        'description': 'Demonstration discovery set product entry.',
        'fragrance_story': 'Designed so you can live with each composition across different moods and climates.',
        'how_it_smells': 'Includes fresh citrus, spiced floral, and deep woody profiles.',
        'who_might_enjoy': 'First-time explorers and thoughtful gift givers.',
        'how_to_apply': 'Wear one fragrance per day to experience its full top-to-base evolution.',
        'ingredients_warnings': 'Demonstration ingredient placeholder. Replace with verified INCI list before sale.',
        'fragrance_family': 'Fresh',
        'scent_profile': 'Curated Wardrobe',
        'concentration': 'Eau de Parfum',
        'gender': 'unisex',
        'intensity': 'moderate',
        'occasions': ['everyday', 'office', 'dates'],
        'seasons': ['spring', 'summer', 'autumn', 'winter'],
        'base_price': 899.00,
        'compare_at_price': None,
        'image_url': '/static/images/placeholder-bottle.svg',
        'category_slug': 'discovery-sets',
        'collection_slug': 'signature-reserve',
        'is_published': True,
        'is_featured': False,
        'is_best_seller': False,
        'is_new_arrival': True,
        'is_perfume_of_month': False,
        'is_discovery_set': True,
        'is_gift_set': True,
        'variants': [
            {'sku': 'AF-DEMO-DS-20', 'size_ml': 20, 'size_label': '4 x 5 ml', 'price': 899.00, 'compare_at_price': None, 'stock': 60},
        ],
        'notes': {
            'top': ['Bergamot', 'Cardamom'],
            'heart': ['Damask Rose', 'Neroli'],
            'base': ['Mysore Sandalwood', 'White Musk'],
        },
    },
]


DEFAULT_SETTINGS = [
    {
        'key': 'announcement_bar',
        'is_public': True,
        'value': {
            'enabled': True,
            'text': 'Complimentary shipping on orders above ₹1,999 across serviceable PIN codes',
            'highlight': 'Explore Discovery Sets',
            'link': '/shop?category=discovery-sets',
        },
    },
    {
        'key': 'commerce_rules',
        'is_public': True,
        'value': {
            'gst_rate': 0.18,
            'gst_inclusive': True,
            'shipping_fee': 99,
            'free_shipping_threshold': 1999,
            'cod_enabled': True,
            'cod_max_amount': 15000,
            'estimated_delivery_days': '3–6 business days via compliant surface courier (pending SDS verification)',
        },
    },
    {
        'key': 'grievance_officer',
        'is_public': True,
        'value': {
            'company_legal_name': 'AUTOFRAG Perfumery (Update Legal Entity Name Before Launch)',
            'officer_name': 'Grievance Officer (Assign Before Launch)',
            'email': 'grievance@autofrag.example',
            'phone': '+91-00000-00000',
            'address': 'Update Registered Business Address in Admin Settings',
            'response_sla': 'Acknowledgement within 48 hours; resolution within 30 days as per Consumer Protection (E-Commerce) Rules.',
        },
    },
    {
        'key': 'brand_story',
        'is_public': True,
        'value': {
            'headline': 'Crafted with Restraint, Built for Permanence',
            'summary': 'AUTOFRAG is an independent Indian fragrance house focused on expressive compositions, transparent note pyramids, and thoughtful packaging.',
        },
    },
]


def run_seed():
    app = create_app('development')
    with app.app_context():
        sb = get_supabase_admin()

        cat_map = {}
        for c in DEMO_CATEGORIES:
            res = sb.table('categories').upsert(c, on_conflict='slug').execute()
            cat_map[c['slug']] = res.data[0]['id']

        col_map = {}
        for col in DEMO_COLLECTIONS:
            res = sb.table('collections').upsert(col, on_conflict='slug').execute()
            col_map[col['slug']] = res.data[0]['id']

        note_map = {}
        for name, slug, cat in DEMO_NOTES:
            res = sb.table('fragrance_notes').upsert(
                {'name': name, 'slug': slug, 'note_category': cat}, on_conflict='slug'
            ).execute()
            note_map[name] = res.data[0]['id']

        for p in DEMO_PRODUCTS:
            payload = {
                'category_id': cat_map[p['category_slug']],
                'collection_id': col_map[p['collection_slug']],
                'name': p['name'],
                'slug': p['slug'],
                'subtitle': p['subtitle'],
                'short_description': p['short_description'],
                'description': p['description'],
                'fragrance_story': p['fragrance_story'],
                'how_it_smells': p['how_it_smells'],
                'who_might_enjoy': p['who_might_enjoy'],
                'how_to_apply': p['how_to_apply'],
                'ingredients_warnings': p['ingredients_warnings'],
                'fragrance_family': p['fragrance_family'],
                'scent_profile': p['scent_profile'],
                'concentration': p['concentration'],
                'gender': p['gender'],
                'intensity': p['intensity'],
                'occasions': p['occasions'],
                'seasons': p['seasons'],
                'base_price': p['base_price'],
                'compare_at_price': p['compare_at_price'],
                'image_url': p['image_url'],
                'is_published': p['is_published'],
                'is_featured': p['is_featured'],
                'is_best_seller': p['is_best_seller'],
                'is_new_arrival': p['is_new_arrival'],
                'is_perfume_of_month': p['is_perfume_of_month'],
                'is_discovery_set': p.get('is_discovery_set', False),
                'is_gift_set': p.get('is_gift_set', False),
                'is_demo_data': True,
            }
            prod_res = sb.table('products').upsert(payload, on_conflict='slug').execute()
            product_id = prod_res.data[0]['id']

            sb.table('product_images').delete().eq('product_id', product_id).execute()
            sb.table('product_images').insert({
                'product_id': product_id,
                'image_url': p['image_url'],
                'alt_text': f"{p['name']} bottle placeholder",
                'is_primary': True,
                'sort_order': 0,
            }).execute()

            for idx, v in enumerate(p['variants']):
                var_res = sb.table('product_variants').upsert({
                    'product_id': product_id,
                    'sku': v['sku'],
                    'size_ml': v['size_ml'],
                    'size_label': v['size_label'],
                    'price': v['price'],
                    'compare_at_price': v['compare_at_price'],
                    'sort_order': idx,
                    'is_active': True,
                }, on_conflict='sku').execute()
                variant_id = var_res.data[0]['id']
                existing_inv = sb.table('inventory').select('variant_id').eq('variant_id', variant_id).execute()
                if not existing_inv.data:
                    sb.table('inventory').insert({
                        'variant_id': variant_id,
                        'stock_quantity': v['stock'],
                        'reserved_quantity': 0,
                        'low_stock_threshold': 5,
                    }).execute()

            sb.table('product_notes').delete().eq('product_id', product_id).execute()
            note_rows = []
            for layer, note_names in p['notes'].items():
                for sort_idx, note_name in enumerate(note_names):
                    note_rows.append({
                        'product_id': product_id,
                        'note_id': note_map[note_name],
                        'layer': layer,
                        'sort_order': sort_idx,
                    })
            if note_rows:
                sb.table('product_notes').insert(note_rows).execute()

        sb.table('coupons').upsert({
            'code': 'WELCOME10',
            'description': 'Demo 10% welcome privilege on orders above ₹1,499 (max ₹500 off)',
            'discount_type': 'percentage',
            'discount_value': 10,
            'min_purchase_amount': 1499,
            'max_discount_amount': 500,
            'per_customer_limit': 1,
            'is_active': True,
        }, on_conflict='code').execute()

        for setting in DEFAULT_SETTINGS:
            sb.table('site_settings').upsert(setting, on_conflict='key').execute()

        existing_banners = sb.table('homepage_banners').select('id').eq('placement', 'hero').execute()
        if not existing_banners.data:
            sb.table('homepage_banners').insert({
                'placement': 'hero',
                'eyebrow': 'AUTOFRAG ATELIER INDIA',
                'title': 'The Scent of Distinction',
                'subtitle': 'Small-batch fragrances composed with precision, warmth, and enduring clarity.',
                'cta_label': 'Shop Now',
                'cta_url': '/shop',
                'secondary_cta_label': 'Find Your Scent',
                'secondary_cta_url': '/fragrance-finder',
                'image_url': '/static/images/hero-placeholder.svg',
                'sort_order': 0,
                'is_active': True,
            }).execute()

        print('Demo seed completed successfully.')


if __name__ == '__main__':
    run_seed()
