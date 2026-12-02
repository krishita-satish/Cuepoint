-- ============================================================================
-- Migration 0005: Cuepoint Phase 3 Intelligence Engine, Grounded RAG,
-- Forecasting Ledger, Competitor Gap Analysis & Evidence-Backed Reports.
-- Additive, non-breaking migration preserving all Phase 1 (24) & Phase 2 (6) tables.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ----------------------------------------------------------------------------
-- Phase 3 Domain Enums
-- ----------------------------------------------------------------------------
DO $$ BEGIN
  CREATE TYPE demand_stage_v3 AS ENUM (
    'EMERGING',
    'ACCELERATING',
    'MAINSTREAM',
    'SATURATING',
    'DECLINING',
    'INSUFFICIENT_DATA'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE classification_review_status AS ENUM (
    'pending_review',
    'accepted',
    'edited',
    'rejected',
    'merged',
    'split',
    'insufficient_evidence'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE market_gap_label AS ENUM (
    'POTENTIAL_GAP',
    'PARTIALLY_ADDRESSED',
    'APPARENTLY_ADDRESSED',
    'INSUFFICIENT_COMPETITOR_EVIDENCE'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE forecast_eval_status AS ENUM (
    'NOT_EVALUATED',
    'PENDING_OUTCOME',
    'EVALUATED',
    'INSUFFICIENT_OUTCOME_DATA'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ----------------------------------------------------------------------------
-- 1. Multi-model safe pgvector storage (prevents mixing incompatible dimensions)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.observation_embedding_vectors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  observation_id UUID NOT NULL REFERENCES public.observations(id) ON DELETE CASCADE,
  provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  dimensions INTEGER NOT NULL CHECK (dimensions > 0 AND dimensions <= 4096),
  embedding vector NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (observation_id, model_name, model_version),
  CONSTRAINT chk_embedding_dim_match CHECK (vector_dims(embedding) = dimensions)
);

-- ----------------------------------------------------------------------------
-- 2. Consumer Problem Classifications & Human Review History (Section 5)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.problem_classifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  cluster_id UUID REFERENCES public.problem_clusters(id) ON DELETE SET NULL,
  classification_label TEXT NOT NULL,
  industry_category TEXT NOT NULL,
  product_category TEXT NOT NULL,
  consumer_problem TEXT NOT NULL,
  consumer_need TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('low', 'moderate', 'high', 'critical')),
  frequency_count INTEGER NOT NULL DEFAULT 0 CHECK (frequency_count >= 0),
  recurrence_summary TEXT NOT NULL,
  emotional_intensity TEXT NOT NULL CHECK (emotional_intensity IN ('low', 'moderate', 'high')),
  existing_workaround TEXT NOT NULL,
  unmet_need TEXT NOT NULL,
  explicit_purchase_intent BOOLEAN NOT NULL DEFAULT false,
  purchase_intent_evidence TEXT,
  customer_segment TEXT NOT NULL,
  geography TEXT NOT NULL DEFAULT 'Unspecified',
  commercial_relevance NUMERIC(5,2) NOT NULL CHECK (commercial_relevance BETWEEN 0 AND 100),
  explanation TEXT NOT NULL,
  supporting_observation_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  evidence_excerpts JSONB NOT NULL DEFAULT '[]'::jsonb,
  confidence_score NUMERIC(4,3) NOT NULL CHECK (confidence_score BETWEEN 0 AND 1),
  confidence_label TEXT NOT NULL CHECK (confidence_label IN ('low', 'medium', 'high', 'unsupported')),
  model_provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  limitations TEXT NOT NULL,
  review_status classification_review_status NOT NULL DEFAULT 'pending_review',
  record_status TEXT NOT NULL DEFAULT 'ANALYZED' CHECK (record_status IN ('ANALYZED', 'VALIDATED', 'DEMO')),
  original_machine_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.classification_reviews (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  classification_id UUID NOT NULL REFERENCES public.problem_classifications(id) ON DELETE CASCADE,
  reviewer_id TEXT NOT NULL,
  action classification_review_status NOT NULL,
  previous_state JSONB NOT NULL DEFAULT '{}'::jsonb,
  new_state JSONB NOT NULL DEFAULT '{}'::jsonb,
  notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 3. Longitudinal Demand Stage History (Section 6)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.demand_stage_history (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  subject_id TEXT NOT NULL,
  subject_title TEXT NOT NULL,
  product_category TEXT,
  current_stage demand_stage_v3 NOT NULL,
  previous_stage demand_stage_v3,
  transitioned_at TIMESTAMPTZ,
  observation_volume INTEGER NOT NULL DEFAULT 0,
  normalized_growth_rate NUMERIC(8,4),
  acceleration NUMERIC(8,4),
  persistence_score NUMERIC(5,2) NOT NULL DEFAULT 0,
  source_diversity_score NUMERIC(5,2) NOT NULL DEFAULT 0,
  independent_source_count INTEGER NOT NULL DEFAULT 0,
  collection_bias_adjusted BOOLEAN NOT NULL DEFAULT true,
  window_buckets JSONB NOT NULL DEFAULT '[]'::jsonb,
  thresholds_used JSONB NOT NULL DEFAULT '{}'::jsonb,
  explanation TEXT NOT NULL,
  confidence_label TEXT NOT NULL CHECK (confidence_label IN ('low', 'medium', 'high')),
  limitations TEXT NOT NULL,
  supporting_observation_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 4. Competitor Entities, Offerings & Market-Gap Assessments (Section 7)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.competitor_offerings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  brand_name TEXT NOT NULL,
  product_name TEXT NOT NULL,
  product_category TEXT NOT NULL,
  product_description TEXT NOT NULL,
  target_segment TEXT,
  claimed_features TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  price_info TEXT,
  geography TEXT DEFAULT 'Global',
  source_url TEXT,
  last_observed_at TIMESTAMPTZ,
  provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
  linked_problem_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.market_gap_assessments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  problem_classification_id UUID NOT NULL REFERENCES public.problem_classifications(id) ON DELETE CASCADE,
  gap_label market_gap_label NOT NULL,
  composite_gap_score NUMERIC(5,2) NOT NULL CHECK (composite_gap_score BETWEEN 0 AND 100),
  dimension_scores JSONB NOT NULL DEFAULT '{}'::jsonb,
  dimension_weights JSONB NOT NULL DEFAULT '{}'::jsonb,
  adequately_served_needs TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  partially_served_needs TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  underserved_needs TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  underserved_segments TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  compared_competitor_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  supporting_observation_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  explanation TEXT NOT NULL,
  limitations TEXT NOT NULL,
  confidence_label TEXT NOT NULL CHECK (confidence_label IN ('low', 'medium', 'high')),
  assessed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 5. Ask Cuepoint Persistent Messages & Verified Citations (Section 8)
-- Extends existing ai_research_conversations table cleanly.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.research_messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  conversation_id UUID NOT NULL REFERENCES public.ai_research_conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
  research_mode TEXT,
  content TEXT NOT NULL,
  structured_answer JSONB,
  confidence_label TEXT,
  limitations TEXT,
  model_provider TEXT,
  model_name TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.research_citations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  message_id UUID NOT NULL REFERENCES public.research_messages(id) ON DELETE CASCADE,
  reference_type TEXT NOT NULL CHECK (reference_type IN ('observation', 'cluster', 'classification', 'competitor', 'forecast')),
  reference_id TEXT NOT NULL,
  source_name TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_date TEXT,
  excerpt TEXT NOT NULL,
  original_url TEXT,
  evidence_status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 6. Forecast Ledger: Immutable Snapshots & Outcome Evaluations (Section 9)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.forecasts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  target_type TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  subject_title TEXT NOT NULL,
  product_category TEXT,
  baseline_value NUMERIC(12,4) NOT NULL,
  horizon_days INTEGER NOT NULL CHECK (horizon_days > 0),
  prediction_date TIMESTAMPTZ NOT NULL,
  target_date TIMESTAMPTZ NOT NULL,
  predicted_value NUMERIC(12,4) NOT NULL,
  predicted_lower NUMERIC(12,4),
  predicted_upper NUMERIC(12,4),
  predicted_direction TEXT NOT NULL CHECK (predicted_direction IN ('up', 'flat', 'down')),
  historical_window JSONB NOT NULL DEFAULT '[]'::jsonb,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  baseline_model_name TEXT NOT NULL,
  baseline_predicted_value NUMERIC(12,4) NOT NULL,
  confidence_explanation TEXT NOT NULL,
  assumptions TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  evidence_references TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  limitations TEXT NOT NULL,
  evaluation_status forecast_eval_status NOT NULL DEFAULT 'PENDING_OUTCOME',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.forecast_snapshots (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  forecast_id UUID NOT NULL REFERENCES public.forecasts(id) ON DELETE CASCADE,
  immutable_payload JSONB NOT NULL,
  snapshot_hash TEXT NOT NULL,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.forecast_evaluations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  forecast_id UUID NOT NULL REFERENCES public.forecasts(id) ON DELETE CASCADE,
  actual_value NUMERIC(12,4),
  mae NUMERIC(12,4),
  rmse NUMERIC(12,4),
  mase NUMERIC(12,4),
  directional_correct BOOLEAN,
  within_interval BOOLEAN,
  coverage_limitation_note TEXT,
  evaluation_status forecast_eval_status NOT NULL,
  evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 7. Report Evidence Snapshots & Audit Logs (Sections 11 & 14)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.report_evidence_snapshots (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  report_id UUID NOT NULL REFERENCES public.research_reports(id) ON DELETE CASCADE,
  snapshot_payload JSONB NOT NULL,
  observation_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  snapshot_hash TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  actor_id TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- Indexes
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_embed_vec_tenant_model ON public.observation_embedding_vectors(tenant_id, model_name, model_version);
CREATE INDEX IF NOT EXISTS idx_prob_class_tenant_status ON public.problem_classifications(tenant_id, review_status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_class_rev_class ON public.classification_reviews(classification_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_demand_hist_tenant_subj ON public.demand_stage_history(tenant_id, subject_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_comp_off_tenant_cat ON public.competitor_offerings(tenant_id, product_category);
CREATE INDEX IF NOT EXISTS idx_gap_assess_tenant ON public.market_gap_assessments(tenant_id, composite_gap_score DESC);
CREATE INDEX IF NOT EXISTS idx_research_msg_conv ON public.research_messages(conversation_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_research_cit_msg ON public.research_citations(message_id);
CREATE INDEX IF NOT EXISTS idx_forecasts_tenant_status ON public.forecasts(tenant_id, evaluation_status, prediction_date DESC);
CREATE INDEX IF NOT EXISTS idx_forecast_eval_forecast ON public.forecast_evaluations(forecast_id, evaluated_at DESC);
CREATE INDEX IF NOT EXISTS idx_report_snap_report ON public.report_evidence_snapshots(report_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant ON public.audit_logs(tenant_id, created_at DESC);

-- ----------------------------------------------------------------------------
-- Row Level Security (Strict Tenant Isolation on ALL Phase 3 Tables)
-- ----------------------------------------------------------------------------
ALTER TABLE public.observation_embedding_vectors ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.problem_classifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.classification_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.demand_stage_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.competitor_offerings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.market_gap_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.research_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.research_citations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.forecasts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.forecast_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.forecast_evaluations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.report_evidence_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
  tbl TEXT;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'observation_embedding_vectors', 'problem_classifications', 'classification_reviews',
    'demand_stage_history', 'competitor_offerings', 'market_gap_assessments',
    'research_messages', 'research_citations', 'forecasts', 'forecast_snapshots',
    'forecast_evaluations', 'report_evidence_snapshots', 'audit_logs'
  ]
  LOOP
    EXECUTE format(
      'CREATE POLICY "Tenant isolation on %I" ON public.%I
       FOR ALL TO authenticated
       USING (tenant_id IN (SELECT public.user_organization_ids()))
       WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));',
      tbl, tbl
    );
  END LOOP;
END $$;
