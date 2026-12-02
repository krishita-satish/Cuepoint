-- ============================================================================
-- Migration 0006: Cuepoint Phase 3.1 Production Readiness & Hardening
-- Additive, non-breaking migration aligning PostgreSQL CRUD parity across all
-- Phase 2 & Phase 3 entities, safe archival columns, shared DB rate limiting,
-- and clean conversation/cluster/report persistence.
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ----------------------------------------------------------------------------
-- 1. Standalone tenant-scoped research_conversations (parity with SQLite)
-- Preserves Phase 1 ai_research_conversations untouched.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.research_conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL,
  title TEXT NOT NULL,
  archived_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Allow research_messages to reference research_conversations cleanly
ALTER TABLE public.research_messages
  DROP CONSTRAINT IF EXISTS research_messages_conversation_id_fkey;

ALTER TABLE public.research_messages
  ADD CONSTRAINT research_messages_conversation_id_fkey
  FOREIGN KEY (conversation_id) REFERENCES public.research_conversations(id) ON DELETE CASCADE;

-- ----------------------------------------------------------------------------
-- 2. Tenant-scoped signal_clusters (clean parity with Phase 2 SQLite clusters)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.signal_clusters (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  product_category TEXT,
  observation_count INTEGER NOT NULL DEFAULT 0 CHECK (observation_count >= 0),
  distinct_source_count INTEGER NOT NULL DEFAULT 0 CHECK (distinct_source_count >= 0),
  first_observed_at TIMESTAMPTZ,
  last_observed_at TIMESTAMPTZ,
  confidence TEXT NOT NULL DEFAULT 'medium' CHECK (confidence IN ('low', 'medium', 'high')),
  processing_version TEXT NOT NULL DEFAULT 'cuepoint-cluster-v2.0',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Align Phase 2/3 cluster FKs to signal_clusters while preserving Phase 1 problem_clusters untouched
ALTER TABLE public.cluster_memberships
  DROP CONSTRAINT IF EXISTS cluster_memberships_cluster_id_fkey;

ALTER TABLE public.cluster_memberships
  ADD CONSTRAINT cluster_memberships_cluster_id_fkey
  FOREIGN KEY (cluster_id) REFERENCES public.signal_clusters(id) ON DELETE CASCADE;

ALTER TABLE public.problem_classifications
  DROP CONSTRAINT IF EXISTS problem_classifications_cluster_id_fkey;

ALTER TABLE public.problem_classifications
  ADD CONSTRAINT problem_classifications_cluster_id_fkey
  FOREIGN KEY (cluster_id) REFERENCES public.signal_clusters(id) ON DELETE SET NULL;

-- ----------------------------------------------------------------------------
-- 3. Safe archival columns & Phase 3 report parity columns
-- ----------------------------------------------------------------------------
ALTER TABLE public.problem_classifications
  ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;

ALTER TABLE public.competitor_offerings
  ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;

ALTER TABLE public.research_reports
  ADD COLUMN IF NOT EXISTS tenant_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  ADD COLUMN IF NOT EXISTS created_by_ref TEXT,
  ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'completed',
  ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;

-- Expand report_type CHECK constraint to support both Phase 1 and Phase 3 report types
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
    'custom_research'
  ));

-- ----------------------------------------------------------------------------
-- 4. Optional shared PostgreSQL rate-limit buckets (zero mandatory Redis)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.api_rate_limit_buckets (
  bucket_key TEXT PRIMARY KEY,
  tenant_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  window_start TIMESTAMPTZ NOT NULL,
  request_count INTEGER NOT NULL DEFAULT 0 CHECK (request_count >= 0),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 5. Pagination, Archival & Tenant Indexes
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_research_conv_tenant_upd ON public.research_conversations(tenant_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_signal_clusters_tenant ON public.signal_clusters(tenant_id, observation_count DESC);
CREATE INDEX IF NOT EXISTS idx_prob_class_active ON public.problem_classifications(tenant_id, archived_at, commercial_relevance DESC);
CREATE INDEX IF NOT EXISTS idx_comp_off_active ON public.competitor_offerings(tenant_id, archived_at, product_category);
CREATE INDEX IF NOT EXISTS idx_reports_tenant_gen ON public.research_reports(tenant_id, generated_at DESC);
CREATE INDEX IF NOT EXISTS idx_rate_limit_window ON public.api_rate_limit_buckets(window_start);

-- ----------------------------------------------------------------------------
-- 6. Strict Tenant-Scoped Row Level Security on all new tables
-- ----------------------------------------------------------------------------
ALTER TABLE public.research_conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.signal_clusters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_rate_limit_buckets ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Tenant isolation on research_conversations" ON public.research_conversations
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant isolation on signal_clusters" ON public.signal_clusters
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant isolation on api_rate_limit_buckets" ON public.api_rate_limit_buckets
  FOR ALL TO authenticated
  USING (tenant_id IS NULL OR tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IS NULL OR tenant_id IN (SELECT public.user_organization_ids()));
