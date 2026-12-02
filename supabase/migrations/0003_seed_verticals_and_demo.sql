-- ============================================================================
-- Migration 0003: Initial Verticals, Subscription Plans & Labeled Demo Seed
-- IMPORTANT: All sample market observations and opportunities seeded here have
-- is_demo = true, data_origin = 'demo_seed', verification_status = 'demonstration'.
-- ============================================================================

-- Subscription Plans
INSERT INTO public.subscription_plans (code, name, description, monthly_price_cents, max_seats, max_monthly_observations, max_tracked_competitors, features)
VALUES
  ('starter', 'Founder / Indie Brand', 'For independent D2C founders validating their next hero SKU.', 0, 2, 5000, 3, '["Fashion & Beauty demo intelligence", "CSV upload up to 5k rows/mo", "Explainable Opportunity Radar", "Validation Lab templates"]'::jsonb),
  ('growth', 'Product Team', 'For scaling D2C brands and product development teams.', 14900, 8, 50000, 15, '["All Starter features", "Reddit + YouTube + RSS connectors", "Semantic problem clustering", "Grounded AI Research Assistant", "PDF Intelligence Reports"]'::jsonb),
  ('enterprise', 'Research & Multi-Brand', 'For retail groups, agencies, and multi-vertical consumer research teams.', 49900, 30, 500000, 100, '["Custom vertical taxonomies", "Dedicated workspace & SSO", "Custom connector pipelines", "Audit logs & API access"]'::jsonb)
ON CONFLICT (code) DO NOTHING;

-- Primary & Extensible Industries
INSERT INTO public.industries (slug, name, description, is_primary_vertical, is_active, classification_taxonomy)
VALUES
  (
    'fashion-streetwear',
    'Fashion & Streetwear',
    'Apparel, denim, essentials, outerwear, footwear, and independent streetwear.',
    true,
    true,
    '{"problem_axes": ["sizing_fit", "fabric_durability", "climate_comfort", "price_to_quality", "body_proportion_gaps", "dye_wash_longevity"]}'::jsonb
  ),
  (
    'beauty-skincare',
    'Beauty & Skincare',
    'Skincare formulations, sunscreens, cleansers, moisturizers, haircare, and clean cosmetics.',
    true,
    true,
    '{"problem_axes": ["skin_irritation", "texture_finish", "ingredient_transparency", "packaging_dispensing", "shade_undertone_match", "climate_performance"]}'::jsonb
  ),
  (
    'lifestyle-consumer',
    'Lifestyle & Consumer Products',
    'Everyday carry, homeware, drinkware, ergonomic accessories, and durable daily goods.',
    false,
    true,
    '{"problem_axes": ["build_durability", "over_complication", "accessibility", "repairability", "value_mismatch"]}'::jsonb
  )
ON CONFLICT (slug) DO NOTHING;

-- Product Categories
INSERT INTO public.product_categories (industry_id, slug, name, description, keywords)
SELECT id, 'denim-bottoms', 'Denim & Bottoms', 'Jeans, wide-leg trousers, cargos, and tailored bottoms.', ARRAY['jeans', 'trousers', 'waist gap', 'inseam', 'petite', 'tall']
FROM public.industries WHERE slug = 'fashion-streetwear'
ON CONFLICT (industry_id, slug) DO NOTHING;

INSERT INTO public.product_categories (industry_id, slug, name, description, keywords)
SELECT id, 'heavyweight-essentials', 'Heavyweight Essentials & Tees', 'Everyday T-shirts, hoodies, and structured basics.', ARRAY['tee', 't-shirt', 'gsm', 'collar bacon', 'shrinkage', 'pilling']
FROM public.industries WHERE slug = 'fashion-streetwear'
ON CONFLICT (industry_id, slug) DO NOTHING;

INSERT INTO public.product_categories (industry_id, slug, name, description, keywords)
SELECT id, 'climate-adaptable-apparel', 'Humid-Climate & Breathable Apparel', 'Workwear and streetwear engineered for tropical and humid summers.', ARRAY['linen', 'breathable', 'sweat', 'humidity', 'transparent', 'sheer']
FROM public.industries WHERE slug = 'fashion-streetwear'
ON CONFLICT (industry_id, slug) DO NOTHING;

INSERT INTO public.product_categories (industry_id, slug, name, description, keywords)
SELECT id, 'sunscreens-spf', 'Sunscreens & Daily SPF', 'Mineral and hybrid UV protection for diverse skin tones and humid climates.', ARRAY['white cast', 'pilling', 'greasy', 'eye sting', 'spf', 'sweatproof']
FROM public.industries WHERE slug = 'beauty-skincare'
ON CONFLICT (industry_id, slug) DO NOTHING;

INSERT INTO public.product_categories (industry_id, slug, name, description, keywords)
SELECT id, 'barrier-moisturizers', 'Barrier-Repair Moisturizers', 'Non-comedogenic hydration and ceramide creams for sensitive or acne-prone skin.', ARRAY['ceramide', 'heavy', 'sticky', 'fungal acne', 'fragrance', 'stinging']
FROM public.industries WHERE slug = 'beauty-skincare'
ON CONFLICT (industry_id, slug) DO NOTHING;

INSERT INTO public.product_categories (industry_id, slug, name, description, keywords)
SELECT id, 'active-serums-packaging', 'Active Serums & Dispensing', 'Vitamin C, retinoids, and niacinamide packaging stability and oxidation.', ARRAY['oxidized', 'dropper', 'airless pump', 'leaking', 'vitamin c', 'orange']
FROM public.industries WHERE slug = 'beauty-skincare'
ON CONFLICT (industry_id, slug) DO NOTHING;
