# Cuepoint — Phase 3 Architecture

## 1. End-to-End Intelligence Flow

```text
[CSV Uploads | RSS/Atom (SSRF-safe) | Reddit API | YouTube API]
                                │
                                ▼
       [Normalization -> Exact/Near Dedup -> Embeddings -> Clusters]
                                │
       ┌────────────────────────┼────────────────────────┐
       ▼                        ▼                        ▼
[Problem Classifier]   [Demand Stage Engine]   [Competitor & Market Gap]
  + Human Review         + Bias Adjustment       + Honest Evidence Labels
       └────────────────────────┬────────────────────────┘
                                ▼
       ┌────────────────────────┼────────────────────────┐
       ▼                        ▼                        ▼
[Integrated Opportunities] [Ask Cuepoint RAG]     [Forecast Ledger]
 (Observed / Interp /      (Hybrid Retrieval +    (Immutable Snapshots +
  Hypothesis / Next)        Citation Verifier +    MAE/RMSE/MASE Eval)
                            Injection Guard)
                                │
                                ▼
           [Evidence-Backed Reports + Server-Side PDF Export]
```

## 2. Dual-Backend Persistence Architecture

- **Production Provider (`PostgresSignalRepository`)**: Parameterized `psycopg` SQL against Supabase PostgreSQL + `pgvector` (`observation_embedding_vectors`). Every similarity query enforces `tenant_id`, `model_name`, `model_version`, and `dimensions` matching (`chk_embedding_dim_match`) so incompatible vector spaces are never mixed.
- **Local Development & Test Provider (`SqlitePhase3Repository`)**: Extends Phase 2 `SignalStore` cleanly in local SQLite (`apps/api/data/cuepoint.db`) with exact cosine fallback and full tenant isolation — enabling zero-cost local execution without requiring external credentials.
- **Truthful Reporting (`GET /api/v1/system/health`)**: Never claims SQLite is PostgreSQL or that local records have synced to Supabase.

## 3. Modular FastAPI Service Boundaries

- `app/services/repositories/` (`base.py`, `sqlite_phase3.py`, `postgres_repo.py`, `__init__.py`)
- `app/services/data_migration.py` (idempotent SQLite → PostgreSQL migrator)
- `app/services/ai/llm_provider.py` (provider-independent LLM abstraction)
- `app/services/classification.py` (13-dimension problem extraction + human review)
- `app/services/demand_engine.py` (longitudinal stage classification + bias adjustment)
- `app/services/competitor_gap.py` (competitor offerings + explainable gap scoring)
- `app/services/rag.py` (hybrid RAG, citation verification, prompt-injection defense)
- `app/services/forecasting.py` (reproducible baselines, immutable snapshots, MAE/RMSE/MASE)
- `app/services/opportunity_engine.py` (Observed / Interpretation / Hypothesis synthesis)
- `app/services/reporting.py` (7 report types, immutable snapshots, `fpdf2` PDF renderer)
- `app/routers/phase3.py` (typed, rate-limited, tenant-scoped endpoints)
