# Cuepoint — SQLite to PostgreSQL Data Migration & Verification Guide (Phase 3.1)

`apps/api/app/services/data_migration.py` migrates **all 22 Phase 2 and Phase 3 tables** from local SQLite (`data/cuepoint.db`) to Supabase / PostgreSQL in strict foreign-key dependency order while opening SQLite strictly **read-only (`mode=ro`)** — never modifying or deleting your local database file.

---

## Migrated Tables (Strict FK Order)

1. `datasets` → `public.imported_datasets`
2. `observations` → `public.observations`
3. `observation_duplicates` → `public.observation_duplicates`
4. `observation_embeddings` → `public.observation_embedding_vectors` *(validates vector length matches declared dimensions)*
5. `clusters` → `public.signal_clusters`
6. `cluster_memberships` → `public.cluster_memberships`
7. `ingestion_jobs` → `public.ingestion_jobs`
8. `ingestion_job_errors` → `public.ingestion_job_errors`
9. `problem_classifications` → `public.problem_classifications`
10. `classification_reviews` → `public.classification_reviews`
11. `demand_stage_history` → `public.demand_stage_history`
12. `competitor_offerings` → `public.competitor_offerings`
13. `market_gap_assessments` → `public.market_gap_assessments`
14. `research_conversations` → `public.research_conversations`
15. `research_messages` → `public.research_messages`
16. `research_citations` → `public.research_citations`
17. `forecasts` → `public.forecasts`
18. `forecast_snapshots` → `public.forecast_snapshots`
19. `forecast_evaluations` → `public.forecast_evaluations`
20. `research_reports` → `public.research_reports`
21. `report_evidence_snapshots` → `public.report_evidence_snapshots`
22. `audit_logs` → `public.audit_logs`

---

## Step-by-Step Windows PowerShell Procedure

### 1. Apply Schema Migrations (`0001`–`0006`)
Ensure all 6 migrations have been applied to the target PostgreSQL database before running the migrator.

### 2. Run Dry-Run First (Validates All Rows & Vector Dimensions Without Writing)
```powershell
cd C:\Users\Krishita\.gemini\antigravity\scratch\meridian-intel\apps\api
.\.venv\Scripts\python.exe -m app.services.data_migration `
  --sqlite .\data\cuepoint.db `
  --dry-run
```
Verify `"total_failed": 0` and `"sqlite_preserved": true` in the printed JSON summary.

### 3. Execute Live Idempotent Migration with Checkpoint File
```powershell
$env:DATABASE_URL = "postgresql://postgres:YOUR_PASSWORD@db.YOUR_PROJECT.supabase.co:5432/postgres"
.\.venv\Scripts\python.exe -m app.services.data_migration `
  --sqlite .\data\cuepoint.db `
  --checkpoint .\data\migration_checkpoint.json
```

### 4. Recovery from Partial Failure or Interrupted Runs
- Every insert uses `ON CONFLICT (...) DO NOTHING` with deterministic UUIDv5 mapping (`deterministic_uuid`), so re-running the exact same command skips already-migrated rows and inserts only missing or previously failed rows.
- Per-row errors (for example, corrupted vector dimensions or transient locks) are recorded in `summary.failures` without aborting remaining tables.
- Re-run the command once the transient issue is resolved and verify `"total_migrated": 0` and `"total_failed": 0` on a confirmation pass.

### 5. Post-Migration Verification Query (PostgreSQL)
```sql
SELECT 'observations' AS tbl, COUNT(*) FROM public.observations
UNION ALL SELECT 'observation_embedding_vectors', COUNT(*) FROM public.observation_embedding_vectors
UNION ALL SELECT 'problem_classifications', COUNT(*) FROM public.problem_classifications
UNION ALL SELECT 'competitor_offerings', COUNT(*) FROM public.competitor_offerings
UNION ALL SELECT 'research_conversations', COUNT(*) FROM public.research_conversations
UNION ALL SELECT 'forecasts', COUNT(*) FROM public.forecasts
UNION ALL SELECT 'research_reports', COUNT(*) FROM public.research_reports
UNION ALL SELECT 'audit_logs', COUNT(*) FROM public.audit_logs;
```
