"""Longitudinal Demand-Stage Intelligence Engine (Section 6).

Classifies consumer problem & category trajectories into:
  EMERGING | ACCELERATING | MAINSTREAM | SATURATING | DECLINING | INSUFFICIENT_DATA
Accounts for collection-volume changes so newly connected data sources do not
masquerade as organic market acceleration.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Literal

from app.services.repositories.base import Phase3Repository
from app.services.storage import SignalStore, utc_now_iso

DemandStageV3 = Literal[
    "EMERGING",
    "ACCELERATING",
    "MAINSTREAM",
    "SATURATING",
    "DECLINING",
    "INSUFFICIENT_DATA",
]


@dataclass(frozen=True)
class DemandStageThresholds:
    min_buckets: int = 3
    min_observations: int = 4
    accelerating_growth_rate: float = 0.25
    declining_growth_rate: float = -0.20
    emerging_max_volume: int = 10
    mainstream_min_persistence: float = 65.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "min_buckets": self.min_buckets,
            "min_observations": self.min_observations,
            "accelerating_growth_rate": self.accelerating_growth_rate,
            "declining_growth_rate": self.declining_growth_rate,
            "emerging_max_volume": self.emerging_max_volume,
            "mainstream_min_persistence": self.mainstream_min_persistence,
        }


def _bucket_key(iso_ts: str | None) -> str:
    if not iso_ts or len(iso_ts) < 7:
        return "unknown"
    # YYYY-MM bucket for longitudinal tracking
    return iso_ts[:7]


def evaluate_demand_stage_for_subject(
    *,
    subject_id: str,
    subject_title: str,
    product_category: str | None,
    subject_observations: list[dict[str, Any]],
    all_tenant_observations: list[dict[str, Any]],
    previous_stage: str | None = None,
    thresholds: DemandStageThresholds | None = None,
) -> dict[str, Any]:
    """Compute a transparent, collection-bias-adjusted demand stage assessment."""
    cfg = thresholds or DemandStageThresholds()
    obs_ids = [o["id"] for o in subject_observations]
    total_vol = len(subject_observations)
    independent_sources = len({o.get("source_name") or "Unknown" for o in subject_observations})
    source_diversity_score = round(min(100.0, independent_sources * 33.3), 1)

    # Group both subject observations and overall tenant collection by time bucket
    tenant_bucket_totals: dict[str, int] = defaultdict(int)
    for o in all_tenant_observations:
        b = _bucket_key(o.get("published_at") or o.get("collected_at"))
        if b != "unknown":
            tenant_bucket_totals[b] += 1

    subj_bucket_counts: dict[str, int] = defaultdict(int)
    for o in subject_observations:
        b = _bucket_key(o.get("published_at") or o.get("collected_at"))
        if b != "unknown":
            subj_bucket_counts[b] += 1

    ordered_buckets = sorted(subj_bucket_counts.keys())
    window_buckets = []
    shares: list[float] = []
    counts: list[int] = []
    for b in ordered_buckets:
        c = subj_bucket_counts[b]
        t = max(1, tenant_bucket_totals.get(b, c))
        share = round(c / t, 4)
        counts.append(c)
        shares.append(share)
        window_buckets.append(
            {"period": b, "count": c, "tenant_total": t, "normalized_share": share}
        )

    now = utc_now_iso()

    # Honest INSUFFICIENT_DATA guard
    if len(ordered_buckets) < cfg.min_buckets or total_vol < cfg.min_observations:
        missing = []
        if len(ordered_buckets) < cfg.min_buckets:
            missing.append(f"need at least {cfg.min_buckets} distinct time periods (found {len(ordered_buckets)})")
        if total_vol < cfg.min_observations:
            missing.append(f"need at least {cfg.min_observations} observations (found {total_vol})")
        return {
            "subject_id": subject_id,
            "subject_title": subject_title,
            "product_category": product_category,
            "current_stage": "INSUFFICIENT_DATA",
            "previous_stage": previous_stage,
            "transitioned_at": now if previous_stage and previous_stage != "INSUFFICIENT_DATA" else None,
            "observation_volume": total_vol,
            "normalized_growth_rate": None,
            "acceleration": None,
            "persistence_score": round((len(ordered_buckets) / max(1, cfg.min_buckets)) * 50.0, 1),
            "source_diversity_score": source_diversity_score,
            "independent_source_count": independent_sources,
            "collection_bias_adjusted": True,
            "window_buckets": window_buckets,
            "thresholds_used": cfg.to_dict(),
            "explanation": f"Insufficient longitudinal history to classify demand stage: {'; '.join(missing)}.",
            "confidence_label": "low",
            "limitations": "Do not extrapolate growth or treat this signal as accelerating until multi-period observation history is collected.",
            "supporting_observation_ids": obs_ids,
            "recorded_at": now,
        }

    # Collection-bias-adjusted growth rate (compare recent half vs baseline half of normalized share + raw trend)
    mid = len(counts) // 2
    base_share = sum(shares[:mid]) / max(1, mid)
    recent_share = sum(shares[mid:]) / max(1, len(shares) - mid)
    base_cnt = sum(counts[:mid]) / max(1, mid)
    recent_cnt = sum(counts[mid:]) / max(1, len(counts) - mid)

    share_growth = (recent_share - base_share) / max(0.01, base_share)
    raw_growth = (recent_cnt - base_cnt) / max(1.0, base_cnt)

    # Blend normalized share growth (65%) and raw volume growth (35%) to counter collection-volume spikes
    normalized_growth = round(0.65 * share_growth + 0.35 * raw_growth, 4)

    # Acceleration: slope difference between last step and previous step
    if len(counts) >= 3:
        delta_prev = counts[-2] - counts[-3]
        delta_curr = counts[-1] - counts[-2]
        acceleration = round((delta_curr - delta_prev) / max(1.0, float(counts[-2])), 4)
    else:
        acceleration = 0.0

    # Persistence: proportion of all tenant periods in which this subject appears
    all_periods = max(1, len(tenant_bucket_totals))
    persistence_score = round(min(100.0, (len(ordered_buckets) / all_periods) * 100.0), 1)

    # Stage decision tree
    stage: DemandStageV3
    if normalized_growth <= cfg.declining_growth_rate:
        stage = "DECLINING"
    elif normalized_growth >= cfg.accelerating_growth_rate and acceleration >= 0:
        stage = "ACCELERATING"
    elif normalized_growth >= 0.08 and total_vol <= cfg.emerging_max_volume:
        stage = "EMERGING"
    elif normalized_growth >= 0 and acceleration < -0.15 and total_vol > cfg.emerging_max_volume:
        stage = "SATURATING"
    elif persistence_score >= cfg.mainstream_min_persistence:
        stage = "MAINSTREAM"
    else:
        stage = "EMERGING"

    confidence: Literal["low", "medium", "high"] = (
        "high"
        if (total_vol >= 12 and independent_sources >= 2 and len(ordered_buckets) >= 4)
        else ("medium" if (total_vol >= 6 and len(ordered_buckets) >= 3) else "low")
    )

    transition_note = (
        f" Transitioned from {previous_stage} to {stage}."
        if previous_stage and previous_stage != stage
        else ""
    )

    explanation = (
        f"Classified as {stage} across {len(ordered_buckets)} time period(s) "
        f"({total_vol} observations, {independent_sources} independent source(s)). "
        f"Collection-adjusted growth is {normalized_growth * 100:+.1f}% with acceleration {acceleration:+.2f}.{transition_note}"
    )

    limitations = (
        f"Adjusted for total tenant collection volume per period, but single-source dominance "
        f"({independent_sources} source(s)) or seasonal gaps may still influence stage classification."
    )

    return {
        "subject_id": subject_id,
        "subject_title": subject_title,
        "product_category": product_category,
        "current_stage": stage,
        "previous_stage": previous_stage,
        "transitioned_at": now if (previous_stage and previous_stage != stage) else None,
        "observation_volume": total_vol,
        "normalized_growth_rate": normalized_growth,
        "acceleration": acceleration,
        "persistence_score": persistence_score,
        "source_diversity_score": source_diversity_score,
        "independent_source_count": independent_sources,
        "collection_bias_adjusted": True,
        "window_buckets": window_buckets,
        "thresholds_used": cfg.to_dict(),
        "explanation": explanation,
        "confidence_label": confidence,
        "limitations": limitations,
        "supporting_observation_ids": obs_ids,
        "recorded_at": now,
    }


def run_demand_stage_analysis(
    *,
    store: SignalStore,
    repo: Phase3Repository,
    tenant_id: str,
    thresholds: DemandStageThresholds | None = None,
) -> list[dict[str, Any]]:
    """Evaluate longitudinal demand stages across all classified problems & categories and append history."""
    all_obs = store.list_observations(tenant_id, limit=500)
    obs_by_id = {o["id"]: o for o in all_obs}
    classifications = repo.list_classifications(tenant_id)
    results: list[dict[str, Any]] = []

    if classifications:
        for cls in classifications:
            member_obs = [obs_by_id[oid] for oid in cls["supporting_observation_ids"] if oid in obs_by_id]
            prior = repo.list_demand_history(tenant_id, subject_id=cls["id"])
            prev_stage = prior[0]["current_stage"] if prior else None
            assessment = evaluate_demand_stage_for_subject(
                subject_id=cls["id"],
                subject_title=cls["classification_label"],
                product_category=cls["product_category"],
                subject_observations=member_obs,
                all_tenant_observations=all_obs,
                previous_stage=prev_stage,
                thresholds=thresholds,
            )
            saved = repo.record_demand_stage({**assessment, "tenant_id": tenant_id})
            results.append(saved)
    else:
        # Fallback: evaluate by product_category when classifications haven't been run yet
        by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for o in all_obs:
            cat = o.get("product_category") or "Uncategorized"
            by_cat[cat].append(o)
        for cat, group in by_cat.items():
            subj_id = f"cat:{cat.lower().replace(' ', '-')}"
            prior = repo.list_demand_history(tenant_id, subject_id=subj_id)
            prev_stage = prior[0]["current_stage"] if prior else None
            assessment = evaluate_demand_stage_for_subject(
                subject_id=subj_id,
                subject_title=f"Category Signal: {cat}",
                product_category=cat,
                subject_observations=group,
                all_tenant_observations=all_obs,
                previous_stage=prev_stage,
                thresholds=thresholds,
            )
            saved = repo.record_demand_stage({**assessment, "tenant_id": tenant_id})
            results.append(saved)

    return results
