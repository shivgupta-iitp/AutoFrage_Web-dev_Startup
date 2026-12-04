-- ============================================================================
-- AUTOFRAG Migration 011: Guest Reviews & Product Archive Flag
-- ============================================================================

-- Allow guest storefront customers to submit reviews (pending moderation)
ALTER TABLE public.reviews ALTER COLUMN user_id DROP NOT NULL;
ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS reviewer_name TEXT NOT NULL DEFAULT '';
ALTER TABLE public.reviews ADD COLUMN IF NOT EXISTS reviewer_email TEXT NOT NULL DEFAULT '';

CREATE UNIQUE INDEX IF NOT EXISTS idx_reviews_product_guest_email_unique
    ON public.reviews(product_id, lower(reviewer_email))
    WHERE user_id IS NULL AND reviewer_email <> '';

-- Distinguish archived products from unpublished drafts
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS is_archived BOOLEAN NOT NULL DEFAULT FALSE;
CREATE INDEX IF NOT EXISTS idx_products_is_archived ON public.products(is_archived);
