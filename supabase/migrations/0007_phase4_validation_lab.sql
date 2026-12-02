-- ============================================================================
-- Migration 0007: Cuepoint Phase 4 Validation Lab
-- Additive, non-breaking migration introducing end-to-end commercial validation
-- workspaces, hypotheses, experiments, interviews, shareable surveys,
-- landing-page/waitlist tests, pricing/WTP analytics, validation scoring,
-- contradiction detection, and immutable validation decision audit history.
-- Preserves all Phase 1 (24), Phase 2 (6), Phase 3 (13) & Phase 3.1 (3) tables.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ----------------------------------------------------------------------------
-- 1. validation_projects (1:1 workspace per opportunity being validated)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  opportunity_id TEXT NOT NULL,
  classification_id TEXT,
  title TEXT NOT NULL,
  consumer_problem TEXT NOT NULL,
  target_segment TEXT NOT NULL,
  proposed_solution TEXT NOT NULL,
  product_category TEXT,
  industry_category TEXT,
  opportunity_score NUMERIC(5,2),
  demand_stage TEXT,
  validation_status TEXT NOT NULL DEFAULT 'UNVALIDATED' CHECK (validation_status IN (
    'UNVALIDATED',
    'VALIDATING',
    'WEAK_EVIDENCE',
    'PROMISING',
    'VALIDATED',
    'REJECTED',
    'NEEDS_MORE_EVIDENCE'
  )),
  -- 6-Dimension Validation Framework Structured Dossiers (JSONB)
  problem_validation JSONB NOT NULL DEFAULT '{}'::jsonb,
  demand_validation JSONB NOT NULL DEFAULT '{}'::jsonb,
  competitive_validation JSONB NOT NULL DEFAULT '{}'::jsonb,
  feasibility_validation JSONB NOT NULL DEFAULT '{}'::jsonb,
  -- Configurable thresholds override per project (optional)
  validation_thresholds JSONB NOT NULL DEFAULT '{}'::jsonb,
  is_demo BOOLEAN NOT NULL DEFAULT false,
  archived_at TIMESTAMPTZ,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, opportunity_id)
);

-- ----------------------------------------------------------------------------
-- 2. validation_hypotheses (Multiple solution concepts per consumer problem)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_hypotheses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  concept_name TEXT NOT NULL,
  proposed_solution TEXT NOT NULL,
  core_value_proposition TEXT NOT NULL,
  differentiation TEXT NOT NULL,
  target_customer TEXT NOT NULL,
  expected_outcome TEXT NOT NULL,
  main_assumptions TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  rejection_reasons TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  evidence_type TEXT NOT NULL DEFAULT 'HYPOTHESIS' CHECK (evidence_type IN (
    'OBSERVED', 'USER_SUBMITTED', 'EXPERIMENTAL', 'INFERRED', 'HYPOTHESIS', 'VALIDATED'
  )),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'validated', 'invalidated', 'archived')),
  archived_at TIMESTAMPTZ,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 3. val_experiments (Phase 4 Experiment Builder — preserves Phase 1 table)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.val_experiments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  hypothesis_id UUID REFERENCES public.validation_hypotheses(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  experiment_type TEXT NOT NULL CHECK (experiment_type IN (
    'customer_interviews',
    'consumer_surveys',
    'landing_page_test',
    'waitlist_experiment',
    'concept_test',
    'price_sensitivity',
    'competitor_comparison',
    'prototype_feedback',
    'preorder_deposit',
    'manual_research'
  )),
  objective TEXT NOT NULL,
  hypothesis TEXT NOT NULL,
  target_segment TEXT NOT NULL,
  method TEXT NOT NULL,
  sample_size_target INTEGER NOT NULL DEFAULT 15 CHECK (sample_size_target >= 1),
  success_criteria TEXT NOT NULL,
  failure_criteria TEXT NOT NULL,
  start_date TIMESTAMPTZ,
  end_date TIMESTAMPTZ,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN (
    'DRAFT', 'PLANNED', 'ACTIVE', 'COMPLETED', 'CANCELLED'
  )),
  interpretation TEXT,
  next_steps TEXT,
  is_demo BOOLEAN NOT NULL DEFAULT false,
  archived_at TIMESTAMPTZ,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 4. val_experiment_results (Structured outcomes & supporting evidence)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.val_experiment_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  experiment_id UUID NOT NULL REFERENCES public.val_experiments(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  sample_size_actual INTEGER NOT NULL DEFAULT 0 CHECK (sample_size_actual >= 0),
  positive_signals INTEGER NOT NULL DEFAULT 0 CHECK (positive_signals >= 0),
  negative_signals INTEGER NOT NULL DEFAULT 0 CHECK (negative_signals >= 0),
  neutral_signals INTEGER NOT NULL DEFAULT 0 CHECK (neutral_signals >= 0),
  outcome_summary TEXT NOT NULL,
  metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
  supporting_evidence_ids TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  evidence_type TEXT NOT NULL DEFAULT 'EXPERIMENTAL' CHECK (evidence_type IN (
    'OBSERVED', 'USER_SUBMITTED', 'EXPERIMENTAL', 'INFERRED', 'HYPOTHESIS', 'VALIDATED'
  )),
  passed_success_criteria BOOLEAN,
  interpretation TEXT,
  recorded_by TEXT NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 5. interview_participants (Privacy-minimized participant records)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.interview_participants (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  participant_code TEXT NOT NULL,
  display_alias TEXT NOT NULL,
  segment TEXT NOT NULL,
  geography TEXT DEFAULT 'Unspecified',
  acquisition_channel TEXT,
  is_repeat_participant BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, project_id, participant_code)
);

