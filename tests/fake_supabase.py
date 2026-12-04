"""Deterministic in-memory Supabase stub for integration tests."""

from copy import deepcopy
import uuid


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    def __init__(self, db, table_name):
        self.db = db
        self.table_name = table_name
        self.op = 'select'
        self.payload = None
        self.on_conflict = None
        self.filters = []
        self.limit_n = None
        self.order_col = None
        self.order_desc = False
        self.single_mode = False

    def select(self, *_args, **_kwargs):
        self.op = 'select'
        return self

    def insert(self, payload):
        self.op = 'insert'
        self.payload = deepcopy(payload)
        return self

    def update(self, payload):
        self.op = 'update'
        self.payload = deepcopy(payload)
        return self

    def upsert(self, payload, on_conflict=None):
        self.op = 'upsert'
        self.payload = deepcopy(payload)
        self.on_conflict = on_conflict
        return self

    def delete(self):
        self.op = 'delete'
        return self

    def eq(self, col, val):
        self.filters.append(('eq', col, val))
        return self

    def neq(self, col, val):
        self.filters.append(('neq', col, val))
        return self

    def ilike(self, col, val):
        self.filters.append(('ilike', col, val))
        return self

    def in_(self, col, vals):
        self.filters.append(('in', col, list(vals)))
        return self

    def order(self, col, desc=False):
        self.order_col = col
        self.order_desc = desc
        return self

    def limit(self, n):
        self.limit_n = n
        return self

    def single(self):
        self.single_mode = True
        return self

    def _matches(self, row):
        for kind, col, val in self.filters:
            rv = row.get(col)
            if kind == 'eq' and str(rv) != str(val) if (rv is not None and val is not None) else rv != val:
                if rv != val:
                    return False
            elif kind == 'neq' and rv == val:
                return False
            elif kind == 'ilike' and str(rv or '').lower() != str(val or '').lower():
                return False
            elif kind == 'in' and rv not in val:
                return False
        return True

    def _hydrate_relations(self, row):
        out = deepcopy(row)
        if self.table_name == 'cart_items':
            v = next((x for x in self.db.tables['product_variants'] if x['id'] == row['variant_id']), None)
            if v:
                v_copy = deepcopy(v)
                p = next((x for x in self.db.tables['products'] if x['id'] == v['product_id']), None)
                v_copy['products'] = deepcopy(p)
                out['product_variants'] = v_copy
        elif self.table_name == 'product_variants':
            p = next((x for x in self.db.tables['products'] if x['id'] == row['product_id']), None)
            out['products'] = deepcopy(p)
            inv = next((i for i in self.db.tables['inventory'] if i['variant_id'] == row['id']), None)
            out['inventory'] = deepcopy(inv) if inv else {}
        elif self.table_name == 'product_notes':
            n = next((x for x in self.db.tables['fragrance_notes'] if x['id'] == row['note_id']), None)
            out['fragrance_notes'] = deepcopy(n)
        elif self.table_name == 'products':
            cat = next((x for x in self.db.tables['categories'] if x['id'] == row.get('category_id')), None)
            col = next((x for x in self.db.tables['collections'] if x['id'] == row.get('collection_id')), None)
            out['categories'] = deepcopy(cat)
            out['collections'] = deepcopy(col)
            vars_ = [deepcopy(v) for v in self.db.tables['product_variants'] if v['product_id'] == row['id']]
            for v in vars_:
                inv = next((i for i in self.db.tables['inventory'] if i['variant_id'] == v['id']), None)
                v['inventory'] = deepcopy(inv) if inv else {}
            out['product_variants'] = vars_
        elif self.table_name == 'orders':
            out['order_items'] = [deepcopy(i) for i in self.db.tables['order_items'] if i['order_id'] == row['id']]
            out['payments'] = [deepcopy(p) for p in self.db.tables['payments'] if p['order_id'] == row['id']]
            out['shipment_events'] = [deepcopy(s) for s in self.db.tables['shipment_events'] if s['order_id'] == row['id']]
        elif self.table_name == 'reviews':
            p = next((x for x in self.db.tables['products'] if x['id'] == row.get('product_id')), None)
            prof = next((x for x in self.db.tables['profiles'] if x['id'] == row.get('user_id')), None)
            out['products'] = deepcopy(p)
            out['profiles'] = deepcopy(prof)
        return out

    def execute(self):
        rows = self.db.tables.setdefault(self.table_name, [])

        if self.op == 'insert':
            items = self.payload if isinstance(self.payload, list) else [self.payload]
            inserted = []
            for item in items:
                row = deepcopy(item)
                row.setdefault('id', str(uuid.uuid4()))
                row.setdefault('created_at', '2026-12-04T00:00:00Z')
                rows.append(row)
                inserted.append(deepcopy(row))
            return FakeResponse(inserted)

        if self.op == 'upsert':
            items = self.payload if isinstance(self.payload, list) else [self.payload]
            out = []
            for item in items:
                match = None
                if self.on_conflict:
                    match = next((r for r in rows if r.get(self.on_conflict) == item.get(self.on_conflict)), None)
                if match:
                    match.update(deepcopy(item))
                    out.append(deepcopy(match))
                else:
                    row = deepcopy(item)
                    row.setdefault('id', str(uuid.uuid4()))
                    row.setdefault('created_at', '2026-12-04T00:00:00Z')
                    rows.append(row)
                    out.append(deepcopy(row))
            return FakeResponse(out)

        if self.op == 'update':
            updated = []
            for r in rows:
                if self._matches(r):
                    r.update(deepcopy(self.payload))
                    updated.append(deepcopy(r))
            return FakeResponse(updated)

        if self.op == 'delete':
            kept = []
            removed = []
            for r in rows:
                if self._matches(r):
                    removed.append(r)
                else:
                    kept.append(r)
            self.db.tables[self.table_name] = kept
            return FakeResponse(removed)

        # select
        matched = [self._hydrate_relations(r) for r in rows if self._matches(r)]
        if self.order_col:
            matched.sort(key=lambda r: str(r.get(self.order_col, '')), reverse=self.order_desc)
        if self.limit_n is not None:
            matched = matched[:self.limit_n]
        if self.single_mode:
            return FakeResponse(matched[0] if matched else None)
        return FakeResponse(matched)


