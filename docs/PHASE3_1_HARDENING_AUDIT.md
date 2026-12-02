# Cuepoint — Phase 3.1 Production Readiness & Hardening Audit

**Audit Date:** 2026-12-02  
**Scope:** Deep audit of `PostgresSignalRepository`, `SqlitePhase3Repository`, `repositories/__init__.py`, `data_migration.py`, migrations `0001`–`0005`, `llm_provider.py`, `security.py`, Phase 3 routers, and frontend data loading.

---

## 1. Current Persistence Support Matrix (Pre-Hardening Audit)

| Entity / Operation | `SqlitePhase3Repository` | `PostgresSignalRepository` (Before 3.1) | Gap Identified |
|---|---|---|---|
| `health()` / DB probe | Implemented | Implemented | None |
| `observation_embedding_vectors` upsert & similarity search | Implemented (cosine fallback) | Implemented (`pgvector <=>`) | Needs live/mocked verification & space isolation tests |
| `problem_classifications` CRUD | Implemented | **MISSING** | Must implement full tenant-scoped Postgres CRUD |
| `classification_reviews` audit history | Implemented | **MISSING** | Must implement transactional update + review insert |
| `demand_stage_history` append & query | Implemented | **MISSING** | Must implement Postgres insert & subject filtering |
| `competitor_offerings` CRUD & category filter | Implemented | **MISSING** | Must implement Postgres insert, filter & archive/delete |
| `market_gap_assessments` CRUD & join | Implemented | **MISSING** | Must implement Postgres insert & joined read |
| `research_conversations` create/list/rename/delete | Implemented | **MISSING** | Must align table schema & implement Postgres CRUD |
| `research_messages` & `research_citations` | Implemented | **MISSING** | Must implement transactional message + citation persistence |
| `forecasts`, `forecast_snapshots`, `forecast_evaluations` | Implemented | **MISSING** | Must implement immutable snapshot + evaluation writes |
| `research_reports` & `report_evidence_snapshots` | Implemented | **MISSING** | Must implement snapshot insert & tenant-scoped reads |
| `audit_logs` write & query | Write only (no read API) | **MISSING** | Must implement Postgres write/read & tenant-scoped endpoint |

## 2. Critical Architectural & Integration Gaps Identified

1. **Inconsistent DB Provider Selection (`apps/api/app/services/repositories/__init__.py`):**
   - `get_phase3_repository()` always returned `SqlitePhase3Repository` regardless of `DB_PROVIDER=postgres` and `DATABASE_URL`, creating a split-brain risk where `health()` reported PostgreSQL while Phase 3 endpoints silently read/wrote SQLite.
   - **Remediation:** Route `get_phase3_repository()` deterministically through `settings.active_db_backend` so when PostgreSQL is configured, EVERY Phase 3 repository call targets `PostgresSignalRepository` (and raises an explicit `503 Service Unavailable` if `DB_PROVIDER=postgres` is forced without a reachable Postgres server — never silently falling back to SQLite).

2. **Migration Schema Alignment Gaps (`0001`–`0005`):**
   - `0005_phase3_intelligence_engine.sql` linked `research_messages.conversation_id` to Phase 1's `ai_research_conversations(id)` (which requires `user_id UUID REFERENCES auth.users(id)`), whereas service-layer API calls with local/tenant `user_id` strings or migrated SQLite conversations need clean compatibility.
   - `0001`'s `research_reports` uses `organization_id` and `created_by UUID`, whereas Phase 3 snapshots reference `tenant_id` and string actor IDs, and `0005`'s `problem_classifications` lacks an `archived_at` soft-archive column and `competitor_offerings` lacks an `archived_at` column.
   - **Remediation:** Add non-breaking additive migration `0006_phase3_1_hardening.sql` adding `research_conversations` (with RLS), `api_rate_limit_buckets` (optional shared DB rate limiting with RLS), `archived_at` columns for safe archival, and aligning `research_reports` / `research_messages` columns for seamless PostgreSQL CRUD parity without destroying any `0001`–`0005` tables.

3. **Incomplete SQLite → PostgreSQL Migrator (`data_migration.py`):**
   - Previously migrated only 4 Phase 2 tables (`datasets`, `observations`, `observation_duplicates`, `ingestion_jobs`), omitting embeddings, clusters, cluster memberships, classifications, reviews, demand history, competitor offerings, market gaps, conversations, messages, citations, forecasts, snapshots, evaluations, reports, report snapshots, and audit logs.
   - **Remediation:** Expand `migrate_sqlite_to_postgres()` to migrate ALL 18 Phase 2 + Phase 3 tables in strict FK dependency order, supporting dry-run, repeat idempotent runs, partial failure continuation, interrupted-run recovery, and preserving SQLite read-only.

4. **LLM Provider Abstraction Gaps (`llm_provider.py`):**
   - `OllamaJSONProvider` was referenced in `.env.example` (`AI_PROVIDER=ollama`) but not yet implemented in `llm_provider.py`.
   - `OpenAIJSONProvider` and `AnthropicJSONProvider` lacked bounded retry/backoff on transient `429`/`5xx`/timeout errors and explicit secret redaction on raised error messages.

5. **Single-Process In-Memory Rate Limiting & Job Hardening (`security.py`, `storage.py`):**
   - `SlidingWindowRateLimiter` was single-process in-memory only.
   - **Remediation:** Introduce a pluggable `RateLimiterBackend` interface keeping `InMemoryRateLimiter` as default while adding an optional DB-backed shared rate limiter (`SqliteSharedRateLimiter` / `PostgresRateLimiter`) — zero mandatory Redis dependency. Add job timeout/stale-lock recovery and duplicate-execution idempotency guards.

6. **External Services Environment Audit:**
   - Verified `DATABASE_URL`, `TEST_DATABASE_URL`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and `NEXT_PUBLIC_SUPABASE_URL` are unset in this local environment (`psql` client exists locally, no running Postgres DSN configured).
   - Live staging PostgreSQL + pgvector tests will therefore be authored as a runnable `pytest` integration suite (`tests/test_postgres_integration.py`) that executes automatically when `TEST_DATABASE_URL` is supplied and reports `SKIPPED (external database not configured)` truthfully otherwise, complemented by unconditional SQL-parity & mocked-driver unit tests.
