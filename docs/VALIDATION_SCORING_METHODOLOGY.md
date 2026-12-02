# Cuepoint — Validation Scoring Methodology (Phase 4)

**Principle:** Cuepoint never confuses an interesting market signal with a validated commercial opportunity. The **Validation Score (0–100)** is strictly separate from Phase 3's **Opportunity Score** and measures *actual commercial proof* rather than online discussion volume or form completion.

---

## 1. Seven Auditable Validation Dimensions

Every dimension returns `score` (`0–100` or `null` when `INSUFFICIENT_DATA`), `weight`, `evidence_used`, `missing_information`, `confidence`, and `explanation`.

| # | Dimension | Weight | Primary Evidence Inputs | Core Anti-Gaming & Honesty Rules |
|---|---|---:|---|---|
| 1 | **Problem Evidence** | `0.20` | Independent observations, unique confirming interviewees, documented workarounds | Repeat participants (`is_repeat_participant = true`) are deduplicated; contradicting interviews apply a penalty (`-8 pts` each, max `-25`). |
| 2 | **Demand Evidence** | `0.15` | Longitudinal demand stage, active solution seeking, switching from alternatives, source diversity | Separates general chatter from active seeking and switching; never infers purchase intent from positive sentiment. |
| 3 | **Solution Interest** | `0.15` | Real waitlist signups, CTA clicks, unique visitors, real survey responses, passed/failed experiment results | Demo events are excluded; actual waitlist signups outweigh page visits; failed experiments subtract up to `-30 pts`. |
| 4 | **Competitive Differentiation** | `0.10` | Verified direct competitors, indirect alternatives, verified price points, competitor limitations | Never treats 0 catalogued competitors as an "uncontested market" — remains `INSUFFICIENT_DATA`. |
| 5 | **Willingness to Pay (WTP)** | `0.20` | Verified purchases (`12 pts` ea) > Deposits/Preorders (`8 pts` ea) > Price CTA clicks (`2 pts` ea) > Hypothetical survey/interview WTP (`3 pts` ea) | **Hard Honesty Cap:** Purely hypothetical survey or stated interview responses with zero deposits/purchases can **never** exceed `45/100`. Stated buy rates `< 35%` cap at `25/100`. |
| 6 | **Feasibility** | `0.10` | Technical, operational, supply-chain, regulatory, cost, timeline, and distribution checks | User-entered estimates alone cap at `65/100`; verified supplier/regulatory facts unlock up to `100/100`. |
| 7 | **Evidence Quality** | `0.10` | Total independent evidence units, participant uniqueness ratio, source diversity, behavioural depth | Penalized by `-20 pts` per unresolved critical contradiction and `-3 pts` per active bias warning. |

---

## 2. Handling Missing Evidence (`INSUFFICIENT_DATA`)

- **No Neutral Default:** Missing dimensions receive `score = null` (`status = "INSUFFICIENT_DATA"`), **never** a neutral `50/100`.
- **Full Weight Denominator:** When computing the composite score, missing dimensions contribute `0` against the full `1.00` weight sum so incomplete workspaces cannot show inflated averages.
- **Zero-Evidence Case:** If all 7 dimensions lack real evidence (e.g., a freshly opened demo opportunity), `total_score = null` and `confidence_label = "insufficient_data"`.

---

## 3. Score Change Auditability

Every call to `POST /api/v1/validation/projects/{id}/assess` writes an immutable `validation_assessments` row storing:
- `total_score`, `score_delta` (vs. the prior assessment), and `change_explanation` listing every dimension that moved (`problem evidence: 40.0 -> 62.5`).
- `evidence_counts` snapshot and `contradictions_summary`.

---

## 4. Configurable 9-Gate Promotion Thresholds (`VALIDATED`)

A high Opportunity Score **never** promotes an opportunity to `VALIDATED`. Promotion requires explicit human review AND passing all 9 configurable thresholds (defaults in `ValidationThresholds`):

| Gate | Default Minimum |
|---|---|
| `independent_observations` | `>= 3` |
| `unique_interviews` | `>= 3` unique participants |
| `minimum_evidence_volume` | `>= 10` independent evidence units |
| `problem_validation` | `>= 55.0 / 100` |
| `demand_validation` | `>= 45.0 / 100` |
| `solution_interest` | `>= 45.0 / 100` |
| `willingness_to_pay` | `>= 50.0 / 100` AND `>= 1` real deposit/preorder or verified purchase |
| `evidence_quality` | `>= 50.0 / 100` |
| `no_unresolved_critical_contradictions` | `0` unresolved critical contradictions |

Thresholds can be customized per project via `PATCH /api/v1/validation/projects/{id}` (`validation_thresholds`), and every promotion, rejection, or downgrade writes an immutable row in `validation_decisions` and `validation_audit_logs`.
