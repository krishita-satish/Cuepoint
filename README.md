# Cuepoint — Evidence for what's next.

> **"See the shift before the market does."**

Cuepoint is an evidence-first **Consumer & Product Opportunity Intelligence Platform** that moves teams cleanly from:

**Raw consumer evidence → recurring problem → demand trajectory → competitor gap → product opportunity → grounded research answer → immutable forecast → measurable outcome → PDF report.**

---

## Implemented Capabilities (Phases 1–3.1)

- **Phase 1 Foundation (Preserved):** 24-table Supabase schema + RLS (`0001`–`0003`), Supabase Auth + local demo session, 4-step Onboarding, Consumer Insights, Opportunity Radar (7-dimension explainable score), Saved Research, and Settings.
- **Phase 2 Signal Engine (Preserved):** Canonical observations (`0004`), persistent CSV upload/column-mapping/validation/dedup (`/ingest`), SSRF-protected RSS/Atom + official Reddit & YouTube + honest `NOT CONFIGURED` Trends connectors (`/sources`), local 128-dim embeddings & traceable semantic clustering, Evidence Explorer (`/evidence`), and Ingestion Operations Center (`/operations`).
- **Phase 3 Intelligence Engine + Phase 3.1 Production Hardening:**
  - **Full PostgreSQL CRUD Parity (`0005` + `0006`):** `PostgresSignalRepository` and `SqlitePhase3Repository` share a single `Phase3Repository` contract across all 14+ intelligence entities (classifications, review history, demand stages, competitors, market gaps, conversations, messages, citations, forecasts, snapshots, evaluations, reports, report snapshots, audit logs), safe archival (`archived_at`), pagination, strict tenant scoping, and consistent provider routing (never silently falling back to SQLite when `DB_PROVIDER=postgres` is set without `DATABASE_URL`).
  - **Full 22-Table SQLite → PostgreSQL Migrator (`app/services/data_migration.py`):** Read-only SQLite access, FK-ordered migration across every Phase 2 & Phase 3 table, vector dimension validation, dry-run mode, idempotent repeat runs, partial-failure continuation, and checkpoint-based resume.
  - **Hardened LLM Abstraction:** `deterministic` (zero-cost default), `ollama` (self-hosted), `openai`, and `anthropic` with bounded retries on `429`/5xx/timeouts, strict JSON object parsing, and secret redaction on all errors.
  - **Zero-Redis Pluggable Rate Limiting & Job Hardening:** `RATE_LIMIT_BACKEND=memory | sqlite | postgres` (`public.api_rate_limit_buckets`), atomic idempotent ingestion jobs, and automatic stale-job timeout recovery.
  - **Frontend Integration & Audit Trail:** Explicit `401`/`403`/`503` error alerts, optional runtime session Bearer token forwarding (never in `NEXT_PUBLIC_*`), safe Archive actions for classifications & competitor offerings, and workspace audit trail on `/operations`.
- **Phase 4 Validation Lab (Implemented):**
  - **Dedicated Opportunity Validation Workspaces (`/validation`, `/validation/[opportunityId]`):** Launch directly from Opportunity Radar without re-entering context; track Problem, Demand, Solution, Competitive, Willingness-to-Pay, and Feasibility validation in one workspace.
  - **Experiment Builder & Shareable Public Tests (`/experiments`, `/surveys`, `/s/[slug]`, `/lp/[slug]`):** 10 experiment types, 9-type shareable surveys (rate-limited, honeypot spam protection, zero tenant leakage), and lightweight concept landing-page waitlist tests with external campaign CSV import.
  - **Customer Interviews & Pricing/WTP Lab (`/interviews`, `/pricing`):** Neutral interview templates, leading-question linting, repeat-participant deduplication, CSV import/export, Van Westendorp & Gabor-Granger analytics, hypothetical-vs-purchase separation, and Luhn payment-card blocking.
  - **7-Dimension Validation Scoring, Contradiction Detection & 9-Gate Decision Ledger (`/evidence`, `/reports`):** Missing evidence stays `INSUFFICIENT_DATA`, hypothetical WTP caps at `45/100`, *"What could prove this opportunity wrong?"* bias warnings, gated `VALIDATED` promotion with immutable decision history, grounded Validation Assistant, and 5 new 16-section PDF validation report types (`0007_phase4_validation_lab.sql`, full SQLite & PostgreSQL parity).

