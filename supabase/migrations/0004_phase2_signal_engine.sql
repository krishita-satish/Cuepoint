-- ============================================================================
-- Migration 0004: Cuepoint Phase 2 Signal Intelligence Engine
-- Additive, non-breaking migration preserving all 24 Phase 1 tables.
-- Adds canonical observations, duplicate audit relationships, embedding
-- provenance, traceable cluster memberships, and ingestion job tracking.
-- ============================================================================

DO $$ BEGIN
  CREATE TYPE observation_record_status AS ENUM (
    'DEMO',
    'IMPORTED',
    'OBSERVED',
    'ANALYZED',
    'VALIDATED'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE duplicate_match_type AS ENUM (
    'exact_hash',
    'near_lexical',
    'semantic'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
  CREATE TYPE duplicate_review_status AS ENUM (
    'pending',
    'confirmed_duplicate',
    'distinct_experience'
  );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ----------------------------------------------------------------------------
-- 1. Canonical observations table (Part 6)
-- Preserves original content alongside normalized text, separate publication &
-- collection timestamps, canonical URLs, and full provenance JSONB.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.observations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dataset_id UUID REFERENCES public.imported_datasets(id) ON DELETE SET NULL,
  data_source_id UUID REFERENCES public.data_sources(id) ON DELETE SET NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('csv_upload', 'reddit_api', 'rss_feed', 'youtube_api', 'google_trends', 'demo_seed')),
  source_name TEXT NOT NULL,
  source_record_id TEXT,
  original_url TEXT,
  canonical_url TEXT,
  content TEXT NOT NULL,
  normalized_content TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  language TEXT NOT NULL DEFAULT 'en',
  author_reference TEXT,
  published_at TIMESTAMPTZ,
  collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  imported_at TIMESTAMPTZ,
  product_category TEXT,
  brand_reference TEXT,
  product_reference TEXT,
  geography TEXT,
  rating NUMERIC(3,2),
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
  record_status observation_record_status NOT NULL DEFAULT 'IMPORTED',
  ingestion_status TEXT NOT NULL DEFAULT 'stored' CHECK (ingestion_status IN ('stored', 'normalized', 'embedded', 'clustered', 'failed')),
  is_demo BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_obs_demo_status CHECK (
    NOT (is_demo = true AND record_status IN ('OBSERVED', 'VALIDATED'))
  )
);

-- ----------------------------------------------------------------------------
-- 2. Duplicate relationships & review audit history (Part 7)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.observation_duplicates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  source_observation_id UUID NOT NULL REFERENCES public.observations(id) ON DELETE CASCADE,
  candidate_observation_id UUID NOT NULL REFERENCES public.observations(id) ON DELETE CASCADE,
  match_type duplicate_match_type NOT NULL,
  similarity_score NUMERIC(5,4) NOT NULL CHECK (similarity_score BETWEEN 0 AND 1),
  threshold_used NUMERIC(5,4) NOT NULL CHECK (threshold_used BETWEEN 0 AND 1),
  review_status duplicate_review_status NOT NULL DEFAULT 'pending',
  reviewed_by UUID REFERENCES public.users(id),
  reviewed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (tenant_id, source_observation_id, candidate_observation_id)
);

-- ----------------------------------------------------------------------------
-- 3. Embedding provenance & vector storage (Part 8)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.observation_embeddings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  observation_id UUID NOT NULL REFERENCES public.observations(id) ON DELETE CASCADE,
  provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  dimensions INTEGER NOT NULL CHECK (dimensions > 0),
  embedding vector(1536),
  embedding_json JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (observation_id, model_name, model_version)
);

-- ----------------------------------------------------------------------------
-- 4. Enrich problem_clusters & add traceable cluster_memberships (Part 8)
-- ----------------------------------------------------------------------------
ALTER TABLE public.problem_clusters
  ADD COLUMN IF NOT EXISTS description TEXT,
  ADD COLUMN IF NOT EXISTS distinct_source_count INTEGER NOT NULL DEFAULT 0,
  ADD COLUMN IF NOT EXISTS first_observed_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS last_observed_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS confidence TEXT NOT NULL DEFAULT 'medium',
  ADD COLUMN IF NOT EXISTS processing_version TEXT NOT NULL DEFAULT 'v2.0',
  ADD COLUMN IF NOT EXISTS is_generated_summary BOOLEAN NOT NULL DEFAULT true;