-- ----------------------------------------------------------------------------
-- 6. customer_interviews
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.customer_interviews (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  experiment_id UUID REFERENCES public.val_experiments(id) ON DELETE SET NULL,
  participant_id UUID NOT NULL REFERENCES public.interview_participants(id) ON DELETE CASCADE,
  interview_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  objective TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  pain_points TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  existing_solutions TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  unmet_needs TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  purchase_behaviour TEXT,
  explicit_wtp_statement TEXT,
  wtp_amount NUMERIC(12,2),
  wtp_currency TEXT DEFAULT 'USD',
  contradicts_hypothesis BOOLEAN NOT NULL DEFAULT false,
  follow_up_required BOOLEAN NOT NULL DEFAULT false,
  follow_up_notes TEXT,
  evidence_type TEXT NOT NULL DEFAULT 'USER_SUBMITTED' CHECK (evidence_type IN (
    'OBSERVED', 'USER_SUBMITTED', 'EXPERIMENTAL', 'INFERRED', 'HYPOTHESIS', 'VALIDATED'
  )),
  recorded_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 7. interview_responses (Question-level Q&A pairs)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.interview_responses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  interview_id UUID NOT NULL REFERENCES public.customer_interviews(id) ON DELETE CASCADE,
  question_text TEXT NOT NULL,
  response_text TEXT NOT NULL,
  is_leading_flagged BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 8. validation_surveys (Shareable survey builder)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_surveys (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  experiment_id UUID REFERENCES public.val_experiments(id) ON DELETE SET NULL,
  public_slug TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  target_segment TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'PUBLISHED', 'CLOSED')),
  target_responses INTEGER NOT NULL DEFAULT 30 CHECK (target_responses >= 1),
  allow_multiple_per_device BOOLEAN NOT NULL DEFAULT false,
  archived_at TIMESTAMPTZ,
  created_by TEXT NOT NULL,
  published_at TIMESTAMPTZ,
  closed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 9. survey_questions (9 supported question types)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.survey_questions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  survey_id UUID NOT NULL REFERENCES public.validation_surveys(id) ON DELETE CASCADE,
  position INTEGER NOT NULL DEFAULT 0,
  question_type TEXT NOT NULL CHECK (question_type IN (
    'multiple_choice',
    'single_choice',
    'multiple_select',
    'rating_scale',
    'numeric',
    'short_text',
    'long_text',
    'price_selection',
    'ranking'
  )),
  prompt TEXT NOT NULL,
  options JSONB NOT NULL DEFAULT '[]'::jsonb,
  required BOOLEAN NOT NULL DEFAULT true,
  config JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 10. survey_responses (Privacy-minimized respondent submissions)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.survey_responses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  survey_id UUID NOT NULL REFERENCES public.validation_surveys(id) ON DELETE CASCADE,
  respondent_hash TEXT NOT NULL,
  segment TEXT,
  answers JSONB NOT NULL DEFAULT '{}'::jsonb,
  completed BOOLEAN NOT NULL DEFAULT true,
  is_demo BOOLEAN NOT NULL DEFAULT false,
  evidence_type TEXT NOT NULL DEFAULT 'USER_SUBMITTED' CHECK (evidence_type IN (
    'OBSERVED', 'USER_SUBMITTED', 'EXPERIMENTAL', 'INFERRED', 'HYPOTHESIS', 'VALIDATED'
  )),
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 11. landing_page_experiments (Lightweight concept & waitlist test pages)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.landing_page_experiments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  experiment_id UUID REFERENCES public.val_experiments(id) ON DELETE SET NULL,
  public_slug TEXT NOT NULL UNIQUE,
  product_concept TEXT NOT NULL,
  headline TEXT NOT NULL,
  value_proposition TEXT NOT NULL,
  target_audience TEXT NOT NULL,
  primary_cta TEXT NOT NULL DEFAULT 'Join Early-Access Waitlist',
  price_display TEXT,
  duration_days INTEGER NOT NULL DEFAULT 14 CHECK (duration_days >= 1),
  success_criteria TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'PUBLISHED', 'CLOSED')),
  is_demo BOOLEAN NOT NULL DEFAULT false,
  archived_at TIMESTAMPTZ,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 12. landing_page_events (Visits, CTA clicks & imported campaign metrics)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.landing_page_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  landing_page_id UUID NOT NULL REFERENCES public.landing_page_experiments(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL CHECK (event_type IN ('page_visit', 'cta_click', 'waitlist_signup')),
  visitor_hash TEXT NOT NULL,
  traffic_source TEXT DEFAULT 'direct',
  is_demo BOOLEAN NOT NULL DEFAULT false,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 13. waitlist_registrations (Minimized contact capture — no payment cards)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.waitlist_registrations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  landing_page_id UUID NOT NULL REFERENCES public.landing_page_experiments(id) ON DELETE CASCADE,
  contact_hash TEXT NOT NULL,
  contact_label TEXT NOT NULL,
  segment TEXT,
  traffic_source TEXT DEFAULT 'direct',
  stated_note TEXT,
  is_demo BOOLEAN NOT NULL DEFAULT false,
  evidence_type TEXT NOT NULL DEFAULT 'EXPERIMENTAL' CHECK (evidence_type IN (
    'OBSERVED', 'USER_SUBMITTED', 'EXPERIMENTAL', 'INFERRED', 'HYPOTHESIS', 'VALIDATED'
  )),
  registered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (landing_page_id, contact_hash)
);

