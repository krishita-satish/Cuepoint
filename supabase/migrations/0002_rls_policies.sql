-- ============================================================================
-- Migration 0002: Row Level Security (RLS) & Strict Organization Isolation
-- Ensures organizations only access their own private business intelligence,
-- while allowing read-only access to shared catalog & labeled demo records.
-- ============================================================================

-- Helper: Return all organization IDs the current authenticated user belongs to
CREATE OR REPLACE FUNCTION public.user_organization_ids()
RETURNS SETOF UUID
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT organization_id
  FROM public.organization_memberships
  WHERE user_id = auth.uid();
$$;

-- Helper: Check whether current user is admin/owner of an organization
CREATE OR REPLACE FUNCTION public.is_org_admin(target_org_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.organization_memberships
    WHERE organization_id = target_org_id
      AND user_id = auth.uid()
      AND role IN ('owner', 'admin')
  );
$$;

-- Enable RLS across all 24 domain tables
ALTER TABLE public.subscription_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organization_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.industries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.imported_datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.normalized_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.problem_clusters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consumer_problems ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trend_signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.competitor_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.competitor_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.opportunity_scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence_references ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.research_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_experiments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_research_conversations ENABLE ROW LEVEL SECURITY;

-- 1. Reference catalogs (read-only for authenticated users)
CREATE POLICY "Read active subscription plans" ON public.subscription_plans
  FOR SELECT TO authenticated USING (is_active = true);

CREATE POLICY "Read active industries" ON public.industries
  FOR SELECT TO authenticated USING (is_active = true);

CREATE POLICY "Read product categories" ON public.product_categories
  FOR SELECT TO authenticated USING (true);

-- 2. User profiles & preferences (self-scoped)
CREATE POLICY "Users read own profile" ON public.users
  FOR SELECT TO authenticated USING (id = auth.uid());

CREATE POLICY "Users update own profile" ON public.users
  FOR UPDATE TO authenticated USING (id = auth.uid()) WITH CHECK (id = auth.uid());

CREATE POLICY "Users insert own profile" ON public.users
  FOR INSERT TO authenticated WITH CHECK (id = auth.uid());

CREATE POLICY "Users manage own preferences" ON public.user_preferences
  FOR ALL TO authenticated USING (user_id = auth.uid()) WITH CHECK (user_id = auth.uid());

-- 3. Organizations & Memberships
CREATE POLICY "Members read own organizations" ON public.organizations
  FOR SELECT TO authenticated USING (id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Authenticated users create organizations" ON public.organizations
  FOR INSERT TO authenticated WITH CHECK (created_by = auth.uid());

CREATE POLICY "Org admins update organization" ON public.organizations
  FOR UPDATE TO authenticated USING (public.is_org_admin(id)) WITH CHECK (public.is_org_admin(id));

CREATE POLICY "Members read org memberships" ON public.organization_memberships
  FOR SELECT TO authenticated USING (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Org admins manage memberships" ON public.organization_memberships
  FOR ALL TO authenticated
  USING (public.is_org_admin(organization_id) OR user_id = auth.uid())
  WITH CHECK (public.is_org_admin(organization_id) OR user_id = auth.uid());

-- 4. Strictly Private Organization Tables (Zero cross-tenant leakage)
CREATE POLICY "Org members access imported datasets" ON public.imported_datasets
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Org members access saved opportunities" ON public.saved_opportunities
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Org members access validation experiments" ON public.validation_experiments
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Org members access validation results" ON public.validation_results
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Org members access own AI conversations" ON public.ai_research_conversations
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()) AND user_id = auth.uid())
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()) AND user_id = auth.uid());

-- 5. Hybrid Catalog + Private Org Intelligence Tables
-- Records with organization_id IS NULL are shared platform/demo intelligence (read-only);
-- records with organization_id set are strictly isolated to that organization.
CREATE POLICY "Read shared or own data sources" ON public.data_sources
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Manage own org data sources" ON public.data_sources
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own raw observations" ON public.raw_observations
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Insert own org raw observations" ON public.raw_observations
  FOR INSERT TO authenticated
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own normalized observations" ON public.normalized_observations
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own problem clusters" ON public.problem_clusters
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own consumer problems" ON public.consumer_problems
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own trend signals" ON public.trend_signals
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own competitor profiles" ON public.competitor_profiles
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Manage own org competitor profiles" ON public.competitor_profiles
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read competitor products via profile access" ON public.competitor_products
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.competitor_profiles cp
      WHERE cp.id = competitor_products.competitor_profile_id
        AND (cp.organization_id IS NULL OR cp.organization_id IN (SELECT public.user_organization_ids()))
    )
  );

CREATE POLICY "Read shared or own opportunities" ON public.product_opportunities
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read scores for visible opportunities" ON public.opportunity_scores
  FOR SELECT TO authenticated
  USING (
    EXISTS (
      SELECT 1 FROM public.product_opportunities po
      WHERE po.id = opportunity_scores.opportunity_id
        AND (po.organization_id IS NULL OR po.organization_id IN (SELECT public.user_organization_ids()))
    )
  );

CREATE POLICY "Read shared or own evidence references" ON public.evidence_references
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Read shared or own research reports" ON public.research_reports
  FOR SELECT TO authenticated
  USING (organization_id IS NULL OR organization_id IN (SELECT public.user_organization_ids()));

CREATE POLICY "Manage own org research reports" ON public.research_reports
  FOR ALL TO authenticated
  USING (organization_id IN (SELECT public.user_organization_ids()))
  WITH CHECK (organization_id IN (SELECT public.user_organization_ids()));
