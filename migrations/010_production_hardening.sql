-- ============================================================================
-- AUTOFRAG Migration 010: Production Hardening (RPC Grants, Atomic Guards, Indexes)
-- ============================================================================
-- Idempotent hardening migration:
--   1. Restrict transactional RPCs strictly to service_role and harden is_admin().
--   2. Harden verify_payment_atomic (replay payload, cancelled-order guard,
--      deterministic inventory locks, valid 'order_deduct' reason, accurate status).
--   3. Harden cancel_order_atomic (deterministic inventory locks, release reserved
--      stock for pending/failed/authorized Razorpay orders, safe payment_status
--      updates, and coupon redemption restoration).
--   4. Harden create_order_atomic (atomic starts_at, expires_at, per_customer_limit).
--   5. Add missing foreign-key and lookup indexes.

-- ----------------------------------------------------------------------------
-- 1. FUNCTION HARDENING & EXECUTION GRANTS
-- ----------------------------------------------------------------------------

-- Prevent anon/authenticated users from enumerating admins via is_admin(uuid),
-- while keeping public.is_admin() (default auth.uid()) working in RLS policies.
CREATE OR REPLACE FUNCTION public.is_admin(check_user_id UUID DEFAULT auth.uid())
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT CASE
        WHEN check_user_id IS NULL THEN FALSE
        WHEN auth.role() = 'service_role'
          OR current_user IN ('postgres', 'service_role', 'supabase_admin')
          OR (auth.uid() IS NOT NULL AND check_user_id = auth.uid()) THEN
            EXISTS (
                SELECT 1
                FROM public.admin_roles ar
                WHERE ar.user_id = check_user_id
            )
        ELSE FALSE
    END;
$$;

