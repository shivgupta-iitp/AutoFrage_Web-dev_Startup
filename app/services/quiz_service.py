"""Transparent Fragrance Finder / Scent Quiz recommendation engine.

Scores only against genuine product attributes and fragrance notes stored
in Supabase and produces explicit match reasons — never random or fabricated claims.
"""


def score_products_for_quiz(products, preferences):
    """Score published products against quiz preferences and explain every match.

    preferences keys:
        family: str (e.g., 'fresh', 'woody', 'floral', 'citrus', 'oriental', 'gourmand', 'aquatic')
        intensity: str ('subtle' | 'moderate' | 'bold')
        occasion: str ('everyday' | 'office' | 'dates' | 'parties' | 'special occasions')
        budget: str ('under_2000' | '2000_3500' | 'above_3500' | 'any')
        notes: list[str] (lowercase note names or slugs)
        gender: str ('men' | 'women' | 'unisex' | 'any')
    """
    pref_family = str(preferences.get('family') or '').strip().lower()
    pref_intensity = str(preferences.get('intensity') or '').strip().lower()
    pref_occasion = str(preferences.get('occasion') or '').strip().lower()
    pref_budget = str(preferences.get('budget') or 'any').strip().lower()
    pref_gender = str(preferences.get('gender') or 'any').strip().lower()
    pref_notes = {str(n).strip().lower() for n in (preferences.get('notes') or []) if str(n).strip()}

    scored = []
    for product in products:
        if not product.get('is_published', True):
            continue
        score = 0
        reasons = []

        prod_family = str(product.get('fragrance_family') or '').strip().lower()
        if pref_family and prod_family == pref_family:
            score += 35
            reasons.append(f"Matches your preferred {product.get('fragrance_family')} fragrance family")

        prod_intensity = str(product.get('intensity') or '').strip().lower()
        if pref_intensity and prod_intensity == pref_intensity:
            score += 20
            reasons.append(f'Matches your {pref_intensity} projection preference')

        prod_occasions = [str(o).strip().lower() for o in (product.get('occasions') or [])]
        if pref_occasion and pref_occasion in prod_occasions:
            score += 20
            reasons.append(f'Composed for {pref_occasion} wear')

        prod_gender = str(product.get('gender') or 'unisex').strip().lower()
        if pref_gender and pref_gender != 'any':
            if prod_gender == pref_gender:
                score += 10
                reasons.append(f'Tailored to {pref_gender} collection preferences')
            elif prod_gender == 'unisex':
                score += 6
                reasons.append('Unisex composition suitable across preferences')

        # Match against real stored product notes
        product_note_names = set()
        for layer in ('top', 'heart', 'base'):
            for note in (product.get('notes_by_layer') or {}).get(layer, []):
                product_note_names.add(str(note.get('name', '')).strip().lower())
                product_note_names.add(str(note.get('slug', '')).strip().lower())

        matched_notes = sorted(
            n for n in pref_notes if n in product_note_names
        )
        if matched_notes:
            score += min(30, len(matched_notes) * 15)
            reasons.append('Features preferred notes: ' + ', '.join(n.title() for n in matched_notes))

        # Check lowest active variant price or base_price against budget
        min_price = float(product.get('min_price') or product.get('base_price') or 0)
        budget_match = False
        if pref_budget == 'under_2000' and min_price <= 2000:
            budget_match = True
            reasons.append('Available within ₹2,000')
        elif pref_budget == '2000_3500' and 1800 <= min_price <= 3500:
            budget_match = True
            reasons.append('Fits your ₹2,000–₹3,500 range')
        elif pref_budget == 'above_3500' and min_price >= 3000:
            budget_match = True
            reasons.append('Matches your reserve-tier budget')

        if budget_match:
            score += 15

        if score > 0:
            scored.append({
                'product': product,
                'score': min(100, score),
                'reasons': reasons,
            })

    scored.sort(key=lambda item: (-item['score'], float(item['product'].get('base_price') or 0)))
    return scored[:6]
