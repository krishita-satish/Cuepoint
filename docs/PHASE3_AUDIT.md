# Cuepoint — Phase 3 Pre-Implementation Repository Audit

**Audit Date:** 2026-12-01  
**Scope:** Full verification of `apps/web`, `apps/api`, `supabase/migrations`, `docs`, environment configuration, and baseline test suites prior to Phase 3 implementation.

---

## 1. What Already Works (Verified in Codebase)

- **Database Schema & RLS (`supabase/migrations/0001`–`0004`):**
  - 24 Phase 1 tables (`0001_initial_schema.sql`) with demo-honesty `CHECK` constraints (`chk_problem_demo_integrity`, `chk_trend_demo_integrity`, `chk_opportunity_demo_integrity`) and RLS enabled on all 24 tables (`0002_rls_policies.sql`).
  - Phase 2 additive migration (`0004_phase2_signal_engine.sql`) adding `observations`, `observation_duplicates`, `observation_embeddings`, `cluster_memberships`, `ingestion_jobs`, `ingestion_job_errors`, and tenant-scoped RLS.
- **FastAPI Signal Intelligence Backend (`apps/api`):**
  - `20 / 20` baseline `pytest` tests passing (`test_intelligence_api.py`, `test_phase2_signal_engine.py`, `test_schema_integrity.py`).
  - Persistent transactional SQLite store (`app/services/storage.py`) enforcing `tenant_id` scoping.
  - Real CSV preview/mapping/validation/import/dedup (`app/services/csv_ingestion.py`), normalization & URL canonicalization (`app/services/normalization.py`), SSRF/XXE-protected RSS connector (`app/services/connectors/rss.py`), official Reddit & YouTube adapters + honest `NOT_CONFIGURED` Trends adapter, local 128-dim n-gram embeddings (`app/services/embeddings.py`), and cosine density clustering (`app/services/clustering.py`).
- **Next.js Research Terminal (`apps/web`):**
  - Exact Cuepoint light (`#FAF8F4` / `#FFFFFF` / `#1D4ED8` / `#0F766E`) and dark (`#0B0D10` / `#121519` / `#4F83FF` / `#2DD4BF`) tokens, `Inter Tight` + `Inter` + report-only `Newsreader` typography, collapsible sidebar, 15 reusable components in `src/components/cuepoint/`.
  - Working Phase 2 screens: CSV Ingestion (`/ingest`), Evidence Explorer (`/evidence`), Ingestion Operations Center (`/operations`), Source Connectors (`/sources`), Editorial Trend Detail (`/demand/[id]`), plus all 18 Phase 1 routes.
  - `10 / 10` Vitest tests passing, 0 TypeScript errors, 0 ESLint errors, clean production build (`21 / 21` pages).

## 2. What Is Partially Implemented

- **Persistence Layer:** FastAPI currently writes only to local SQLite (`SignalStore`). There is no PostgreSQL / `pgvector` repository implementation or SQLite-to-PostgreSQL migration utility despite PostgreSQL migrations existing in `supabase/migrations/`.
- **Competitor Intelligence (`/competitors`):** Currently stores user-added competitors only in React component state alongside static demo profiles; lacks persistent competitor/product CRUD, CSV import, and explainable market-gap scoring linked to classified consumer problems.
- **Opportunity Radar (`/opportunities`):** Uses transparent 7-dimension scoring on demo records, but is not yet linked dynamically to live classified consumer problems, longitudinal demand stages, competitor gap assessments, or forecasts.
- **Operations Center (`/operations`):** Monitors connectors, observations, and jobs, but does not yet expose database provider health (PostgreSQL vs SQLite), AI/LLM provider health, or classification/forecast/report pipelines.

## 3. What Is Only a Placeholder or Mock

- **Ask Cuepoint (`/assistant`):** Currently performs client-side keyword lookup over static `DEMO_PROBLEMS` and `DEMO_OPPORTUNITIES`; lacks backend hybrid RAG retrieval over persisted tenant records, conversation persistence, rename/delete, citation verification against retrieved IDs, prompt-injection defense, and optional LLM provider abstraction.
- **Forecast Ledger:** Only a static `ForecastCard` placeholder exists on `/dashboard`. No forecasting baselines, immutable snapshots, `/forecasts` route, outcome evaluation metrics (MAE/RMSE/MASE/directional accuracy), or calibration status tracking exist.
- **Research Reports & PDF Export (`/reports`):** Displays a static editorial sample layout with a disabled `PDF Export (Phase 5)` button; no backend report generation, immutable evidence snapshots, report history persistence, or server-side PDF renderer exist.
- **Consumer Problem Classification & Longitudinal Demand Stages:** Clusters exist in SQLite, but no automated problem extraction/classification engine, human review workflow (accept/edit/reject/merge/split with history), or time-windowed demand-stage transition engine exist.