REVOKE ALL ON FUNCTION public.is_admin(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_admin(UUID) TO anon, authenticated, service_role;

-- ----------------------------------------------------------------------------
-- 2. HARDENED create_order_atomic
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
    v_customer_redemptions INTEGER;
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

    -- Lock and validate coupon atomically (active, window, global & per-customer limits)
    IF p_coupon_id IS NOT NULL THEN
        SELECT id, max_redemptions, redemption_count, is_active, starts_at, expires_at, per_customer_limit
        INTO v_coupon
        FROM public.coupons
        WHERE id = p_coupon_id
        FOR UPDATE;

        IF NOT FOUND OR NOT v_coupon.is_active THEN
            RAISE EXCEPTION 'COUPON_INVALID';
        END IF;

        IF v_coupon.starts_at IS NOT NULL AND NOW() < v_coupon.starts_at THEN
            RAISE EXCEPTION 'COUPON_NOT_STARTED';
        END IF;

        IF v_coupon.expires_at IS NOT NULL AND NOW() > v_coupon.expires_at THEN
            RAISE EXCEPTION 'COUPON_EXPIRED';
        END IF;

        IF v_coupon.max_redemptions IS NOT NULL AND v_coupon.redemption_count >= v_coupon.max_redemptions THEN
            RAISE EXCEPTION 'COUPON_EXHAUSTED';
        END IF;

        IF v_coupon.per_customer_limit IS NOT NULL THEN
            SELECT COUNT(*)
            INTO v_customer_redemptions
            FROM public.coupon_redemptions
            WHERE coupon_id = p_coupon_id
              AND (
                  (p_user_id IS NOT NULL AND user_id = p_user_id)
                  OR (p_guest_email IS NOT NULL AND p_guest_email <> '' AND LOWER(customer_email) = LOWER(p_guest_email))
              );

            IF v_customer_redemptions >= v_coupon.per_customer_limit THEN
                RAISE EXCEPTION 'COUPON_CUSTOMER_LIMIT';
            END IF;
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

-- ----------------------------------------------------------------------------
-- 3. HARDENED verify_payment_atomic
-- ----------------------------------------------------------------------------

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
    v_replay RECORD;
    v_payment RECORD;
    v_order RECORD;
    v_item RECORD;
BEGIN
    IF EXISTS (SELECT 1 FROM public.payment_events WHERE event_id = p_event_id) THEN
        SELECT pe.payment_id, p.order_id, o.order_number, o.status, o.payment_status
        INTO v_replay
        FROM public.payment_events pe
        LEFT JOIN public.payments p ON p.id = pe.payment_id
        LEFT JOIN public.orders o ON o.id = p.order_id
        WHERE pe.event_id = p_event_id
        LIMIT 1;

        RETURN jsonb_build_object(
            'already_processed', TRUE,
            'payment_found', (v_replay.order_id IS NOT NULL),
            'order_id', v_replay.order_id,
            'order_number', v_replay.order_number,
            'status', COALESCE(v_replay.status, 'unknown'),
            'payment_status', v_replay.payment_status
        );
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

    SELECT * INTO v_order
    FROM public.orders
    WHERE id = v_payment.order_id
    FOR UPDATE;

    INSERT INTO public.payment_events (
        payment_id, event_id, event_type, razorpay_order_id, razorpay_payment_id, signature_verified, payload
    ) VALUES (
        v_payment.id, p_event_id, p_event_type, p_razorpay_order_id, p_razorpay_payment_id, p_signature_verified, p_payload
    );

    -- Guard against late payment capture on an already-cancelled order
    IF v_order.status = 'cancelled' THEN
        RETURN jsonb_build_object(
            'already_cancelled', TRUE,
            'payment_found', TRUE,
            'order_id', v_order.id,
            'order_number', v_order.order_number,
            'status', v_order.status
        );
    END IF;

    IF p_signature_verified AND v_payment.status <> 'paid' THEN
        UPDATE public.payments
        SET status = 'paid',
            razorpay_payment_id = COALESCE(p_razorpay_payment_id, razorpay_payment_id),
            verified_at = NOW()
        WHERE id = v_payment.id;

        UPDATE public.orders
        SET payment_status = 'paid',
            status = CASE WHEN status = 'pending' THEN 'confirmed' ELSE status END
        WHERE id = v_payment.order_id
        RETURNING * INTO v_order;

        -- Commit reserved inventory into actual stock deduction in deterministic variant order
        FOR v_item IN
            SELECT oi.variant_id, oi.quantity
            FROM public.order_items oi
            JOIN public.inventory inv ON inv.variant_id = oi.variant_id
            WHERE oi.order_id = v_payment.order_id
              AND oi.variant_id IS NOT NULL
            ORDER BY oi.variant_id
            FOR UPDATE OF inv
        LOOP
            UPDATE public.inventory
            SET stock_quantity = GREATEST(0, stock_quantity - v_item.quantity),
                reserved_quantity = GREATEST(0, reserved_quantity - v_item.quantity)
            WHERE variant_id = v_item.variant_id;

            INSERT INTO public.inventory_movements (
                variant_id, delta, reason, reference_type, reference_id, note
            ) VALUES (
                v_item.variant_id, 0, 'order_deduct', 'order', v_payment.order_id::TEXT, 'Payment verified via Razorpay'
            );
        END LOOP;

        INSERT INTO public.shipment_events (order_id, status, note)
        VALUES (v_payment.order_id, 'confirmed', 'Payment verified and order confirmed');
    END IF;

    RETURN jsonb_build_object(
        'already_processed', FALSE,
        'payment_found', TRUE,
        'order_id', v_order.id,
        'order_number', v_order.order_number,
        'status', v_order.payment_status,
        'order_status', v_order.status,
        'payment_status', v_order.payment_status
    );
END;
$$;

-- ----------------------------------------------------------------------------
-- 4. HARDENED cancel_order_atomic
-- ----------------------------------------------------------------------------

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
    v_redemption RECORD;
    v_new_payment_status TEXT;
BEGIN
    SELECT * INTO v_order FROM public.orders WHERE id = p_order_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'ORDER_NOT_FOUND';
    END IF;

    IF v_order.status IN ('cancelled', 'delivered', 'refunded') THEN
        RAISE EXCEPTION 'ORDER_NOT_CANCELLABLE:%', v_order.status;
    END IF;

    -- Lock inventory rows in deterministic variant order before mutating stock
    FOR v_item IN
        SELECT oi.variant_id, oi.quantity
        FROM public.order_items oi
        JOIN public.inventory inv ON inv.variant_id = oi.variant_id
        WHERE oi.order_id = p_order_id
          AND oi.variant_id IS NOT NULL
        ORDER BY oi.variant_id
        FOR UPDATE OF inv
    LOOP
        IF v_order.payment_method = 'razorpay'
           AND v_order.payment_status IN ('pending', 'failed', 'authorized') THEN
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

    -- Restore coupon redemption if one exists for this order
    FOR v_redemption IN
        SELECT id, coupon_id
        FROM public.coupon_redemptions
        WHERE order_id = p_order_id
        FOR UPDATE
    LOOP
        DELETE FROM public.coupon_redemptions WHERE id = v_redemption.id;

        UPDATE public.coupons
        SET redemption_count = GREATEST(redemption_count - 1, 0)
        WHERE id = v_redemption.coupon_id;
    END LOOP;

    -- Keep payment_status within orders_payment_status_check
    v_new_payment_status := CASE
        WHEN v_order.payment_status IN ('pending', 'authorized') THEN 'failed'
        ELSE v_order.payment_status
    END;

    UPDATE public.orders
    SET status = 'cancelled',
        payment_status = v_new_payment_status
    WHERE id = p_order_id;

    UPDATE public.payments
    SET status = 'failed',
        failure_reason = COALESCE(failure_reason, p_note)
    WHERE order_id = p_order_id
      AND status IN ('created', 'attempted');

    INSERT INTO public.shipment_events (order_id, status, note, actor_user_id)
    VALUES (p_order_id, 'cancelled', p_note, p_actor_user_id);

    RETURN jsonb_build_object(
        'order_id', p_order_id,
        'status', 'cancelled',
        'payment_status', v_new_payment_status
    );
END;
$$;

-- Restrict transactional RPC execution strictly to service_role
REVOKE EXECUTE ON FUNCTION public.create_order_atomic(
    TEXT, UUID, TEXT, TEXT, TEXT, TEXT, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC,
    UUID, TEXT, JSONB, TEXT, TEXT, JSONB, UUID
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.create_order_atomic(
    TEXT, UUID, TEXT, TEXT, TEXT, TEXT, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC,
    UUID, TEXT, JSONB, TEXT, TEXT, JSONB, UUID
) TO service_role;

REVOKE EXECUTE ON FUNCTION public.verify_payment_atomic(
    TEXT, TEXT, TEXT, TEXT, BOOLEAN, JSONB
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.verify_payment_atomic(
    TEXT, TEXT, TEXT, TEXT, BOOLEAN, JSONB
) TO service_role;

REVOKE EXECUTE ON FUNCTION public.cancel_order_atomic(
    UUID, UUID, TEXT
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.cancel_order_atomic(
    UUID, UUID, TEXT
) TO service_role;

-- ----------------------------------------------------------------------------
-- 5. MISSING INDEXES FOR FOREIGN KEYS & LOOKUPS
-- ----------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_coupon_redemptions_customer_email ON public.coupon_redemptions(customer_email);
CREATE INDEX IF NOT EXISTS idx_coupon_redemptions_order ON public.coupon_redemptions(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON public.order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_order_items_variant ON public.order_items(variant_id);
CREATE INDEX IF NOT EXISTS idx_orders_coupon ON public.orders(coupon_id);
CREATE INDEX IF NOT EXISTS idx_payment_events_razorpay_order ON public.payment_events(razorpay_order_id);
CREATE INDEX IF NOT EXISTS idx_cart_items_variant ON public.cart_items(variant_id);
CREATE INDEX IF NOT EXISTS idx_inv_movements_reference ON public.inventory_movements(reference_type, reference_id);

NOTIFY pgrst, 'reload schema';