class FakeRpc:
    def __init__(self, db, name, params):
        self.db = db
        self.name = name
        self.params = params

    def execute(self):
        if self.name == 'create_order_atomic':
            idem = self.params.get('p_idempotency_key')
            if idem:
                existing = next((o for o in self.db.tables['orders'] if o.get('idempotency_key') == idem), None)
                if existing:
                    return FakeResponse({
                        'order_id': existing['id'],
                        'order_number': existing['order_number'],
                        'status': existing['status'],
                        'payment_status': existing['payment_status'],
                        'grand_total': existing['grand_total'],
                        'idempotent_replay': True,
                    })

            for item in self.params['p_items']:
                inv = next((i for i in self.db.tables['inventory'] if i['variant_id'] == item['variant_id']), None)
                if not inv or (inv['stock_quantity'] - inv['reserved_quantity']) < item['quantity']:
                    raise Exception(f"INSUFFICIENT_STOCK:{item['product_name']}")

            pm = self.params['p_payment_method']
            o_status = 'confirmed' if pm == 'cod' else 'pending'
            p_status = 'cod_pending' if pm == 'cod' else 'pending'
            order_id = str(uuid.uuid4())
            self.db.tables['orders'].append({
                'id': order_id,
                'order_number': self.params['p_order_number'],
                'user_id': self.params.get('p_user_id'),
                'guest_email': self.params['p_guest_email'],
                'customer_name': self.params['p_customer_name'],
                'customer_phone': self.params['p_customer_phone'],
                'status': o_status,
                'payment_method': pm,
                'payment_status': p_status,
                'subtotal': self.params['p_subtotal'],
                'discount_total': self.params['p_discount_total'],
                'shipping_fee': self.params['p_shipping_fee'],
                'tax_total': self.params['p_tax_total'],
                'grand_total': self.params['p_grand_total'],
                'coupon_id': self.params.get('p_coupon_id'),
                'coupon_code': self.params.get('p_coupon_code'),
                'shipping_address_snapshot': self.params['p_shipping_address'],
                'idempotency_key': idem,
                'created_at': '2026-12-04T00:00:00Z',
            })
            for item in self.params['p_items']:
                self.db.tables['order_items'].append({
                    'id': str(uuid.uuid4()),
                    'order_id': order_id,
                    **item,
                })
                inv = next(i for i in self.db.tables['inventory'] if i['variant_id'] == item['variant_id'])
                if pm == 'cod':
                    inv['stock_quantity'] -= item['quantity']
                else:
                    inv['reserved_quantity'] += item['quantity']

            coupon_id = self.params.get('p_coupon_id')
            if coupon_id:
                self.db.tables['coupon_redemptions'].append({
                    'id': str(uuid.uuid4()),
                    'coupon_id': coupon_id,
                    'order_id': order_id,
                    'user_id': self.params.get('p_user_id'),
                    'customer_email': str(self.params.get('p_guest_email') or '').lower(),
                    'discount_applied': self.params.get('p_discount_total', 0.0),
                })
                coup = next((c for c in self.db.tables['coupons'] if c['id'] == coupon_id), None)
                if coup:
                    coup['redemption_count'] = int(coup.get('redemption_count') or 0) + 1

            self.db.tables['shipment_events'].append({
                'id': str(uuid.uuid4()),
                'order_id': order_id,
                'status': o_status,
                'note': 'COD order placed and confirmed' if pm == 'cod' else 'Order created, awaiting payment confirmation',
                'created_at': '2026-12-04T00:00:00Z',
            })

            if pm == 'cod':
                self.db.tables['payments'].append({
                    'id': str(uuid.uuid4()),
                    'order_id': order_id,
                    'gateway': 'cod',
                    'amount': self.params['p_grand_total'],
                    'currency': 'INR',
                    'status': 'cod_pending',
                })
                cart_id = self.params.get('p_cart_id')
                if cart_id:
                    self.db.tables['cart_items'] = [
                        ci for ci in self.db.tables['cart_items'] if ci.get('cart_id') != cart_id
                    ]
                    for c in self.db.tables['carts']:
                        if c.get('id') == cart_id:
                            c['applied_coupon_code'] = None

            return FakeResponse({
                'order_id': order_id,
                'order_number': self.params['p_order_number'],
                'status': o_status,
                'payment_status': p_status,
                'grand_total': self.params['p_grand_total'],
                'idempotent_replay': False,
            })

        if self.name == 'verify_payment_atomic':
            ev_id = self.params['p_event_id']
            existing_ev = next((e for e in self.db.tables['payment_events'] if e['event_id'] == ev_id), None)
            if existing_ev:
                pay = next((p for p in self.db.tables['payments'] if p['id'] == existing_ev.get('payment_id')), None)
                order = next((o for o in self.db.tables['orders'] if pay and o['id'] == pay['order_id']), None)
                return FakeResponse({
                    'already_processed': True,
                    'payment_found': order is not None,
                    'order_id': order['id'] if order else None,
                    'order_number': order['order_number'] if order else None,
                    'status': order['status'] if order else 'unknown',
                    'payment_status': order['payment_status'] if order else None,
                })
            pay = next((p for p in self.db.tables['payments'] if p['razorpay_order_id'] == self.params['p_razorpay_order_id']), None)
            if not pay:
                return FakeResponse({'already_processed': False, 'payment_found': False})
            order = next((o for o in self.db.tables['orders'] if o['id'] == pay['order_id']), None)
            self.db.tables['payment_events'].append({
                'id': str(uuid.uuid4()),
                'payment_id': pay['id'],
                'event_id': ev_id,
                'event_type': self.params['p_event_type'],
            })
            if order and order.get('status') == 'cancelled':
                return FakeResponse({
                    'already_cancelled': True,
                    'payment_found': True,
                    'order_id': order['id'],
                    'order_number': order['order_number'],
                    'status': order['status'],
                })
            if self.params['p_signature_verified'] and pay['status'] != 'paid':
                pay['status'] = 'paid'
                pay['razorpay_payment_id'] = self.params['p_razorpay_payment_id']
                if order:
                    order['payment_status'] = 'paid'
                    if order.get('status') == 'pending':
                        order['status'] = 'confirmed'
                    for item in self.db.tables['order_items']:
                        if item['order_id'] == order['id'] and item.get('variant_id'):
                            inv = next((i for i in self.db.tables['inventory'] if i['variant_id'] == item['variant_id']), None)
                            if inv:
                                inv['stock_quantity'] = max(0, inv['stock_quantity'] - item['quantity'])
                                inv['reserved_quantity'] = max(0, inv['reserved_quantity'] - item['quantity'])
            return FakeResponse({
                'already_processed': False,
                'payment_found': True,
                'order_id': pay['order_id'],
                'order_number': order['order_number'] if order else None,
                'status': 'paid',
            })

        if self.name == 'cancel_order_atomic':
            order_id = self.params.get('p_order_id')
            note = self.params.get('p_note') or 'Order cancelled'
            order = next((o for o in self.db.tables['orders'] if o['id'] == order_id), None)
            if not order:
                raise Exception('ORDER_NOT_FOUND')
            if order.get('status') in ('cancelled', 'delivered', 'refunded'):
                raise Exception(f"ORDER_NOT_CANCELLABLE:{order.get('status')}")

            for item in self.db.tables['order_items']:
                if item['order_id'] == order_id and item.get('variant_id'):
                    inv = next((i for i in self.db.tables['inventory'] if i['variant_id'] == item['variant_id']), None)
                    if not inv:
                        continue
                    if order.get('payment_method') == 'razorpay' and order.get('payment_status') in ('pending', 'failed', 'authorized'):
                        inv['reserved_quantity'] = max(0, inv['reserved_quantity'] - item['quantity'])
                    else:
                        inv['stock_quantity'] += item['quantity']

            restored_reds = [r for r in self.db.tables['coupon_redemptions'] if r.get('order_id') == order_id]
            if restored_reds:
                self.db.tables['coupon_redemptions'] = [
                    r for r in self.db.tables['coupon_redemptions'] if r.get('order_id') != order_id
                ]
                for red in restored_reds:
                    coup = next((c for c in self.db.tables['coupons'] if c['id'] == red.get('coupon_id')), None)
                    if coup:
                        coup['redemption_count'] = max(0, int(coup.get('redemption_count') or 0) - 1)

            new_payment_status = (
                'failed' if order.get('payment_status') in ('pending', 'authorized') else order.get('payment_status')
            )
            order['status'] = 'cancelled'
            order['payment_status'] = new_payment_status

            for pay in self.db.tables['payments']:
                if pay.get('order_id') == order_id and pay.get('status') in ('created', 'attempted'):
                    pay['status'] = 'failed'
                    pay.setdefault('failure_reason', note)

            self.db.tables['shipment_events'].append({
                'id': str(uuid.uuid4()),
                'order_id': order_id,
                'status': 'cancelled',
                'note': note,
                'created_at': '2026-12-04T00:00:00Z',
            })
            return FakeResponse({
                'order_id': order_id,
                'status': 'cancelled',
                'payment_status': new_payment_status,
            })

        return FakeResponse({})


