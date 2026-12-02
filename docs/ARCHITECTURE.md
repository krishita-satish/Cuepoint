# Meridian Technical Architecture & Phased Implementation Plan

## 1. Architectural Overview

Meridian separates **user-facing workspace workflows** (`apps/web`, Next.js App Router) from **analytical intelligence pipelines** (`apps/api`, Python FastAPI) and **multi-tenant relational + vector storage** (`supabase/`, PostgreSQL + Row Level Security).

```text
[Permitted Sources: Reddit API | YouTube API | RSS | Customer CSV]
                           │
                           ▼
             [FastAPI Ingestion & Pipeline]
   RAW → NORMALIZE → DEDUPLICATE → CLASSIFY → CLUSTER → SCORE
                           │
                           ▼
        [Supabase PostgreSQL + RLS + Provenance Ledger]
                           │
                           ▼
   [Next.js Intelligence Terminal + Evidence-Linked Views]
```

## 2. Multi-Vertical Extensibility

Industries and product categories are first-class relational records (`industries`, `product_categories`) with JSONB taxonomy schemas (`classification_taxonomy`). Phase 1 ships **Fashion & Streetwear** and **Beauty & Skincare** as primary verticals, plus **Lifestyle & Consumer Products** taxonomy support, allowing new verticals to be onboarded via database configuration without rewriting the core scoring or clustering pipelines.

## 3. Data Provenance & Honesty Contract

Every analytical entity (`raw_observations`, `normalized_observations`, `consumer_problems`, `trend_signals`, `competitor_profiles`, `product_opportunities`, `evidence_references`) carries:
- `data_origin`: `'demo_seed' | 'csv_upload' | 'api_connector' | 'manual_validation'`
- `is_demo`: `BOOLEAN NOT NULL DEFAULT false`
- `verification_status`: `'demonstration' | 'unverified_signal' | 'corroborated' | 'validated_commercial'`

Application invariants (enforced via DB constraints, Pydantic validators, and automated tests):
1. A record with `is_demo = true` **cannot** have `verification_status = 'corroborated'` or `'validated_commercial'`.
2. Raw mention count (`raw_mention_count`) and deduplicated independent observation count (`independent_observation_count`) are tracked separately so duplicate posts never inflate problem severity.
3. Emerging demand signals explicitly separate `attention`, `interest`, `purchase_intention`, and `verified_purchase` layers.

## 4. Transparent Opportunity Scoring Formula

Every opportunity score (`0–100`) is deterministically computed from 7 auditable dimensions (`0–100` each):

| Dimension | Default Weight | What It Measures |
|---|---:|---|
| Problem Recurrence | 0.20 | Independent deduplicated occurrences over time |
| Evidence Quality | 0.18 | Source diversity, detail richness, specificity of pain |
| Demand Momentum | 0.16 | Directional slope across longitudinal time buckets |
| Competitive Whitespace | 0.15 | Unaddressed gaps across tracked competitor products |
| Commercial Relevance | 0.12 | Alignment with organization vertical, category, and geo |
| Feasibility | 0.10 | Technical/formulation/manufacturing practicality |
| Data Coverage | 0.09 | Breadth of sample across geographies and channels |

Total score = weighted sum rounded to 1 decimal place. No synthetic TAM, revenue projections, or fabricated willingness-to-pay numbers are ever generated.

## 5. Multi-Tenant Security (Row Level Security)

- Shared reference catalogs (`industries`, `product_categories`, `subscription_plans`) are read-only for authenticated users.
- Organization-owned tables (`organizations`, `imported_datasets`, `competitor_profiles`, `saved_opportunities`, `validation_experiments`, `validation_results`, `ai_research_conversations`, `research_reports`) are strictly scoped via `organization_id IN (SELECT public.user_organization_ids())`.
- Shared market intelligence tables (`consumer_problems`, `product_opportunities`, `trend_signals`, `evidence_references`) support either `organization_id IS NULL` (platform/demo catalog records) OR `organization_id` matching the member's organization.

---

## 6. Phase 4 Validation Lab Architecture

Phase 4 extends Cuepoint with a complete commercial validation layer (`0007_phase4_validation_lab.sql`, 19 RLS-protected tenant tables) persisted identically across local SQLite (`SqliteValidationRepository`) and PostgreSQL/Supabase (`PostgresValidationRepository`) behind the unified `ValidationRepository` protocol.

### Validation Evidence Provenance Hierarchy

Every validation record carries explicit provenance and is never silently upgraded:
`OBSERVED` | `USER_SUBMITTED` | `EXPERIMENTAL` | `INFERRED` | `HYPOTHESIS` | `VALIDATED`.

### Analytical & Decision Pipeline

1. **Opportunity Bootstrap:** Opens any Phase 3 integrated opportunity or Phase 1 catalog opportunity directly into `/validation/[opportunityId]` without re-entering context.
2. **Primary Research Modules:** 10-type Experiment Builder, Lightweight Shareable Landing-Page & Waitlist Experiments (`/lp/[slug]`), Neutral Customer Interview Workspace (with leading-question linting & CSV I/O), 9-type Shareable Survey Builder (`/s/[slug]`), and Van Westendorp / Gabor-Granger Willingness-to-Pay Lab (strictly zero payment-card storage).
3. **Contradiction & Bias Detector:** Surfaces disconfirming evidence, repeat-participant bias, segment concentration, low conversion, and hypothetical-only WTP warnings (*"What could prove this opportunity wrong?"*).
4. **7-Dimension Validation Scoring & 9-Gate Decision Engine:** Separate from the Opportunity Score (`docs/VALIDATION_SCORING_METHODOLOGY.md`). Missing dimensions remain `INSUFFICIENT_DATA`, hypothetical WTP caps at `45/100`, and promotion to `VALIDATED` is gated with an immutable `validation_decisions` audit ledger.
5. **Grounded Validation Assistant & 16-Section PDF Reports:** Reuses Cuepoint's prompt-injection defense, rate limiter, SHA-256 report snapshots, and `fpdf2` PDF engine.
