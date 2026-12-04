-- ============================================================================
-- AUTOFRAG Migration 007: Supabase PostgREST Role Grants & Schema Reload
-- ============================================================================
-- When tables are created over a direct PostgreSQL connection, explicitly grant
-- schema/table/sequence/function privileges to Supabase API roles so PostgREST
-- requests (using service_role or publishable/anon/authenticated) succeed while
-- Row Level Security (RLS) enforces row-level access rules.

GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;

-- Service role (used strictly by the Flask backend)
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON FUNCTIONS TO service_role;

-- Public/Anon & Authenticated reads (strictly gated by RLS policies)
GRANT SELECT ON public.categories, public.collections, public.products,
    public.product_variants, public.product_images, public.fragrance_notes,
    public.product_notes, public.reviews, public.site_settings, public.homepage_banners
TO anon, authenticated;

-- Authenticated user-owned reads/writes (strictly gated by RLS auth.uid() = user_id)
GRANT SELECT, UPDATE ON public.profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.addresses, public.carts, public.cart_items,
    public.wishlists, public.wishlist_items TO authenticated;
GRANT SELECT ON public.orders, public.order_items, public.payments,
    public.shipment_events, public.coupon_redemptions TO authenticated;
GRANT INSERT ON public.reviews TO authenticated;

-- Ask PostgREST to reload its schema cache immediately
NOTIFY pgrst, 'reload schema';
