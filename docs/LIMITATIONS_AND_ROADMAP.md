# Phase 1 Status, Deployment Instructions & Outstanding Limitations Report

## 1. What Is Implemented & Verified in Phase 1

- **Monorepo Architecture (`apps/web`, `apps/api`, `supabase/`, `docs/`)**: Clean separation of Next.js App Router frontend, Python FastAPI intelligence service, and Supabase PostgreSQL migrations.
- **Complete 24-Table Database Schema (`supabase/migrations/0001_initial_schema.sql`)**: Covers users, organizations, organization_memberships, user_preferences, industries, product_categories, data_sources, imported_datasets, raw_observations, normalized_observations, consumer_problems, problem_clusters, trend_signals, competitor_profiles, competitor_products, product_opportunities, opportunity_scores, evidence_references, research_reports, saved_opportunities, validation_experiments, validation_results, ai_research_conversations, and subscription_plans, with check constraints enforcing demo-data honesty.
- **Row Level Security (`0002_rls_policies.sql`)**: Multi-tenant RLS policies isolating private organization records via `public.user_organization_ids()` and `public.is_org_admin()`.
- **Authentication & Onboarding**: Dual-mode authentication supporting real Supabase Auth when env keys are set, and a transparently labeled Local Demo Session fallback when running without external credentials.
- **All 18 Required Application Routes**: Landing page, Auth, Onboarding, Intelligence Dashboard, Problem Explorer, Problem Detail, Opportunity Radar, Opportunity Detail, Emerging Demand, Competitor Intelligence, Validation Lab, AI Research Assistant, Research Reports, Data Sources, CSV Ingestion, Saved Research, Organization Settings, Account & Plan Settings.
- **Explainable 7-Dimension Scoring Engine**: Deterministic weighted formula implemented identically in Python (`apps/api`) and TypeScript (`apps/web`) with automated unit tests.
- **Strict Demo Provenance Guarantee**: Enforced at database constraint level, Pydantic schema level, UI banner/badge level, and automated tests.

## 2. Deployment Instructions

### Frontend (Vercel / Node.js)
1. Set root directory to `apps/web`.
2. Configure environment variables from `.env.example` (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL`).
3. Build command: `npm run build` · Start command: `npm run start`.

### Backend (Render / Railway / Fly.io)
1. Set root directory to `apps/api`.
2. Install requirements: `pip install -r requirements.txt`.
3. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.

### Database (Supabase)
1. Apply `supabase/migrations/0001_initial_schema.sql`, `0002_rls_policies.sql`, and `0003_seed_verticals_and_demo.sql` in sequence via Supabase CLI (`supabase db push`) or SQL Editor.

## 3. Outstanding Limitations (Scheduled for Phases 2–5)

| Area | Current Phase 1 State | Planned Resolution |
|---|---|---|
| Live Data Connectors | Reddit, YouTube, RSS, and Google Trends connectors are documented & modeled in schema, operating in labeled Demo Mode without external keys. | **Phase 2:** Implement live OAuth/API workers, rate-limit backoff, and background ingestion jobs. |
| CSV Persistence | `/ingest` provides interactive CSV parsing, column mapping, preview, and duplicate detection in-browser. | **Phase 2:** Persist uploaded rows to `imported_datasets` & `raw_observations` via FastAPI + Supabase Storage. |
| Semantic Embeddings & Clustering | Provider-independent embedding interface and Jaccard/SHA-256 deduplication implemented; pgvector columns provisioned in schema. | **Phase 2/3:** Wire real embedding models (`AI_EMBEDDING_PROVIDER`) and HDBSCAN/cosine clustering over pgvector. |
| AI Research Assistant (RAG) | Grounded lexical retrieval over workspace records with strict insufficient-data guardrails. | **Phase 3:** Full pgvector semantic retrieval + structured LLM synthesis with citation verification. |
| Formatted PDF Reports | Reports export clean plain-text executive briefs with provenance and limitations. | **Phase 5:** Server-side PDF layout rendering with embedded charts via WeasyPrint or Playwright. |
| Billing & Seat Management | Subscription plan schema & UI tiers created; payment collection disabled by design. | **Phase 5:** Stripe webhooks, seat RBAC invitations, and monthly observation quota enforcement. |