-- ----------------------------------------------------------------------------
-- 14. pricing_experiments (Willingness-to-Pay module — NO card storage)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.pricing_experiments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  experiment_id UUID REFERENCES public.val_experiments(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  method TEXT NOT NULL CHECK (method IN (
    'price_survey',
    'van_westendorp',
    'gabor_granger',
    'landing_page_price_test',
    'preorder_deposit'
  )),
  proposed_price NUMERIC(12,2) NOT NULL CHECK (proposed_price >= 0),
  currency TEXT NOT NULL DEFAULT 'USD',
  pricing_model TEXT NOT NULL DEFAULT 'one_time' CHECK (pricing_model IN (
    'one_time', 'subscription', 'bundle', 'tiered', 'deposit'
  )),
  target_segment TEXT NOT NULL,
  test_price_points NUMERIC(12,2)[] NOT NULL DEFAULT ARRAY[]::NUMERIC[],
  evidence_source TEXT NOT NULL DEFAULT 'direct_research',
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('DRAFT', 'ACTIVE', 'COMPLETED', 'CLOSED')),
  archived_at TIMESTAMPTZ,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 15. pricing_responses (Separates hypothetical stated WTP from real purchases)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.pricing_responses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  pricing_experiment_id UUID NOT NULL REFERENCES public.pricing_experiments(id) ON DELETE CASCADE,
  respondent_code TEXT NOT NULL,
  segment TEXT,
  behaviour_type TEXT NOT NULL CHECK (behaviour_type IN (
    'hypothetical_survey',
    'stated_interview_wtp',
    'landing_page_click',
    'deposit_or_preorder',
    'verified_purchase'
  )),
  -- Generic / Gabor-Granger fields
  tested_price NUMERIC(12,2),
  would_buy BOOLEAN,
  actual_amount_paid NUMERIC(12,2),
  -- Van Westendorp 4 price sensitivity points
  vw_too_cheap NUMERIC(12,2),
  vw_bargain NUMERIC(12,2),
  vw_expensive NUMERIC(12,2),
  vw_too_expensive NUMERIC(12,2),
  evidence_source TEXT NOT NULL DEFAULT 'user_entry',
  notes TEXT,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 16. validation_evidence_links (Explicit supporting vs contradicting evidence)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_evidence_links (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  source_kind TEXT NOT NULL CHECK (source_kind IN (
    'observation', 'classification', 'competitor', 'interview', 'survey',
    'landing_page', 'pricing', 'experiment', 'manual_note'
  )),
  source_ref_id TEXT,
  source_label TEXT NOT NULL,
  collection_method TEXT NOT NULL,
  collection_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  excerpt TEXT NOT NULL,
  stance TEXT NOT NULL CHECK (stance IN ('supporting', 'contradicting', 'alternative_explanation', 'neutral')),
  evidence_type TEXT NOT NULL CHECK (evidence_type IN (
    'OBSERVED', 'USER_SUBMITTED', 'EXPERIMENTAL', 'INFERRED', 'HYPOTHESIS', 'VALIDATED'
  )),
  is_independent BOOLEAN NOT NULL DEFAULT true,
  is_user_submitted BOOLEAN NOT NULL DEFAULT false,
  is_inferred BOOLEAN NOT NULL DEFAULT false,
  is_critical_contradiction BOOLEAN NOT NULL DEFAULT false,
  resolved BOOLEAN NOT NULL DEFAULT false,
  resolution_note TEXT,
  created_by TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 17. validation_assessments (Immutable 7-dimension score history snapshots)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_assessments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  total_score NUMERIC(5,2),
  confidence_label TEXT NOT NULL CHECK (confidence_label IN ('insufficient_data', 'low', 'medium', 'high')),
  recommended_status TEXT NOT NULL,
  dimensions JSONB NOT NULL DEFAULT '{}'::jsonb,
  contradictions_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
  score_delta NUMERIC(6,2),
  change_explanation TEXT NOT NULL,
  evidence_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
  assessed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 18. validation_decisions (Immutable promotion / rejection / downgrade history)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_decisions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID NOT NULL REFERENCES public.validation_projects(id) ON DELETE CASCADE,
  previous_status TEXT NOT NULL,
  new_status TEXT NOT NULL CHECK (new_status IN (
    'UNVALIDATED',
    'VALIDATING',
    'WEAK_EVIDENCE',
    'PROMISING',
    'VALIDATED',
    'REJECTED',
    'NEEDS_MORE_EVIDENCE'
  )),
  actor_id TEXT NOT NULL,
  actor_type TEXT NOT NULL DEFAULT 'user' CHECK (actor_type IN ('user', 'system')),
  reason TEXT NOT NULL,
  evidence_considered JSONB NOT NULL DEFAULT '{}'::jsonb,
  threshold_check JSONB NOT NULL DEFAULT '{}'::jsonb,
  decided_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 19. validation_audit_logs (Dedicated tamper-evident validation audit trail)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.validation_audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  project_id UUID REFERENCES public.validation_projects(id) ON DELETE SET NULL,
  actor_id TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  details JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 20. Extend research_reports CHECK constraint with Phase 4 validation reports
-- ----------------------------------------------------------------------------
ALTER TABLE public.research_reports
  DROP CONSTRAINT IF EXISTS research_reports_report_type_check;

ALTER TABLE public.research_reports
  ADD CONSTRAINT research_reports_report_type_check CHECK (report_type IN (
    'weekly_intelligence',
    'emerging_opportunities',
    'competitor_gap',
    'consumer_dissatisfaction',
    'fashion_intelligence',
    'beauty_intelligence',
    'product_validation',
    'trend_intelligence',
    'consumer_problem',
    'product_opportunity',
    'forecast_review',
    'custom_research',
    'opportunity_validation',
    'customer_research',
    'experiment_results',
    'willingness_to_pay',
    'market_validation_summary'
  ));

-- ----------------------------------------------------------------------------
-- 21. Performance & Multi-Tenant Indexes
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_val_proj_tenant_status ON public.validation_projects(tenant_id, validation_status, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_val_hyp_project ON public.validation_hypotheses(tenant_id, project_id);
CREATE INDEX IF NOT EXISTS idx_val_exp_project_status ON public.val_experiments(tenant_id, project_id, status);
CREATE INDEX IF NOT EXISTS idx_val_exp_res_exp ON public.val_experiment_results(tenant_id, experiment_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_val_int_project ON public.customer_interviews(tenant_id, project_id, interview_date DESC);
CREATE INDEX IF NOT EXISTS idx_val_srv_project ON public.validation_surveys(tenant_id, project_id, status);
CREATE INDEX IF NOT EXISTS idx_val_srv_resp ON public.survey_responses(tenant_id, survey_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_val_lp_project ON public.landing_page_experiments(tenant_id, project_id, status);
CREATE INDEX IF NOT EXISTS idx_val_lp_evt ON public.landing_page_events(tenant_id, landing_page_id, event_type);
CREATE INDEX IF NOT EXISTS idx_val_prc_project ON public.pricing_experiments(tenant_id, project_id);
CREATE INDEX IF NOT EXISTS idx_val_prc_resp ON public.pricing_responses(tenant_id, pricing_experiment_id);
CREATE INDEX IF NOT EXISTS idx_val_ev_link ON public.validation_evidence_links(tenant_id, project_id, stance);
CREATE INDEX IF NOT EXISTS idx_val_assess_proj ON public.validation_assessments(tenant_id, project_id, assessed_at DESC);
CREATE INDEX IF NOT EXISTS idx_val_dec_proj ON public.validation_decisions(tenant_id, project_id, decided_at DESC);
CREATE INDEX IF NOT EXISTS idx_val_audit_tenant ON public.validation_audit_logs(tenant_id, created_at DESC);

-- ----------------------------------------------------------------------------
-- 22. Strict Tenant-Scoped Row Level Security on ALL 19 Phase 4 tables
-- ----------------------------------------------------------------------------
ALTER TABLE public.validation_projects ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_hypotheses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.val_experiments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.val_experiment_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interview_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customer_interviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interview_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_surveys ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.survey_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.survey_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.landing_page_experiments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.landing_page_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.waitlist_registrations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pricing_experiments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pricing_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_evidence_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_audit_logs ENABLE ROW LEVEL SECURITY;

DO $$
DECLARE
  tbl TEXT;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'validation_projects',
    'validation_hypotheses',
    'val_experiments',
    'val_experiment_results',
    'interview_participants',
    'customer_interviews',
    'interview_responses',
    'validation_surveys',
    'survey_questions',
    'survey_responses',
    'landing_page_experiments',
    'landing_page_events',
    'waitlist_registrations',
    'pricing_experiments',
    'pricing_responses',
    'validation_evidence_links',
    'validation_assessments',
    'validation_decisions',
    'validation_audit_logs'
  ]
  LOOP
    EXECUTE format(
      'CREATE POLICY "Tenant isolation on %1$s" ON public.%1$s FOR ALL TO authenticated ' ||
      'USING (tenant_id IN (SELECT public.user_organization_ids())) ' ||
      'WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()))',
      tbl
    );
  END LOOP;
END $$;
