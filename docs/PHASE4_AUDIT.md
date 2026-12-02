# Cuepoint — Phase 4 Validation Lab Pre-Implementation Audit

**Date:** 2026-12-02  
**Repository:** `C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel`

---

## 1. What Already Exists (Phases 1–3.1)

| Layer | Verified Implementation |
|---|---|
| **PostgreSQL Migrations (`0001`–`0006`)** | 24 Phase 1 tables (`0001`), RLS policies (`0002`), demo seed (`0003`), 6 Phase 2 canonical signal/ingestion tables (`0004`), 13 Phase 3 intelligence tables (`0005`), and Phase 3.1 parity/hardening migration (`0006` — `research_conversations`, `signal_clusters`, `api_rate_limit_buckets`, archival columns, expanded `research_reports` check constraint). |
| **Backend Repositories (`apps/api/app/services/repositories/`)** | Unified `Phase3Repository` protocol implemented by both `SqlitePhase3Repository` (local zero-cost fallback) and `PostgresSignalRepository` (PostgreSQL + pgvector CRUD parity), routed consistently by `get_phase3_repository()` without silent fallback when `DB_PROVIDER=postgres`. |
| **Intelligence Services (`apps/api/app/services/`)** | Problem classification (`classification.py`), longitudinal demand stages (`demand_engine.py`), competitor offerings & market gaps (`competitor_gap.py`), integrated opportunity synthesis (`opportunity_engine.py`), Ask Cuepoint grounded RAG with citation verification & prompt-injection defense (`rag.py`), immutable Forecast Ledger (`forecasting.py`), and evidence-snapshot server-side PDF reports via `fpdf2` (`reporting.py`). |
| **Security & Infrastructure** | `TenantContext` + Bearer auth (`API_AUTH_TOKEN`), SSRF protection, secret redaction, prompt-injection sanitization, pluggable rate limiter (`memory | sqlite | postgres` — zero Redis required), and hardened background jobs. |
| **Frontend (`apps/web/`)** | Next.js 15.5.29 App Router with Cuepoint editorial light/dark design tokens, `AppShell` navigation (including existing `/validation` link in "Research & Validation"), Opportunity Radar (`/opportunities`, `/opportunities/[id]`), Problems, Demand, Competitors, Ask Cuepoint, Forecast Ledger, Reports, Evidence Explorer, and Operations Center. |

---

## 2. What Can Be Reused Directly

1. **Opportunity & Intelligence Data:** `build_integrated_opportunities()` (`opportunity_engine.py`), `list_classifications()`, `list_demand_history()`, `list_competitor_offerings()`, `list_market_gaps()`, and Phase 1 `DEMO_OPPORTUNITIES` so users can open **any** live or demo opportunity from Opportunity Radar and start validating without re-entering context.
2. **Ask Cuepoint RAG Engine (`rag.py`):** Reuse `ask_cuepoint()`, citation verification, `sanitize_untrusted_evidence()`, and AI rate limiting; extend with validation-specific research modes (`validation_experiment_design`, `validation_pricing_analysis`, `validation_decision_review`, `validation_contradiction_check`) and retrieval over persisted validation projects, experiments, interviews, surveys, pricing tests, and contradictions.
3. **PDF Reporting Pipeline (`reporting.py`):** Reuse `CuepointPDF`, SHA-256 immutable evidence snapshots (`report_evidence_snapshots`), and tenant-verified PDF export; add the 5 Phase 4 validation report types with full 16-section coverage.
4. **Rate Limiter & Auth (`security.py`):** Reuse `get_rate_limiter()` to protect public survey submission & landing-page tracking endpoints against spam/abuse without adding Redis.
5. **Dual Persistence Pattern:** Follow the exact Phase 3.1 `Protocol` + `Sqlite*Repository` + `Postgres*Repository` + consistent factory pattern so **every** Phase 4 entity works in both local SQLite and PostgreSQL/Supabase from day one.

---

## 3. What Needs Extending vs. What Is Missing

- **Current `/validation` Page:** Currently a single-page Phase 1 form backed only by React local `useState` and `DEMO_OPPORTUNITIES` — no backend persistence, no multi-page workspace, no experiments lifecycle, no interviews, no shareable surveys, no landing-page tracking, no Van Westendorp / Gabor-Granger pricing analytics, no separate 7-dimension Validation Scoring Engine, no Contradiction/Bias detector, and no immutable Validation Decision audit ledger.
- **Database Schema Collision Risk (Critical Audit Finding):**
  - `0001_initial_schema.sql` already defines two Phase 1 tables named `public.validation_experiments` (FK to `product_opportunities`) and `public.validation_results`.
  - **Resolution:** Preserve `0001` tables completely untouched for Phase 1 backward compatibility! Create clean additive Phase 4 tables in `supabase/migrations/0007_phase4_validation_lab.sql` (`validation_projects`, `validation_hypotheses`, `val_experiments`, `val_experiment_results`, `interview_participants`, `customer_interviews`, `interview_responses`, `validation_surveys`, `survey_questions`, `survey_responses`, `landing_page_experiments`, `landing_page_events`, `waitlist_registrations`, `pricing_experiments`, `pricing_responses`, `validation_assessments`, `validation_evidence_links`, `validation_decisions`, `validation_audit_logs`) with strict `tenant_id` scoping, RLS, and indexes.
  - Also expand `research_reports_report_type_check` in `0007` to include the 5 new validation report types (`opportunity_validation`, `customer_research`, `experiment_results`, `willingness_to_pay`, `market_validation_summary`).
- **Public Endpoint Security Risks:**
  - Shareable surveys (`/api/v1/public/surveys/{slug}/submit`, `/s/[slug]`) and landing-page experiments (`/api/v1/public/landing-pages/{slug}/event`, `/lp/[slug]`) are unauthenticated by design.
  - **Controls Required:** Strict slug format validation, public-only DTOs that NEVER expose `tenant_id`, internal IDs, or private survey responses, dedicated rate limiting (`public_survey`, `public_lp`), honeypot anti-spam field, explicit payload size/value bounds, privacy-minimized visitor hashing (no raw IP storage), and explicit prohibition on collecting or storing payment card numbers.

---

## 4. Phase 3.1 Honesty Note

As documented in `docs/PHASE3_1_FINAL_REPORT.md`, live remote PostgreSQL/Supabase execution remains `IMPLEMENTED — EXTERNAL CONFIGURATION REQUIRED` because `DATABASE_URL` and `TEST_DATABASE_URL` are not provisioned on this local Windows machine. Phase 4 will therefore provide full `PostgresValidationRepository` parity + mocked-driver PostgreSQL unit tests AND extend `tests/test_postgres_integration.py` for live staging execution when `TEST_DATABASE_URL` is supplied, without claiming live remote PostgreSQL verification locally.
