"""Integrated Opportunity Intelligence Engine (Section 10).

Connects classified consumer problems, longitudinal demand stages, competitor market-gap
assessments, and active forecasts into transparent opportunities separating
Observed facts, Interpretation, Hypothesis, and Recommended Next Steps.
"""
from __future__ import annotations

from typing import Any

from app.schemas.intelligence import OpportunityScoreDimensions
from app.services.repositories.base import Phase3Repository
from app.services.scoring import compute_opportunity_score


def build_integrated_opportunities(
    *,
    repo: Phase3Repository,
    tenant_id: str,
) -> list[dict[str, Any]]:
    """Synthesize live tenant opportunities from persisted classifications, demand stages, gaps, and forecasts."""
    classifications = [
        c for c in repo.list_classifications(tenant_id) if c.get("review_status") != "rejected"
    ]
    if not classifications:
        return []

    demand_rows = repo.list_demand_history(tenant_id)
    latest_demand_by_subj: dict[str, dict[str, Any]] = {}
    for d in demand_rows:
        if d["subject_id"] not in latest_demand_by_subj:
            latest_demand_by_subj[d["subject_id"]] = d

    gap_rows = repo.list_market_gaps(tenant_id)
    latest_gap_by_prob: dict[str, dict[str, Any]] = {}
    for g in gap_rows:
        if g["problem_classification_id"] not in latest_gap_by_prob:
            latest_gap_by_prob[g["problem_classification_id"]] = g

    forecasts = repo.list_forecasts(tenant_id)
    latest_forecast_by_subj: dict[str, dict[str, Any]] = {}
    for f in forecasts:
        if f["subject_id"] not in latest_forecast_by_subj:
            latest_forecast_by_subj[f["subject_id"]] = f

    opportunities: list[dict[str, Any]] = []
    for cls in classifications:
        cid = cls["id"]
        demand = latest_demand_by_subj.get(cid)
        gap = latest_gap_by_prob.get(cid)
        forecast = latest_forecast_by_subj.get(cid)

        # Transparent 7-dimension scoring derived strictly from persisted evidence
        freq = int(cls.get("frequency_count", 1))
        problem_recurrence = min(100.0, 20.0 + freq * 14.0)
        evidence_quality = round(float(cls.get("confidence_score", 0.4)) * 100.0, 1)

        if demand and demand["current_stage"] == "ACCELERATING":
            demand_momentum = 84.0
        elif demand and demand["current_stage"] in ("EMERGING", "MAINSTREAM"):
            demand_momentum = 68.0
        elif demand and demand["current_stage"] == "SATURATING":
            demand_momentum = 42.0
        elif demand and demand["current_stage"] == "DECLINING":
            demand_momentum = 25.0
        else:
            demand_momentum = 45.0  # INSUFFICIENT_DATA neutral floor

        if gap and gap["gap_label"] == "POTENTIAL_GAP":
            whitespace = 84.0
        elif gap and gap["gap_label"] == "PARTIALLY_ADDRESSED":
            whitespace = 65.0
        elif gap and gap["gap_label"] == "APPARENTLY_ADDRESSED":
            whitespace = 34.0
        else:
            whitespace = 40.0  # INSUFFICIENT_COMPETITOR_EVIDENCE — never inflated

        commercial_rel = round(float(cls.get("commercial_relevance", 55.0)), 1)
        feasibility = 70.0
        data_coverage = min(
            100.0,
            25.0
            + (25.0 if demand and demand["current_stage"] != "INSUFFICIENT_DATA" else 0.0)
            + (25.0 if gap and gap["gap_label"] != "INSUFFICIENT_COMPETITOR_EVIDENCE" else 0.0)
            + (25.0 if forecast else 0.0),
        )

        score_res = compute_opportunity_score(
            OpportunityScoreDimensions(
                problem_recurrence=problem_recurrence,
                evidence_quality=evidence_quality,
                demand_momentum=demand_momentum,
                competitive_whitespace=whitespace,
                commercial_relevance=commercial_rel,
                feasibility=feasibility,
                data_coverage=data_coverage,
            ),
            rationales={
                "problem_recurrence": f"Derived from {freq} supporting observation(s) in tenant workspace.",
                "evidence_quality": f"Classification confidence: {cls['confidence_label']} ({cls['confidence_score']:.2f}).",
                "demand_momentum": f"Demand stage: {demand['current_stage'] if demand else 'NOT_YET_ASSESSED'}.",
                "competitive_whitespace": f"Market gap status: {gap['gap_label'] if gap else 'INSUFFICIENT_COMPETITOR_EVIDENCE'}.",
                "commercial_relevance": f"Classification commercial relevance: {commercial_rel}/100.",
                "feasibility": "Baseline feasibility placeholder (70/100) pending supply-chain assessment.",
                "data_coverage": f"Coverage score reflects availability of demand ({bool(demand)}), competitor ({bool(gap)}), and forecast ({bool(forecast)}) modules.",
            },
        )

        opportunities.append(
            {
                "id": f"opp-live-{cid}",
                "classification_id": cid,
                "title": f"Opportunity: {cls['classification_label']}",
                "product_category": cls["product_category"],
                "industry_category": cls["industry_category"],
                "record_status": "ANALYZED",  # Never falsely marked VALIDATED until Phase 4 validation
                "is_demo": False,
                "observed": {
                    "summary": cls["recurrence_summary"],
                    "supporting_observation_ids": cls["supporting_observation_ids"],
                    "evidence_excerpts": cls["evidence_excerpts"],
                    "frequency_count": freq,
                    "explicit_purchase_intent": cls["explicit_purchase_intent"],
                },
                "interpretation": {
                    "consumer_problem": cls["consumer_problem"],
                    "unmet_need": cls["unmet_need"],
                    "existing_workaround": cls["existing_workaround"],
                    "target_customer_segment": cls["customer_segment"],
                    "demand_stage": demand["current_stage"] if demand else "INSUFFICIENT_DATA",
                    "demand_explanation": demand["explanation"] if demand else "Run longitudinal demand analysis to track trajectory.",
                    "competitor_gap_label": gap["gap_label"] if gap else "INSUFFICIENT_COMPETITOR_EVIDENCE",
                    "competitor_gap_explanation": gap["explanation"] if gap else "Add competitor offerings and run market-gap analysis.",
                    "forecast_context": (
                        {
                            "forecast_id": forecast["id"],
                            "predicted_value": forecast["predicted_value"],
                            "predicted_direction": forecast["predicted_direction"],
                            "evaluation_status": forecast["evaluation_status"],
                        }
                        if forecast
                        else None
                    ),
                },
                "hypothesis": {
                    "proposed_concept": f"Develop an offering in {cls['product_category']} directly addressing: {cls['unmet_need']}",
                    "assumptions": [
                        "Assumes the recurring complaint translates into willingness to switch or pay.",
                        "Assumes competitor coverage gaps reflect real unmet demand rather than technical infeasibility.",
                    ],
                    "risks": [
                        "Signal originates from ANALYZED observations — not yet validated with paying customers.",
                        cls["limitations"],
                    ],
                },
                "next_step": {
                    "recommended_investigation": f"Conduct 10–15 structured interviews with '{cls['customer_segment']}' testing willingness to switch from '{cls['existing_workaround']}'.",
                    "validation_questions": [
                        f"How frequently do you encounter: {cls['consumer_problem']}?",
                        f"What do you currently pay or sacrifice when using workaround: {cls['existing_workaround']}?",
                        "Which verifiable proof point would make you trial a new product?",
                    ],
                    "validation_lab_handoff": f"/validation?opportunity=opp-live-{cid}",
                },
                "confidence_label": cls["confidence_label"],
                "score": score_res.model_dump(),
            }
        )

    return sorted(opportunities, key=lambda item: item["score"]["total_score"], reverse=True)