CREATE TABLE IF NOT EXISTS public.cluster_memberships (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  cluster_id UUID NOT NULL REFERENCES public.problem_clusters(id) ON DELETE CASCADE,
  observation_id UUID NOT NULL REFERENCES public.observations(id) ON DELETE CASCADE,
  similarity_to_centroid NUMERIC(5,4) NOT NULL CHECK (similarity_to_centroid BETWEEN 0 AND 1),
  is_representative BOOLEAN NOT NULL DEFAULT false,
  processing_version TEXT NOT NULL DEFAULT 'v2.0',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (cluster_id, observation_id)
);

-- ----------------------------------------------------------------------------
-- 5. Ingestion jobs & row-level error audit (Parts 4, 10, 13)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ingestion_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  data_source_id UUID REFERENCES public.data_sources(id) ON DELETE SET NULL,
  dataset_id UUID REFERENCES public.imported_datasets(id) ON DELETE SET NULL,
  job_type TEXT NOT NULL CHECK (job_type IN ('csv_import', 'connector_sync', 'embedding_batch', 'clustering_run')),
  source_type TEXT NOT NULL,
  idempotency_key TEXT,
  status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'completed', 'completed_with_errors', 'failed')),
  retrieved_count INTEGER NOT NULL DEFAULT 0,
  imported_count INTEGER NOT NULL DEFAULT 0,
  duplicate_count INTEGER NOT NULL DEFAULT 0,
  rejected_count INTEGER NOT NULL DEFAULT 0,
  retry_count INTEGER NOT NULL DEFAULT 0,
  max_retries INTEGER NOT NULL DEFAULT 3,
  error_message TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.ingestion_job_errors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES public.ingestion_jobs(id) ON DELETE CASCADE,
  row_number INTEGER,
  error_code TEXT NOT NULL,
  error_message TEXT NOT NULL,
  raw_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- Indexes
-- ----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_observations_tenant_status ON public.observations(tenant_id, record_status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_observations_tenant_hash ON public.observations(tenant_id, content_hash);
CREATE INDEX IF NOT EXISTS idx_observations_dataset ON public.observations(dataset_id);
CREATE INDEX IF NOT EXISTS idx_observations_source ON public.observations(tenant_id, source_type, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_observations_category_brand ON public.observations(tenant_id, product_category, brand_reference);
CREATE INDEX IF NOT EXISTS idx_obs_dup_tenant_review ON public.observation_duplicates(tenant_id, review_status);
CREATE INDEX IF NOT EXISTS idx_obs_embed_tenant ON public.observation_embeddings(tenant_id, model_name);
CREATE INDEX IF NOT EXISTS idx_cluster_mem_cluster ON public.cluster_memberships(cluster_id);
CREATE INDEX IF NOT EXISTS idx_cluster_mem_obs ON public.cluster_memberships(observation_id);
CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_tenant ON public.ingestion_jobs(tenant_id, status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ingestion_job_errors_job ON public.ingestion_job_errors(job_id);

-- ----------------------------------------------------------------------------
-- Row Level Security (Strict Tenant Isolation)
-- ----------------------------------------------------------------------------
ALTER TABLE public.observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.observation_duplicates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.observation_embeddings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cluster_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestion_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestion_job_errors ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Tenant members access observations" ON public.observations
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant members access observation duplicates" ON public.observation_duplicates
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant members access observation embeddings" ON public.observation_embeddings
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant members access cluster memberships" ON public.cluster_memberships
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant members access ingestion jobs" ON public.ingestion_jobs
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Tenant members access ingestion job errors" ON public.ingestion_job_errors
  FOR ALL TO authenticated
  USING (tenant_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (tenant_id IN (SELECT public.user_organization_ids()));
