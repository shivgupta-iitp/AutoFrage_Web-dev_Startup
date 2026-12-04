-- ============================================================================
-- AUTOFRAG Migration 006: Transactional RPCs, RLS Policies & Storage Policies
-- ============================================================================

-- ----------------------------------------------------------------------------
-- A. ATOMIC ORDER CREATION, INVENTORY RESERVATION & PAYMENT RECONCILIATION
-- ----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.create_order_atomic(
    p_order_number TEXT,
    p_user_id UUID,
    p_guest_email TEXT,
    p_customer_name TEXT,
    p_customer_phone TEXT,
    p_payment_method TEXT,
    p_subtotal NUMERIC,
    p_discount_total NUMERIC,
    p_shipping_fee NUMERIC,
    p_tax_total NUMERIC,
    p_grand_total NUMERIC,
    p_coupon_id UUID,
    p_coupon_code TEXT,
    p_shipping_address JSONB,
    p_order_notes TEXT,
    p_idempotency_key TEXT,
    p_items JSONB,
    p_cart_id UUID DEFAULT NULL
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_existing_order RECORD;
    v_order_id UUID;
    v_item JSONB;
    v_variant_id UUID;
    v_qty INTEGER;
    v_inv RECORD;
    v_coupon RECORD;
    v_order_status TEXT;
    v_payment_status TEXT;
BEGIN
    -- Idempotency check
    IF p_idempotency_key IS NOT NULL AND p_idempotency_key <> '' THEN
        SELECT id, order_number, status, payment_status, grand_total
        INTO v_existing_order
        FROM public.orders
        WHERE idempotency_key = p_idempotency_key;

        IF FOUND THEN
            RETURN jsonb_build_object(
                'order_id', v_existing_order.id,
                'order_number', v_existing_order.order_number,
                'status', v_existing_order.status,
                'payment_status', v_existing_order.payment_status,
                'grand_total', v_existing_order.grand_total,
                'idempotent_replay', TRUE
            );
        END IF;
    END IF;

    -- Lock and validate inventory for every item in deterministic variant order
    FOR v_item IN
        SELECT value FROM jsonb_array_elements(p_items) ORDER BY value ->> 'variant_id'
    LOOP
        v_variant_id := (v_item ->> 'variant_id')::UUID;
        v_qty := (v_item ->> 'quantity')::INTEGER;

        IF v_qty IS NULL OR v_qty <= 0 THEN
            RAISE EXCEPTION 'Invalid item quantity for variant %', v_variant_id;
        END IF;

        SELECT stock_quantity, reserved_quantity
        INTO v_inv
        FROM public.inventory
        WHERE variant_id = v_variant_id
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Inventory record missing for variant %', v_variant_id;
        END IF;

        IF (v_inv.stock_quantity - v_inv.reserved_quantity) < v_qty THEN
            RAISE EXCEPTION 'INSUFFICIENT_STOCK:%', (v_item ->> 'product_name');
        END IF;
    END LOOP;

    -- Lock and increment coupon redemption if coupon applied
    IF p_coupon_id IS NOT NULL THEN
        SELECT id, max_redemptions, redemption_count, is_active
        INTO v_coupon
        FROM public.coupons
        WHERE id = p_coupon_id
        FOR UPDATE;

        IF NOT FOUND OR NOT v_coupon.is_active THEN
            RAISE EXCEPTION 'COUPON_INVALID';
        END IF;

        IF v_coupon.max_redemptions IS NOT NULL AND v_coupon.redemption_count >= v_coupon.max_redemptions THEN
            RAISE EXCEPTION 'COUPON_EXHAUSTED';
        END IF;

        UPDATE public.coupons
        SET redemption_count = redemption_count + 1
        WHERE id = p_coupon_id;
    END IF;

    IF p_payment_method = 'cod' THEN
        v_order_status := 'confirmed';
        v_payment_status := 'cod_pending';
    ELSE
        v_order_status := 'pending';
        v_payment_status := 'pending';
    END IF;

    INSERT INTO public.orders (
        order_number, user_id, guest_email, customer_name, customer_phone,
        status, payment_method, payment_status,
        subtotal, discount_total, shipping_fee, tax_total, grand_total,
        coupon_id, coupon_code, shipping_address_snapshot, order_notes, idempotency_key
    ) VALUES (
        p_order_number, p_user_id, LOWER(p_guest_email), p_customer_name, p_customer_phone,
        v_order_status, p_payment_method, v_payment_status,
        p_subtotal, p_discount_total, p_shipping_fee, p_tax_total, p_grand_total,
        p_coupon_id, p_coupon_code, p_shipping_address, COALESCE(p_order_notes, ''), p_idempotency_key
    )
    RETURNING id INTO v_order_id;

    -- Insert immutable order items and reserve/deduct stock
    FOR v_item IN SELECT value FROM jsonb_array_elements(p_items)
    LOOP
        v_variant_id := (v_item ->> 'variant_id')::UUID;
        v_qty := (v_item ->> 'quantity')::INTEGER;

        INSERT INTO public.order_items (
            order_id, product_id, variant_id,
            product_name, product_slug, sku, size_label,
            unit_price, quantity, line_total, image_url
        ) VALUES (
            v_order_id,
            NULLIF(v_item ->> 'product_id', '')::UUID,
            v_variant_id,
            v_item ->> 'product_name',
            COALESCE(v_item ->> 'product_slug', ''),
            v_item ->> 'sku',
            v_item ->> 'size_label',
            (v_item ->> 'unit_price')::NUMERIC,
            v_qty,
            (v_item ->> 'line_total')::NUMERIC,
            v_item ->> 'image_url'
        );

        IF p_payment_method = 'cod' THEN
            UPDATE public.inventory
            SET stock_quantity = stock_quantity - v_qty
            WHERE variant_id = v_variant_id;

            INSERT INTO public.inventory_movements (
                variant_id, delta, reason, reference_type, reference_id, actor_user_id, note
            ) VALUES (
                v_variant_id, -v_qty, 'order_deduct', 'order', v_order_id::TEXT, p_user_id, 'COD order confirmed'
            );
        ELSE
            UPDATE public.inventory
            SET reserved_quantity = reserved_quantity + v_qty
            WHERE variant_id = v_variant_id;

            INSERT INTO public.inventory_movements (
                variant_id, delta, reason, reference_type, reference_id, actor_user_id, note
            ) VALUES (
                v_variant_id, -v_qty, 'order_reserve', 'order', v_order_id::TEXT, p_user_id, 'Reserved pending online payment'
            );
        END IF;
    END LOOP;

    IF p_coupon_id IS NOT NULL THEN
        INSERT INTO public.coupon_redemptions (coupon_id, order_id, user_id, customer_email, discount_applied)
        VALUES (p_coupon_id, v_order_id, p_user_id, LOWER(p_guest_email), p_discount_total);
    END IF;

    INSERT INTO public.shipment_events (order_id, status, note, actor_user_id)
    VALUES (
        v_order_id,
        v_order_status,
        CASE WHEN p_payment_method = 'cod' THEN 'COD order placed and confirmed' ELSE 'Order created, awaiting payment confirmation' END,
        p_user_id
    );

    IF p_payment_method = 'cod' THEN
        INSERT INTO public.payments (order_id, gateway, amount, currency, status)
        VALUES (v_order_id, 'cod', p_grand_total, 'INR', 'cod_pending');

        IF p_cart_id IS NOT NULL THEN
            DELETE FROM public.cart_items WHERE cart_id = p_cart_id;
            UPDATE public.carts SET applied_coupon_code = NULL WHERE id = p_cart_id;
        END IF;
    END IF;

    RETURN jsonb_build_object(
        'order_id', v_order_id,
        'order_number', p_order_number,
        'status', v_order_status,
        'payment_status', v_payment_status,
        'grand_total', p_grand_total,
        'idempotent_replay', FALSE
    );
END;
$$;

-- Idempotent payment capture/verification RPC
CREATE OR REPLACE FUNCTION public.verify_payment_atomic(
    p_event_id TEXT,
    p_event_type TEXT,
    p_razorpay_order_id TEXT,
    p_razorpay_payment_id TEXT,
    p_signature_verified BOOLEAN,
    p_payload JSONB DEFAULT '{}'::jsonb
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_payment RECORD;
    v_item RECORD;
BEGIN
    IF EXISTS (SELECT 1 FROM public.payment_events WHERE event_id = p_event_id) THEN
        RETURN jsonb_build_object('already_processed', TRUE);
    END IF;

    SELECT * INTO v_payment
    FROM public.payments
    WHERE razorpay_order_id = p_razorpay_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        INSERT INTO public.payment_events (
            payment_id, event_id, event_type, razorpay_order_id, razorpay_payment_id, signature_verified, payload
        ) VALUES (
            NULL, p_event_id, p_event_type, p_razorpay_order_id, p_razorpay_payment_id, p_signature_verified, p_payload
        );
        RETURN jsonb_build_object('already_processed', FALSE, 'payment_found', FALSE);
    END IF;

    INSERT INTO public.payment_events (
        payment_id, event_id, event_type, razorpay_order_id, razorpay_payment_id, signature_verified, payload
    ) VALUES (
        v_payment.id, p_event_id, p_event_type, p_razorpay_order_id, p_razorpay_payment_id, p_signature_verified, p_payload
    );

    IF p_signature_verified AND v_payment.status <> 'paid' THEN
        UPDATE public.payments
        SET status = 'paid',
            razorpay_payment_id = COALESCE(p_razorpay_payment_id, razorpay_payment_id),
            verified_at = NOW()
        WHERE id = v_payment.id;

        UPDATE public.orders
        SET payment_status = 'paid',
            status = CASE WHEN status = 'pending' THEN 'confirmed' ELSE status END
        WHERE id = v_payment.order_id;

        -- Commit reserved inventory into actual stock deduction
        FOR v_item IN
            SELECT variant_id, quantity FROM public.order_items WHERE order_id = v_payment.order_id AND variant_id IS NOT NULL
        LOOP
            UPDATE public.inventory
            SET stock_quantity = GREATEST(0, stock_quantity - v_item.quantity),
                reserved_quantity = GREATEST(0, reserved_quantity - v_item.quantity)
            WHERE variant_id = v_item.variant_id;

            INSERT INTO public.inventory_movements (
                variant_id, delta, reason, reference_type, reference_id, note
            ) VALUES (
                v_item.variant_id, 0, 'order_commit', 'order', v_payment.order_id::TEXT, 'Payment verified via Razorpay'
            );
        END LOOP;

        INSERT INTO public.shipment_events (order_id, status, note)
        VALUES (v_payment.order_id, 'confirmed', 'Payment verified and order confirmed');
    END IF;

    RETURN jsonb_build_object(
        'already_processed', FALSE,
        'payment_found', TRUE,
        'order_id', v_payment.order_id,
        'status', 'paid'
    );
END;
$$;

-- Cancel order and restore stock atomically
CREATE OR REPLACE FUNCTION public.cancel_order_atomic(
    p_order_id UUID,
    p_actor_user_id UUID DEFAULT NULL,
    p_note TEXT DEFAULT 'Order cancelled'
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_order RECORD;
    v_item RECORD;
BEGIN
    SELECT * INTO v_order FROM public.orders WHERE id = p_order_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'ORDER_NOT_FOUND';
    END IF;

    IF v_order.status IN ('cancelled', 'delivered', 'refunded') THEN
        RAISE EXCEPTION 'ORDER_NOT_CANCELLABLE:%', v_order.status;
    END IF;

    FOR v_item IN
        SELECT variant_id, quantity FROM public.order_items WHERE order_id = p_order_id AND variant_id IS NOT NULL
    LOOP
        IF v_order.payment_status = 'pending' AND v_order.payment_method = 'razorpay' THEN
            UPDATE public.inventory
            SET reserved_quantity = GREATEST(0, reserved_quantity - v_item.quantity)
            WHERE variant_id = v_item.variant_id;

            INSERT INTO public.inventory_movements (
                variant_id, delta, reason, reference_type, reference_id, actor_user_id, note
            ) VALUES (
                v_item.variant_id, v_item.quantity, 'order_release', 'order', p_order_id::TEXT, p_actor_user_id, p_note
            );
        ELSE
            UPDATE public.inventory
            SET stock_quantity = stock_quantity + v_item.quantity
            WHERE variant_id = v_item.variant_id;

            INSERT INTO public.inventory_movements (
                variant_id, delta, reason, reference_type, reference_id, actor_user_id, note
            ) VALUES (
                v_item.variant_id, v_item.quantity, 'order_cancel', 'order', p_order_id::TEXT, p_actor_user_id, p_note
            );
        END IF;
    END LOOP;

    UPDATE public.orders SET status = 'cancelled' WHERE id = p_order_id;
    INSERT INTO public.shipment_events (order_id, status, note, actor_user_id)
    VALUES (p_order_id, 'cancelled', p_note, p_actor_user_id);

    RETURN jsonb_build_object('order_id', p_order_id, 'status', 'cancelled');
END;
$$;

-- ----------------------------------------------------------------------------
-- B. ROW LEVEL SECURITY (RLS) ON ALL 29 TABLES
-- ----------------------------------------------------------------------------

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.addresses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.collections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_variants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.fragrance_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inventory_movements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cart_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.wishlists ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.wishlist_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.coupons ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.coupon_redemptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payment_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shipment_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.newsletter_subscribers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contact_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.site_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.homepage_banners ENABLE ROW LEVEL SECURITY;

-- Public catalogue read policies
DROP POLICY IF EXISTS "Public read active categories" ON public.categories;
CREATE POLICY "Public read active categories" ON public.categories FOR SELECT USING (is_active = TRUE OR public.is_admin());
DROP POLICY IF EXISTS "Public read active collections" ON public.collections;
CREATE POLICY "Public read active collections" ON public.collections FOR SELECT USING (is_active = TRUE OR public.is_admin());
DROP POLICY IF EXISTS "Public read published products" ON public.products;
CREATE POLICY "Public read published products" ON public.products FOR SELECT USING (is_published = TRUE OR public.is_admin());
DROP POLICY IF EXISTS "Public read active variants of published products" ON public.product_variants;
CREATE POLICY "Public read active variants of published products" ON public.product_variants FOR SELECT
    USING (
        (is_active = TRUE AND EXISTS (SELECT 1 FROM public.products p WHERE p.id = product_id AND p.is_published = TRUE))
        OR public.is_admin()
    );
DROP POLICY IF EXISTS "Public read images of published products" ON public.product_images;
CREATE POLICY "Public read images of published products" ON public.product_images FOR SELECT
    USING (
        EXISTS (SELECT 1 FROM public.products p WHERE p.id = product_id AND p.is_published = TRUE)
        OR public.is_admin()
    );
DROP POLICY IF EXISTS "Public read fragrance notes" ON public.fragrance_notes;
CREATE POLICY "Public read fragrance notes" ON public.fragrance_notes FOR SELECT USING (TRUE);
DROP POLICY IF EXISTS "Public read product notes" ON public.product_notes;
CREATE POLICY "Public read product notes" ON public.product_notes FOR SELECT
    USING (
        EXISTS (SELECT 1 FROM public.products p WHERE p.id = product_id AND p.is_published = TRUE)
        OR public.is_admin()
    );
DROP POLICY IF EXISTS "Public read approved reviews" ON public.reviews;
CREATE POLICY "Public read approved reviews" ON public.reviews FOR SELECT
    USING (status = 'approved' OR auth.uid() = user_id OR public.is_admin());
DROP POLICY IF EXISTS "Public read public site settings" ON public.site_settings;
CREATE POLICY "Public read public site settings" ON public.site_settings FOR SELECT
    USING (is_public = TRUE OR public.is_admin());
DROP POLICY IF EXISTS "Public read active banners" ON public.homepage_banners;
CREATE POLICY "Public read active banners" ON public.homepage_banners FOR SELECT
    USING (is_active = TRUE OR public.is_admin());

-- Customer-scoped policies (strictly auth.uid() = user_id)
DROP POLICY IF EXISTS "Users read own profile" ON public.profiles;
CREATE POLICY "Users read own profile" ON public.profiles FOR SELECT USING (auth.uid() = id OR public.is_admin());
DROP POLICY IF EXISTS "Users update own profile" ON public.profiles;
CREATE POLICY "Users update own profile" ON public.profiles FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

DROP POLICY IF EXISTS "Users manage own addresses" ON public.addresses;
CREATE POLICY "Users manage own addresses" ON public.addresses FOR ALL
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Users manage own carts" ON public.carts;
CREATE POLICY "Users manage own carts" ON public.carts FOR ALL
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Users manage own cart items" ON public.cart_items;
CREATE POLICY "Users manage own cart items" ON public.cart_items FOR ALL
    USING (EXISTS (SELECT 1 FROM public.carts c WHERE c.id = cart_id AND c.user_id = auth.uid()) OR public.is_admin())
    WITH CHECK (EXISTS (SELECT 1 FROM public.carts c WHERE c.id = cart_id AND c.user_id = auth.uid()) OR public.is_admin());

DROP POLICY IF EXISTS "Users manage own wishlist" ON public.wishlists;
CREATE POLICY "Users manage own wishlist" ON public.wishlists FOR ALL
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Users manage own wishlist items" ON public.wishlist_items;
CREATE POLICY "Users manage own wishlist items" ON public.wishlist_items FOR ALL
    USING (EXISTS (SELECT 1 FROM public.wishlists w WHERE w.id = wishlist_id AND w.user_id = auth.uid()) OR public.is_admin())
    WITH CHECK (EXISTS (SELECT 1 FROM public.wishlists w WHERE w.id = wishlist_id AND w.user_id = auth.uid()) OR public.is_admin());

-- Customers can read their own orders, items, payments, and shipment events, but NEVER mutate totals/statuses
DROP POLICY IF EXISTS "Users read own orders" ON public.orders;
CREATE POLICY "Users read own orders" ON public.orders FOR SELECT USING (auth.uid() = user_id OR public.is_admin());
DROP POLICY IF EXISTS "Users read own order items" ON public.order_items;
CREATE POLICY "Users read own order items" ON public.order_items FOR SELECT
    USING (EXISTS (SELECT 1 FROM public.orders o WHERE o.id = order_id AND o.user_id = auth.uid()) OR public.is_admin());
DROP POLICY IF EXISTS "Users read own payments" ON public.payments;
CREATE POLICY "Users read own payments" ON public.payments FOR SELECT
    USING (EXISTS (SELECT 1 FROM public.orders o WHERE o.id = order_id AND o.user_id = auth.uid()) OR public.is_admin());
DROP POLICY IF EXISTS "Users read own shipment events" ON public.shipment_events;
CREATE POLICY "Users read own shipment events" ON public.shipment_events FOR SELECT
    USING (EXISTS (SELECT 1 FROM public.orders o WHERE o.id = order_id AND o.user_id = auth.uid()) OR public.is_admin());

DROP POLICY IF EXISTS "Users create own reviews" ON public.reviews;
CREATE POLICY "Users create own reviews" ON public.reviews FOR INSERT
    WITH CHECK (auth.uid() = user_id);

-- Admin-only tables & write policies
DROP POLICY IF EXISTS "Admins read admin roles" ON public.admin_roles;
CREATE POLICY "Admins read admin roles" ON public.admin_roles FOR SELECT USING (public.is_admin());
DROP POLICY IF EXISTS "Admins read audit logs" ON public.audit_logs;
CREATE POLICY "Admins read audit logs" ON public.audit_logs FOR SELECT USING (public.is_admin());
DROP POLICY IF EXISTS "Admins manage inventory" ON public.inventory;
CREATE POLICY "Admins manage inventory" ON public.inventory FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());
DROP POLICY IF EXISTS "Admins read inventory movements" ON public.inventory_movements;
CREATE POLICY "Admins read inventory movements" ON public.inventory_movements FOR SELECT USING (public.is_admin());
DROP POLICY IF EXISTS "Admins manage coupons" ON public.coupons;
CREATE POLICY "Admins manage coupons" ON public.coupons FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());
DROP POLICY IF EXISTS "Admins read coupon redemptions" ON public.coupon_redemptions;
CREATE POLICY "Admins read coupon redemptions" ON public.coupon_redemptions FOR SELECT USING (auth.uid() = user_id OR public.is_admin());
DROP POLICY IF EXISTS "Admins read payment events" ON public.payment_events;
CREATE POLICY "Admins read payment events" ON public.payment_events FOR SELECT USING (public.is_admin());
DROP POLICY IF EXISTS "Admins manage newsletter subscribers" ON public.newsletter_subscribers;
CREATE POLICY "Admins manage newsletter subscribers" ON public.newsletter_subscribers FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());
DROP POLICY IF EXISTS "Admins manage contact messages" ON public.contact_messages;
CREATE POLICY "Admins manage contact messages" ON public.contact_messages FOR ALL USING (public.is_admin()) WITH CHECK (public.is_admin());