class FakeAdminAuth:
    def __init__(self, auth_ref):
        self._auth = auth_ref
        self.updated_passwords = {}

    def create_user(self, attrs):
        email = str(attrs.get('email') or '').strip().lower()
        if email in self._auth.users_by_email:
            raise ValueError('User already registered')
        uid = f'user-{len(self._auth.users_by_email) + 1}'
        user = FakeAuthUser(uid, email, attrs.get('user_metadata') or {})
        self._auth.users_by_email[email] = {'user': user, 'password': attrs.get('password')}
        return FakeAuthUserResp(user)

    def update_user_by_id(self, user_id, attrs):
        self.updated_passwords[user_id] = attrs.get('password')
        for rec in self._auth.users_by_email.values():
            if rec['user'].id == user_id:
                rec['password'] = attrs.get('password')
        return {'user': {'id': user_id}}


class FakeAuthUser:
    def __init__(self, user_id, email, user_metadata=None):
        self.id = user_id
        self.email = email
        self.user_metadata = user_metadata or {}


class FakeAuthSession:
    def __init__(self, access_token, refresh_token):
        self.access_token = access_token
        self.refresh_token = refresh_token


class FakeAuthUserResp:
    def __init__(self, user, session=None):
        self.user = user
        self.session = session


class FakeAuth:
    def __init__(self):
        self.users_by_email = {}
        self.tokens = {'valid-recovery-token': FakeAuthUser('cust-1', 'cust@example.com')}
        self.refresh_tokens = {}
        self.admin = FakeAdminAuth(self)

    def sign_in_with_password(self, creds):
        email = str(creds.get('email') or '').strip().lower()
        pw = creds.get('password')
        rec = self.users_by_email.get(email)
        if not rec or rec['password'] != pw:
            raise ValueError('Invalid login credentials')
        tok = f"tok-{rec['user'].id}-{len(self.tokens) + 1}"
        rtok = f"rtok-{rec['user'].id}-{len(self.refresh_tokens) + 1}"
        self.tokens[tok] = rec['user']
        self.refresh_tokens[rtok] = rec['user']
        return FakeAuthUserResp(rec['user'], FakeAuthSession(tok, rtok))

    def refresh_session(self, refresh_token):
        user = self.refresh_tokens.get(refresh_token)
        if not user:
            raise ValueError('Invalid refresh token')
        new_tok = f"tok-refreshed-{user.id}"
        new_rtok = f"rtok-refreshed-{user.id}"
        self.tokens[new_tok] = user
        self.refresh_tokens[new_rtok] = user
        return FakeAuthUserResp(user, FakeAuthSession(new_tok, new_rtok))

    def get_user(self, token):
        user = self.tokens.get(token)
        if user:
            return FakeAuthUserResp(user)
        raise ValueError('Invalid token')


