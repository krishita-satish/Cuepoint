"""Transparent, deterministic 7-dimension Opportunity Scoring Engine."""
from __future__ import annotations

from app.schemas.intelligence import OpportunityScoreDimensions, OpportunityScoreResult

DEFAULT_WEIGHTS: dict[str, float] = {
    "problem_recurrence": 0.20,
    "evidence_quality": 0.18,
    "demand_momentum": 0.16,
    "competitive_whitespace": 0.15,
    "commercial_relevance": 0.12,
    "feasibility": 0.10,
    "data_coverage": 0.09,
}


def compute_opportunity_score(
    dimensions: OpportunityScoreDimensions,
    custom_weights: dict[str, float] | None = None,
    rationales: dict[str, str] | None = None,
) -> OpportunityScoreResult:
    """Compute an explainable weighted score (0-100) across all 7 required dimensions."""
    weights = dict(DEFAULT_WEIGHTS)
    if custom_weights:
        for key in DEFAULT_WEIGHTS:
            if key in custom_weights:
                if custom_weights[key] < 0:
                    raise ValueError(f"Weight for '{key}' cannot be negative.")
                weights[key] = float(custom_weights[key])
        weight_sum = sum(weights.values())
        if weight_sum <= 0:
            raise ValueError("Sum of opportunity scoring weights must be positive.")
        weights = {k: round(v / weight_sum, 4) for k, v in weights.items()}

    dim_values = dimensions.model_dump()
    weighted_sum = sum(dim_values[k] * weights[k] for k in DEFAULT_WEIGHTS)
    total_score = round(min(100.0, max(0.0, weighted_sum)), 1)

    return OpportunityScoreResult(
        dimensions=dimensions,
        weights=weights,
        total_score=total_score,
        dimension_rationales=rationales or {},
    )