-- ----------------------------------------------------------------------------
-- C. SUPABASE STORAGE BUCKETS & POLICIES
-- ----------------------------------------------------------------------------

INSERT INTO storage.buckets (id, name, public)
VALUES
    ('product-images', 'product-images', TRUE),
    ('brand-assets', 'brand-assets', TRUE)
ON CONFLICT (id) DO NOTHING;

DROP POLICY IF EXISTS "Public read product images" ON storage.objects;
CREATE POLICY "Public read product images"
ON storage.objects FOR SELECT
USING (bucket_id IN ('product-images', 'brand-assets'));

DROP POLICY IF EXISTS "Admin upload product images" ON storage.objects;
CREATE POLICY "Admin upload product images"
ON storage.objects FOR INSERT
WITH CHECK (bucket_id IN ('product-images', 'brand-assets') AND public.is_admin());

DROP POLICY IF EXISTS "Admin update product images" ON storage.objects;
CREATE POLICY "Admin update product images"
ON storage.objects FOR UPDATE
USING (bucket_id IN ('product-images', 'brand-assets') AND public.is_admin());

DROP POLICY IF EXISTS "Admin delete product images" ON storage.objects;
CREATE POLICY "Admin delete product images"
ON storage.objects FOR DELETE
USING (bucket_id IN ('product-images', 'brand-assets') AND public.is_admin());