---

## Quick Start on Windows (PowerShell — Zero Paid Keys Required)

### 1. Local SQLite Mode (Default)
```powershell
# Terminal 1 — FastAPI Backend (http://localhost:8000)
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# Terminal 2 — Next.js Intelligence Terminal (http://localhost:3000)
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\web
npm install
npm run dev
```

### 2. Optional Remote Supabase / PostgreSQL + pgvector Mode
```powershell
# Apply migrations 0001 through 0006 in order
$env:DATABASE_URL = "postgresql://postgres:YOUR_PASSWORD@db.YOUR_PROJECT.supabase.co:5432/postgres"
foreach ($mig in Get-ChildItem C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\supabase\migrations\000*.sql | Sort-Object Name) {
  & "C:\Program Files\PostgreSQL\17\bin\psql.exe" $env:DATABASE_URL -v ON_ERROR_STOP=1 -f $mig.FullName
}

# Run backend against PostgreSQL with shared PostgreSQL rate limiting
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
$env:DB_PROVIDER = "postgres"
$env:RATE_LIMIT_BACKEND = "postgres"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. Run Complete Regression & Integration Suites
```powershell
# Backend (Phase 1 + Phase 2 + Phase 3 + Phase 3.1)
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
.\.venv\Scripts\pytest.exe -v

# Optional live PostgreSQL + pgvector staging integration tests
$env:TEST_DATABASE_URL = "postgresql://user:pass@host:5432/cuepoint_staging"
.\.venv\Scripts\pytest.exe tests\test_postgres_integration.py -v

# Frontend (Vitest + TypeScript + ESLint + Production Build)
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\web
npm test
npx tsc --noEmit
npm run lint
npm run build
```

---

## Documentation Index

- [docs/PHASE4_AUDIT.md](docs/PHASE4_AUDIT.md) — Phase 4 pre-implementation audit
- [docs/VALIDATION_SCORING_METHODOLOGY.md](docs/VALIDATION_SCORING_METHODOLOGY.md) — Transparent 7-dimension Validation Score & 9-gate promotion rules
- [docs/PHASE4_FINAL_REPORT.md](docs/PHASE4_FINAL_REPORT.md) — Phase 4 Validation Lab report & beginner local walkthrough
- [docs/PHASE3_1_HARDENING_AUDIT.md](docs/PHASE3_1_HARDENING_AUDIT.md) — Phase 3.1 pre-hardening repository & parity audit
- [docs/PHASE3_1_FINAL_REPORT.md](docs/PHASE3_1_FINAL_REPORT.md) — Phase 3.1 production readiness & verification report
- [docs/PHASE3_ARCHITECTURE.md](docs/PHASE3_ARCHITECTURE.md) — End-to-end intelligence & dual-DB architecture
- [docs/PHASE3_SETUP.md](docs/PHASE3_SETUP.md) — Local SQLite, Supabase/pgvector, Ollama/OpenAI/Anthropic & connector setup
- [docs/PHASE3_DATA_MIGRATION.md](docs/PHASE3_DATA_MIGRATION.md) — Safe idempotent 22-table SQLite → PostgreSQL migration & verification
- [docs/PHASE3_AI_AND_FORECAST_METHODOLOGY.md](docs/PHASE3_AI_AND_FORECAST_METHODOLOGY.md) — Classification, RAG citation verification & forecast calibration rules
- [docs/PHASE3_TESTING.md](docs/PHASE3_TESTING.md) — Automated suites & staging external-service test procedures
