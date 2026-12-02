# Cuepoint — Phase 3 & 3.1 Testing & Verification Guide

All commands below are written for **Windows PowerShell**.

---

## 1. Automated Backend Suite (Zero External Credentials Required)

```powershell
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
.\.venv\Scripts\pytest.exe -v
```

Suites executed:
- `tests/test_intelligence_api.py` (8 tests — Phase 1 scoring, provenance, demo integrity, dedup)
- `tests/test_schema_integrity.py` (4 tests — 24 Phase 1 tables, RLS, constraints, `.env.example` secret scan)
- `tests/test_phase2_signal_engine.py` (8 tests — normalization, CSV import, tenant isolation, SSRF, RSS/connectors, clustering, `0004` RLS)
- `tests/test_phase3_intelligence.py` (9 tests — vector dims, migration idempotency, classification review, demand stages, competitors/gaps, RAG citations & prompt injection, forecasts & calibration, reports/PDF, `0005` RLS)
- `tests/test_phase3_1_hardening.py` (7 tests — mocked-driver `PostgresSignalRepository` full CRUD parity, `DB_PROVIDER=postgres` HTTP 503 enforcement, full 22-table migration + partial failure + resume, `0006` schema & RLS, Ollama/OpenAI/Anthropic retries & secret redaction, cross-tenant sweep + archival + audit logs, memory/SQLite/Postgres rate limiters + job idempotency & stale timeout recovery)
- `tests/test_postgres_integration.py` (3 live staging PostgreSQL/pgvector tests — skipped cleanly when `TEST_DATABASE_URL` is unset)

---

## 2. Live Staging PostgreSQL & pgvector Verification

When a staging PostgreSQL 15+ / Supabase instance with `pgvector` is available:

```powershell
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
$env:TEST_DATABASE_URL = "postgresql://user:password@host:5432/cuepoint_staging"
.\.venv\Scripts\pytest.exe tests\test_postgres_integration.py -v
```

This applies migrations `0001`–`0006`, verifies `pgvector` availability, inserts both 128-dim local and 1536-dim OpenAI vectors into `observation_embedding_vectors`, confirms incompatible dimensions raise `EmbeddingSpaceError`, validates cosine similarity ranking and cross-tenant isolation, and executes a real PostgreSQL classification/review/archive round-trip.

---

## 3. Automated Frontend Suite, Typecheck, Lint & Production Build

```powershell
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\web
npm test
npx tsc --noEmit
npm run lint
npm run build
```

Frontend Vitest suites:
- `src/test/intelligence.test.tsx` (6 tests — Phase 1 regression)
- `src/test/phase2.test.tsx` (4 tests — Phase 2 CSV/Evidence/Operations regression)
- `src/test/phase3.test.tsx` (4 tests — Phase 3 Problems/Competitors/Ask Cuepoint/Forecasts/Reports)
- `src/test/phase3_1.test.tsx` (4 tests — `401` permission-denied & Bearer forwarding, `503` service-unavailable error alert, live classification archive, Operations rate-limiter & audit-log rendering)
