-- ============================================================================
-- AUTOFRAG Migration 009: Align orders_status_check with full lifecycle
-- ============================================================================
-- A pre-existing orders table may have an older `orders_status_check` missing
-- `confirmed` and `packed`. Replace it cleanly so COD confirmation and admin
-- fulfilment transitions succeed.

ALTER TABLE public.orders DROP CONSTRAINT IF EXISTS orders_status_check;
ALTER TABLE public.orders
ADD CONSTRAINT orders_status_check
CHECK (status IN ('pending', 'confirmed', 'packed', 'paid', 'shipped', 'delivered', 'cancelled', 'refunded'));

NOTIFY pgrst, 'reload schema';
