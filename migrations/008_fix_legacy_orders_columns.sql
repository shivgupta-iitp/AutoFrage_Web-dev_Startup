-- ============================================================================
-- AUTOFRAG Migration 008: Drop legacy NOT NULL constraints on orders
-- ============================================================================
-- Pre-existing Supabase orders tables may contain legacy `total_amount` and
-- `shipping_address` columns marked NOT NULL without defaults. Make them
-- nullable with defaults and keep them synced with `grand_total` and
-- `shipping_address_snapshot` so `create_order_atomic` never fails.

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'orders' AND column_name = 'total_amount'
    ) THEN
        ALTER TABLE public.orders ALTER COLUMN total_amount DROP NOT NULL;
        ALTER TABLE public.orders ALTER COLUMN total_amount SET DEFAULT 0;
        UPDATE public.orders SET total_amount = COALESCE(grand_total, 0) WHERE total_amount IS NULL;
    END IF;

    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'orders' AND column_name = 'shipping_address'
    ) THEN
        ALTER TABLE public.orders ALTER COLUMN shipping_address DROP NOT NULL;
        ALTER TABLE public.orders ALTER COLUMN shipping_address SET DEFAULT '{}'::jsonb;
        UPDATE public.orders SET shipping_address = COALESCE(shipping_address_snapshot, '{}'::jsonb) WHERE shipping_address IS NULL;
    END IF;
END $$;

CREATE OR REPLACE FUNCTION public.sync_legacy_order_columns()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    -- Keep legacy columns populated if they exist on the table
    IF to_jsonb(NEW) ? 'total_amount' THEN
        NEW.total_amount := COALESCE(NEW.total_amount, NEW.grand_total, 0);
    END IF;
    IF to_jsonb(NEW) ? 'shipping_address' THEN
        NEW.shipping_address := COALESCE(NEW.shipping_address, NEW.shipping_address_snapshot, '{}'::jsonb);
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_orders_sync_legacy ON public.orders;
CREATE TRIGGER trg_orders_sync_legacy
BEFORE INSERT OR UPDATE ON public.orders
FOR EACH ROW EXECUTE FUNCTION public.sync_legacy_order_columns();

NOTIFY pgrst, 'reload schema';
