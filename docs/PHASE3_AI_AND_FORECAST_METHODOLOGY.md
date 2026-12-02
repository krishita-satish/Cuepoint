# Cuepoint — Phase 3 AI, Classification, RAG & Forecasting Methodology

## 1. Consumer Problem Classification (`app/services/classification.py`)

- **13 Structured Dimensions:** Industry/category, consumer problem, consumer need, severity, frequency, recurrence summary, emotional intensity, existing workaround, unmet need, explicit purchase/switching intent, customer segment, geography, and commercial relevance.
- **Strict Grounding:** Pydantic validation automatically downgrades any classification with zero `supporting_observation_ids` to `confidence_label = "unsupported"`. Purchase intent is flagged ONLY when explicit buying/switching wording appears in evidence — never inferred from generic dissatisfaction.
- **Human Review Audit:** Accepting, editing, rejecting, merging, splitting, or marking insufficient evidence appends an immutable entry in `classification_reviews` while preserving `original_machine_payload`.

## 2. Longitudinal Demand-Stage Classification (`app/services/demand_engine.py`)

- **Stages:** `EMERGING`, `ACCELERATING`, `MAINSTREAM`, `SATURATING`, `DECLINING`, `INSUFFICIENT_DATA`.
- **Collection-Bias Adjustment:** Each subject's period count is normalized against total tenant collection volume per period (`normalized_share = count / tenant_total`) so adding a new data connector does not masquerade as organic demand growth.
- **Insufficient-Data Floor:** Subjects with fewer than `min_buckets` (default `3`) periods or `min_observations` (default `4`) return `INSUFFICIENT_DATA` with exact missing-data diagnostics.

## 3. Grounded Ask Cuepoint RAG & Prompt-Injection Defense (`app/services/rag.py`)

- **Hybrid Retrieval:** Tenant-scoped cosine vector similarity (`0.55`) blended with lexical token overlap (`0.45`) across observations, clusters, classifications, demand history, competitor offerings, and forecasts.
- **Citation Verification:** Every citation ID returned by an LLM is checked against the authorized retrieved evidence dictionary. Any hallucinated or unresolvable ID is stripped and repaired before display.
- **Untrusted Data Isolation:** All retrieved text passes through `sanitize_untrusted_evidence()` to neutralize directive patterns (`ignore previous instructions`, `reveal API key`, `DROP TABLE`, `<system>` tags). Direct injection queries are blocked before retrieval.

## 4. Forecast Ledger & Outcome Evaluation (`app/services/forecasting.py`)

- **Reproducible Baselines:** `moving_average` (3-period comparison baseline), `exponential_smoothing` (`alpha = 0.5`), `linear_trend` (OLS), and `seasonal_naive` (only when `>= 6` historical periods exist).
- **Immutability:** Every forecast writes a SHA-256 hashed snapshot to `forecast_snapshots` before outcomes are known; subsequent evaluations never overwrite original predictions.
- **Metrics:** MAE, RMSE, scale-independent **MASE** (avoiding MAPE division-by-zero instability), directional accuracy, and 90% residual interval coverage (only emitted when `>= 4` periods exist; qualitative explanation otherwise).
- **Calibration Honesty:** Calibration status remains `INSUFFICIENT_EVALUATIONS_FOR_CALIBRATION` until at least `FORECAST_CALIBRATION_MIN_EVALS` (default `5`) out-of-sample evaluations are completed.
