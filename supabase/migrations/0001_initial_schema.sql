-- ============================================================================
-- Migration 0001: Initial Schema for Meridian Consumer Intelligence Platform
-- Covers all 24 core domain tables, enums, constraints, indexes, and triggers.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
-- Enable pgvector if available in the Supabase project (used for semantic clustering in Phase 2+)
CREATE EXTENSION IF NOT EXISTS "vector";

-- ----------------------------------------------------------------------------
-- Domain Enums
-- ----------------------------------------------------------------------------
DO $$ BEGIN
  CREATE TYPE data_origin_type AS ENUM (
    'demo_seed',
    'csv_upload',
    'api_connector',
    'rss_feed',
    'manual_validation'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE verification_status_type AS ENUM (
    'demonstration',
    'unverified_signal',
    'corroborated',
    'validated_commercial'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE sentiment_type AS ENUM ('very_negative', 'negative', 'mixed', 'neutral', 'positive');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE severity_type AS ENUM ('low', 'moderate', 'high', 'critical');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE confidence_type AS ENUM ('low', 'medium', 'high');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE trend_stage_type AS ENUM (
    'newly_appearing',
    'accelerating',
    'consistent',
    'declining',
    'seasonal',
    'potentially_oversaturated'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE demand_evidence_tier AS ENUM (
    'attention',
    'interest',
    'purchase_intention',
    'verified_purchase'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE opportunity_status_type AS ENUM (
    'detected',
    'under_review',
    'validating',
    'validated',
    'deprioritized'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ----------------------------------------------------------------------------
-- Helper trigger for updated_at
-- ----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ----------------------------------------------------------------------------
-- 1. subscription_plans
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.subscription_plans (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code TEXT UNIQUE NOT NULL, -- 'starter', 'growth', 'enterprise'
  name TEXT NOT NULL,
  description TEXT NOT NULL,
  monthly_price_cents INTEGER NOT NULL CHECK (monthly_price_cents >= 0),
  max_seats INTEGER NOT NULL DEFAULT 3,
  max_monthly_observations INTEGER NOT NULL DEFAULT 10000,
  max_tracked_competitors INTEGER NOT NULL DEFAULT 5,
  features JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_active BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 2. users (App profile synced with auth.users)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.users (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email TEXT UNIQUE NOT NULL,
  full_name TEXT,
  job_title TEXT,
  avatar_url TEXT,
  onboarding_completed BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 3. organizations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.organizations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL,
  brand_website TEXT,
  primary_industry_slug TEXT,
  target_geographies TEXT[] NOT NULL DEFAULT ARRAY['Global']::TEXT[],
  target_categories TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  subscription_plan_id UUID REFERENCES public.subscription_plans(id),
  subscription_status TEXT NOT NULL DEFAULT 'trialing',
  created_by UUID REFERENCES public.users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 4. organization_memberships
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.organization_memberships (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'analyst', 'viewer')),
  invited_by UUID REFERENCES public.users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (organization_id, user_id)
);

-- ----------------------------------------------------------------------------
-- 5. user_preferences
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_preferences (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID UNIQUE NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  default_organization_id UUID REFERENCES public.organizations(id) ON DELETE SET NULL,
  theme TEXT NOT NULL DEFAULT 'system' CHECK (theme IN ('light', 'dark', 'system')),
  default_industry_slug TEXT,
  default_geography TEXT DEFAULT 'All',
  email_digest_frequency TEXT NOT NULL DEFAULT 'weekly' CHECK (email_digest_frequency IN ('daily', 'weekly', 'off')),
  show_demo_banner BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 6. industries (Extensible vertical registry)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.industries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  slug TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  description TEXT NOT NULL,
  is_primary_vertical BOOLEAN NOT NULL DEFAULT false,
  is_active BOOLEAN NOT NULL DEFAULT true,
  classification_taxonomy JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 7. product_categories
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_categories (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  industry_id UUID NOT NULL REFERENCES public.industries(id) ON DELETE CASCADE,
  slug TEXT NOT NULL,
  name TEXT NOT NULL,
  description TEXT,
  keywords TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (industry_id, slug)
);

-- ----------------------------------------------------------------------------
-- 8. data_sources
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.data_sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  source_type TEXT NOT NULL CHECK (source_type IN ('reddit_api', 'youtube_api', 'google_trends', 'public_rss', 'csv_upload', 'licensed_dataset', 'demo_seed')),
  name TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'disconnected' CHECK (status IN ('connected', 'disconnected', 'rate_limited', 'error', 'demo_only')),
  config_metadata JSONB NOT NULL DEFAULT '{}'::jsonb, -- Never stores raw secrets
  last_synced_at TIMESTAMPTZ,
  last_error TEXT,
  is_permitted BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 9. imported_datasets
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.imported_datasets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  data_source_id UUID REFERENCES public.data_sources(id) ON DELETE SET NULL,
  uploaded_by UUID REFERENCES public.users(id),
  filename TEXT NOT NULL,
  file_size_bytes BIGINT NOT NULL DEFAULT 0,
  column_mapping JSONB NOT NULL DEFAULT '{}'::jsonb,
  total_rows INTEGER NOT NULL DEFAULT 0,
  imported_rows INTEGER NOT NULL DEFAULT 0,
  duplicate_rows_skipped INTEGER NOT NULL DEFAULT 0,
  invalid_rows_skipped INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'validating', 'completed', 'failed')),
  error_summary TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 10. raw_observations (Immutable append-only ingestion ledger)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.raw_observations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  data_source_id UUID REFERENCES public.data_sources(id) ON DELETE SET NULL,
  imported_dataset_id UUID REFERENCES public.imported_datasets(id) ON DELETE SET NULL,
  external_id TEXT,
  source_name TEXT NOT NULL,
  source_url TEXT,
  author_hash TEXT, -- Anonymized hash to protect user privacy while detecting duplicate authors
  raw_title TEXT,
  raw_body TEXT NOT NULL,
  raw_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  content_hash TEXT NOT NULL,
  observed_at TIMESTAMPTZ NOT NULL,
  ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  UNIQUE (organization_id, source_name, content_hash)
);

-- ----------------------------------------------------------------------------
-- 11. normalized_observations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.normalized_observations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  raw_observation_id UUID NOT NULL REFERENCES public.raw_observations(id) ON DELETE CASCADE,
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  industry_id UUID REFERENCES public.industries(id) ON DELETE SET NULL,
  product_category_id UUID REFERENCES public.product_categories(id) ON DELETE SET NULL,
  cleaned_text TEXT NOT NULL,
  language_code TEXT NOT NULL DEFAULT 'en',
  geography TEXT NOT NULL DEFAULT 'Global',
  consumer_segment TEXT,
  sentiment sentiment_type NOT NULL DEFAULT 'neutral',
  sentiment_score NUMERIC(4,3) CHECK (sentiment_score >= -1 AND sentiment_score <= 1),
  demand_tier demand_evidence_tier NOT NULL DEFAULT 'attention',
  is_duplicate BOOLEAN NOT NULL DEFAULT false,
  canonical_observation_id UUID REFERENCES public.normalized_observations(id) ON DELETE SET NULL,
  embedding vector(1536),
  observed_at TIMESTAMPTZ NOT NULL,
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 12. problem_clusters (Semantic grouping layer)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.problem_clusters (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  industry_id UUID NOT NULL REFERENCES public.industries(id),
  product_category_id UUID REFERENCES public.product_categories(id),
  cluster_label TEXT NOT NULL,
  canonical_theme TEXT NOT NULL,
  representative_phrases TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  centroid_embedding vector(1536),
  independent_observation_count INTEGER NOT NULL DEFAULT 0,
  raw_mention_count INTEGER NOT NULL DEFAULT 0,
  cohesion_score NUMERIC(4,3),
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 13. consumer_problems
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.consumer_problems (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  industry_id UUID NOT NULL REFERENCES public.industries(id),
  product_category_id UUID REFERENCES public.product_categories(id),
  problem_cluster_id UUID REFERENCES public.problem_clusters(id) ON DELETE SET NULL,
  slug TEXT NOT NULL,
  title TEXT NOT NULL,
  explanation TEXT NOT NULL,
  independent_observation_count INTEGER NOT NULL DEFAULT 0 CHECK (independent_observation_count >= 0),
  raw_mention_count INTEGER NOT NULL DEFAULT 0 CHECK (raw_mention_count >= independent_observation_count),
  geographic_context TEXT[] NOT NULL DEFAULT ARRAY['Global']::TEXT[],
  consumer_segments TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  first_observed_at TIMESTAMPTZ NOT NULL,
  last_observed_at TIMESTAMPTZ NOT NULL,
  recent_activity_30d INTEGER NOT NULL DEFAULT 0,
  sentiment sentiment_type NOT NULL DEFAULT 'negative',
  recurrence_rate TEXT NOT NULL, -- e.g. 'Recurring weekly across 4 channels'
  severity severity_type NOT NULL DEFAULT 'moderate',
  confidence confidence_type NOT NULL DEFAULT 'medium',
  activity_series JSONB NOT NULL DEFAULT '[]'::jsonb,
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  verification_status verification_status_type NOT NULL DEFAULT 'demonstration',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_problem_demo_integrity CHECK (
    NOT (is_demo = true AND verification_status IN ('corroborated', 'validated_commercial'))
  )
);

-- ----------------------------------------------------------------------------
-- 14. trend_signals
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.trend_signals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  industry_id UUID NOT NULL REFERENCES public.industries(id),
  product_category_id UUID REFERENCES public.product_categories(id),
  title TEXT NOT NULL,
  summary TEXT NOT NULL,
  signal_category TEXT NOT NULL, -- 'material', 'ingredient', 'aesthetic', 'feature', 'alternative', 'usage'
  stage trend_stage_type NOT NULL,
  highest_evidence_tier demand_evidence_tier NOT NULL DEFAULT 'interest',
  geography TEXT NOT NULL DEFAULT 'Global',
  momentum_pct NUMERIC(6,2) NOT NULL DEFAULT 0,
  historical_series JSONB NOT NULL DEFAULT '[]'::jsonb,
  confidence confidence_type NOT NULL DEFAULT 'medium',
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  verification_status verification_status_type NOT NULL DEFAULT 'demonstration',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  first_detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_trend_demo_integrity CHECK (
    NOT (is_demo = true AND verification_status IN ('corroborated', 'validated_commercial'))
  )
);

-- ----------------------------------------------------------------------------
-- 15. competitor_profiles
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.competitor_profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  industry_id UUID NOT NULL REFERENCES public.industries(id),
  name TEXT NOT NULL,
  website_url TEXT,
  target_geography TEXT NOT NULL DEFAULT 'Global',
  price_positioning TEXT NOT NULL,
  common_strengths TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  repeated_weaknesses TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  missing_features TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  differentiation_opportunities TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 16. competitor_products
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.competitor_products (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  competitor_profile_id UUID NOT NULL REFERENCES public.competitor_profiles(id) ON DELETE CASCADE,
  product_category_id UUID REFERENCES public.product_categories(id),
  name TEXT NOT NULL,
  observed_price_band TEXT NOT NULL,
  key_features TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  documented_limitations TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  source_url TEXT,
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 17. product_opportunities
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.product_opportunities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  industry_id UUID NOT NULL REFERENCES public.industries(id),
  product_category_id UUID REFERENCES public.product_categories(id),
  primary_problem_id UUID REFERENCES public.consumer_problems(id) ON DELETE SET NULL,
  slug TEXT NOT NULL,
  title TEXT NOT NULL,
  problem_summary TEXT NOT NULL,
  target_customer TEXT NOT NULL,
  demand_evidence_summary TEXT NOT NULL,
  existing_solutions_summary TEXT NOT NULL,
  identified_market_gap TEXT NOT NULL,
  proposed_product_concept TEXT NOT NULL,
  potential_differentiators TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  possible_price_positioning TEXT NOT NULL,
  commercial_risks TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  recommended_validation_experiment TEXT NOT NULL,
  explicit_assumptions TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  geography TEXT NOT NULL DEFAULT 'Global',
  consumer_segment TEXT,
  status opportunity_status_type NOT NULL DEFAULT 'detected',
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  verification_status verification_status_type NOT NULL DEFAULT 'demonstration',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_opportunity_demo_integrity CHECK (
    NOT (is_demo = true AND verification_status IN ('corroborated', 'validated_commercial'))
  )
);

-- ----------------------------------------------------------------------------
-- 18. opportunity_scores (Explainable 7-dimension scoring history)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.opportunity_scores (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  opportunity_id UUID NOT NULL REFERENCES public.product_opportunities(id) ON DELETE CASCADE,
  problem_recurrence NUMERIC(5,2) NOT NULL CHECK (problem_recurrence BETWEEN 0 AND 100),
  evidence_quality NUMERIC(5,2) NOT NULL CHECK (evidence_quality BETWEEN 0 AND 100),
  demand_momentum NUMERIC(5,2) NOT NULL CHECK (demand_momentum BETWEEN 0 AND 100),
  competitive_whitespace NUMERIC(5,2) NOT NULL CHECK (competitive_whitespace BETWEEN 0 AND 100),
  commercial_relevance NUMERIC(5,2) NOT NULL CHECK (commercial_relevance BETWEEN 0 AND 100),
  feasibility NUMERIC(5,2) NOT NULL CHECK (feasibility BETWEEN 0 AND 100),
  data_coverage NUMERIC(5,2) NOT NULL CHECK (data_coverage BETWEEN 0 AND 100),
  weights JSONB NOT NULL DEFAULT '{
    "problem_recurrence": 0.20,
    "evidence_quality": 0.18,
    "demand_momentum": 0.16,
    "competitive_whitespace": 0.15,
    "commercial_relevance": 0.12,
    "feasibility": 0.10,
    "data_coverage": 0.09
  }'::jsonb,
  total_score NUMERIC(5,2) NOT NULL CHECK (total_score BETWEEN 0 AND 100),
  scoring_rationale JSONB NOT NULL DEFAULT '{}'::jsonb,
  scored_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 19. evidence_references (Traceable provenance ledger)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.evidence_references (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  normalized_observation_id UUID REFERENCES public.normalized_observations(id) ON DELETE SET NULL,
  problem_id UUID REFERENCES public.consumer_problems(id) ON DELETE CASCADE,
  opportunity_id UUID REFERENCES public.product_opportunities(id) ON DELETE CASCADE,
  trend_signal_id UUID REFERENCES public.trend_signals(id) ON DELETE CASCADE,
  competitor_profile_id UUID REFERENCES public.competitor_profiles(id) ON DELETE CASCADE,
  source_channel TEXT NOT NULL,
  source_label TEXT NOT NULL,
  source_url TEXT,
  excerpt TEXT NOT NULL,
  geography TEXT NOT NULL DEFAULT 'Global',
  observed_at TIMESTAMPTZ NOT NULL,
  sentiment sentiment_type NOT NULL DEFAULT 'negative',
  demand_tier demand_evidence_tier NOT NULL DEFAULT 'attention',
  is_deduplicated_canonical BOOLEAN NOT NULL DEFAULT true,
  data_origin data_origin_type NOT NULL DEFAULT 'demo_seed',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 20. research_reports
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.research_reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  created_by UUID REFERENCES public.users(id),
  report_type TEXT NOT NULL CHECK (report_type IN (
    'weekly_intelligence',
    'emerging_opportunities',
    'competitor_gap',
    'consumer_dissatisfaction',
    'fashion_intelligence',
    'beauty_intelligence',
    'product_validation'
  )),
  title TEXT NOT NULL,
  executive_summary TEXT NOT NULL,
  content_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  evidence_count INTEGER NOT NULL DEFAULT 0,
  limitations_note TEXT NOT NULL,
  pdf_storage_path TEXT,
  is_demo BOOLEAN NOT NULL DEFAULT false,
  generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 21. saved_opportunities
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.saved_opportunities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  opportunity_id UUID NOT NULL REFERENCES public.product_opportunities(id) ON DELETE CASCADE,
  notes TEXT,
  priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (organization_id, opportunity_id)
);

-- ----------------------------------------------------------------------------
-- 22. validation_experiments
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_experiments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  opportunity_id UUID NOT NULL REFERENCES public.product_opportunities(id) ON DELETE CASCADE,
  created_by UUID REFERENCES public.users(id),
  title TEXT NOT NULL,
  hypothesis TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'running', 'completed', 'paused')),
  interview_questions JSONB NOT NULL DEFAULT '[]'::jsonb,
  survey_questions JSONB NOT NULL DEFAULT '[]'::jsonb,
  landing_page_copy JSONB NOT NULL DEFAULT '{}'::jsonb,
  mvp_spec JSONB NOT NULL DEFAULT '{}'::jsonb,
  pricing_hypotheses JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 23. validation_results (Manual commercial validation outcomes)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  experiment_id UUID NOT NULL REFERENCES public.validation_experiments(id) ON DELETE CASCADE,
  recorded_by UUID REFERENCES public.users(id),
  interviews_conducted INTEGER NOT NULL DEFAULT 0 CHECK (interviews_conducted >= 0),
  positive_responses INTEGER NOT NULL DEFAULT 0 CHECK (positive_responses >= 0),
  negative_responses INTEGER NOT NULL DEFAULT 0 CHECK (negative_responses >= 0),
  waitlist_signups INTEGER NOT NULL DEFAULT 0 CHECK (waitlist_signups >= 0),
  preorders_count INTEGER NOT NULL DEFAULT 0 CHECK (preorders_count >= 0),
  pilot_customers INTEGER NOT NULL DEFAULT 0 CHECK (pilot_customers >= 0),
  wtp_evidence_notes TEXT,
  qualitative_summary TEXT,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 24. ai_research_conversations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ai_research_conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  messages JSONB NOT NULL DEFAULT '[]'::jsonb,
  cited_evidence_ids UUID[] NOT NULL DEFAULT ARRAY[]::UUID[],
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- Indexes for Analytical Queries & Multi-Tenant Performance
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_org_memberships_user ON public.organization_memberships(user_id);
CREATE INDEX IF NOT EXISTS idx_org_memberships_org ON public.organization_memberships(organization_id);
CREATE INDEX IF NOT EXISTS idx_raw_obs_org_time ON public.raw_observations(organization_id, observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_raw_obs_hash ON public.raw_observations(content_hash);
CREATE INDEX IF NOT EXISTS idx_norm_obs_industry_geo ON public.normalized_observations(industry_id, geography, observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_norm_obs_dedup ON public.normalized_observations(is_duplicate, canonical_observation_id);
CREATE INDEX IF NOT EXISTS idx_problems_industry_sev ON public.consumer_problems(industry_id, severity, last_observed_at DESC);
CREATE INDEX IF NOT EXISTS idx_problems_demo ON public.consumer_problems(is_demo, verification_status);
CREATE INDEX IF NOT EXISTS idx_trends_industry_stage ON public.trend_signals(industry_id, stage);
CREATE INDEX IF NOT EXISTS idx_opportunities_industry_status ON public.product_opportunities(industry_id, status);
CREATE INDEX IF NOT EXISTS idx_opportunity_scores_opp_time ON public.opportunity_scores(opportunity_id, scored_at DESC);
CREATE INDEX IF NOT EXISTS idx_evidence_problem ON public.evidence_references(problem_id);
CREATE INDEX IF NOT EXISTS idx_evidence_opportunity ON public.evidence_references(opportunity_id);
CREATE INDEX IF NOT EXISTS idx_evidence_competitor ON public.evidence_references(competitor_profile_id);
CREATE INDEX IF NOT EXISTS idx_saved_opp_org ON public.saved_opportunities(organization_id);
CREATE INDEX IF NOT EXISTS idx_validation_exp_org ON public.validation_experiments(organization_id, opportunity_id);

-- ----------------------------------------------------------------------------
-- Updated-At Triggers
-- ----------------------------------------------------------------------------
DO $$
DECLARE
  tbl TEXT;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'subscription_plans', 'users', 'organizations', 'organization_memberships',
    'user_preferences', 'industries', 'product_categories', 'data_sources',
    'imported_datasets', 'problem_clusters', 'consumer_problems', 'trend_signals',
    'competitor_profiles', 'competitor_products', 'product_opportunities',
    'saved_opportunities', 'validation_experiments', 'ai_research_conversations'
  ]
  LOOP
    EXECUTE format(
      'DROP TRIGGER IF EXISTS trg_set_updated_at_%I ON public.%I;
       CREATE TRIGGER trg_set_updated_at_%I
       BEFORE UPDATE ON public.%I
       FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
      tbl, tbl, tbl, tbl
    );
  END LOOP;
END $$;