## 4. What Is Missing for Phase 3

1. Repository abstraction + `PostgresSignalRepository` (with `pgvector` multi-model dimension safety) + idempotent SQLite→PostgreSQL migrator.
2. Additive migration `0005_phase3_intelligence_engine.sql` with RLS on all Phase 3 tables.
3. Consumer problem classification engine + human review audit log.
4. Longitudinal demand-stage history engine (`EMERGING` / `ACCELERATING` / `MAINSTREAM` / `SATURATING` / `DECLINING` / `INSUFFICIENT_DATA`) accounting for collection-volume shifts.
5. Persistent competitor & product management + CSV import + explainable market-gap assessments.
6. Grounded Ask Cuepoint RAG backend + prompt-injection isolation + citation validator + persistent conversations + rate limiting.
7. Forecast Ledger (reproducible baselines, immutable snapshots, outcome evaluation, calibration states) + `/forecasts` and `/forecasts/[id]` pages.
8. Integrated Opportunity Intelligence combining live problems, demand stages, competitor gaps, and forecasts with Observed / Interpretation / Hypothesis separation.
9. Server-side PDF report generation with evidence snapshots, report history, and tenant-verified downloads.

## 5. Database Inconsistencies Identified

- **Embedding vector dimension mismatch risk:** `0004_phase2_signal_engine.sql` defines `observation_embeddings.embedding vector(1536)`, whereas the local Phase 2 adapter emits 128-dimensional vectors. Phase 3 must add a model-safe vector representation / dimension validation so incompatible embedding spaces (e.g., 128-dim local vs 1536-dim OpenAI) can never be mixed in similarity queries.
- **SQLite vs PostgreSQL schema drift:** SQLite `SignalStore` has tables for Phase 2 ingestion but none for Phase 3 classifications, demand history, competitors, RAG conversations, forecasts, or reports. Both backends must share a single repository contract.

## 6. Security Concerns Audited

- Phase 2 SSRF protection (`validate_external_url`), XML XXE rejection, and tenant scoping on `X-Tenant-Id` are verified working and covered by tests.
- Phase 3 introduces new threat surfaces requiring explicit controls:
  - **Prompt injection via ingested Reddit/RSS/CSV content:** Retrieved text must be strictly isolated as untrusted data and sanitized before entering any LLM or synthesis prompt.
  - **Cross-tenant RAG & PDF download leakage:** Every retrieval query and PDF download endpoint must enforce `ctx.tenant_id` ownership checks.
  - **AI endpoint abuse:** Expensive RAG/classification/report endpoints require per-tenant rate limiting and bounded input/output sizes.
  - **No secret leakage:** `DATABASE_URL`, LLM API keys, and service-role keys must remain server-only and redacted from logs.

## 7. Technical Debt to Address Before Extending

- Business logic is cleanly separated from FastAPI route handlers in Phase 2 (`app/services/*`), which should be strictly maintained in Phase 3 (`app/services/repositories/`, `classification.py`, `demand_engine.py`, `competitor_gap.py`, `rag.py`, `forecasting.py`, `opportunity_engine.py`, `reporting.py`).
- `SignalStore` in `app/services/storage.py` is imported directly by Phase 2 tests — it MUST remain backwards-compatible and extended cleanly rather than replaced destructively.

## 8. Existing Files & Modules to Extend (Not Duplicate)

- Extend `apps/api/app/services/storage.py` (keep `SignalStore` intact and wrap/extend via repository layer).
- Extend `apps/api/app/core/config.py` and `apps/api/app/core/security.py` (add rate limiter, prompt-injection sanitizer, DB provider config).
- Extend `apps/web/src/lib/signal-api.ts` (central API client for all Phase 2 + Phase 3 endpoints).
- Reuse `apps/web/src/components/cuepoint/*` and `apps/web/src/components/app-shell.tsx` (add Forecast Ledger nav link, preserve all existing routes and design tokens).
- Extend existing pages (`/problems`, `/demand`, `/competitors`, `/opportunities`, `/assistant`, `/reports`, `/operations`, `/dashboard`) rather than creating competing parallel routes.