class FakeSupabase:
    def __init__(self):
        self.auth = FakeAuth()
        self.tables = {
            'profiles': [],
            'addresses': [],
            'admin_roles': [],
            'audit_logs': [],
            'categories': [{'id': 'cat-1', 'name': 'Eau de Parfum', 'slug': 'eau-de-parfum', 'is_active': True, 'sort_order': 1}],
            'collections': [{'id': 'col-1', 'name': 'Signature Reserve', 'slug': 'signature-reserve', 'description': 'Core edit', 'is_active': True, 'is_featured': True, 'sort_order': 1}],
            'products': [
                {
                    'id': 'prod-1',
                    'category_id': 'cat-1',
                    'collection_id': 'col-1',
                    'name': 'Velvet Saffron',
                    'slug': 'velvet-saffron',
                    'short_description': 'Saffron and sandalwood.',
                    'description': 'Warm spiced woods.',
                    'fragrance_family': 'Oriental',
                    'scent_profile': 'Warm',
                    'concentration': 'Eau de Parfum',
                    'gender': 'unisex',
                    'intensity': 'bold',
                    'occasions': ['dates', 'parties'],
                    'seasons': ['winter'],
                    'base_price': 2499.0,
                    'compare_at_price': 2999.0,
                    'image_url': '/static/images/placeholder-bottle.svg',
                    'is_published': True,
                    'is_featured': True,
                    'is_best_seller': True,
                    'is_new_arrival': False,
                    'is_perfume_of_month': True,
                    'created_at': '2026-12-01T00:00:00Z',
                },
                {
                    'id': 'prod-draft',
                    'category_id': 'cat-1',
                    'collection_id': 'col-1',
                    'name': 'Unpublished Secret',
                    'slug': 'unpublished-secret',
                    'short_description': 'Draft item.',
                    'description': 'Draft.',
                    'fragrance_family': 'Woody',
                    'concentration': 'Eau de Parfum',
                    'gender': 'men',
                    'intensity': 'moderate',
                    'occasions': ['office'],
                    'seasons': ['autumn'],
                    'base_price': 1999.0,
                    'image_url': '/static/images/placeholder-bottle.svg',
                    'is_published': False,
                    'is_featured': False,
                    'is_best_seller': False,
                    'is_new_arrival': False,
                    'created_at': '2026-12-02T00:00:00Z',
                },
            ],
            'product_variants': [
                {
                    'id': 'var-1',
                    'product_id': 'prod-1',
                    'sku': 'AF-VS-50',
                    'size_ml': 50,
                    'size_label': '50 ml',
                    'price': 2499.0,
                    'compare_at_price': 2999.0,
                    'is_active': True,
                    'sort_order': 0,
                }
            ],
            'product_images': [
                {'id': 'img-1', 'product_id': 'prod-1', 'image_url': '/static/images/placeholder-bottle.svg', 'alt_text': 'Velvet Saffron', 'is_primary': True, 'sort_order': 0}
            ],
            'fragrance_notes': [
                {'id': 'note-1', 'name': 'Saffron', 'slug': 'saffron', 'note_category': 'spicy'}
            ],
            'product_notes': [
                {'product_id': 'prod-1', 'note_id': 'note-1', 'layer': 'top', 'sort_order': 0}
            ],
            'inventory': [
                {'variant_id': 'var-1', 'stock_quantity': 10, 'reserved_quantity': 0, 'low_stock_threshold': 3}
            ],
            'inventory_movements': [],
            'carts': [],
            'cart_items': [],
            'wishlists': [],
            'wishlist_items': [],
            'coupons': [
                {
                    'id': 'coup-1',
                    'code': 'WELCOME10',
                    'discount_type': 'percentage',
                    'discount_value': 10.0,
                    'min_purchase_amount': 1499.0,
                    'max_discount_amount': 500.0,
                    'per_customer_limit': 1,
                    'redemption_count': 0,
                    'is_active': True,
                }
            ],
            'coupon_redemptions': [],
            'orders': [],
            'order_items': [],
            'payments': [],
            'payment_events': [],
            'shipment_events': [],
            'reviews': [],
            'newsletter_subscribers': [],
            'contact_messages': [],
            'site_settings': [],
            'homepage_banners': [],
        }

    def table(self, name):
        return FakeQuery(self, name)

    def rpc(self, name, params):
        return FakeRpc(self, name, params)
