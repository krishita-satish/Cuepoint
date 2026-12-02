"""Core Intelligence API routes for Phase 1."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.core.config import get_settings
from app.schemas.intelligence import (
    CompetitorProfile,
    ConsumerProblem,
    OpportunityScoreDimensions,
    OpportunityScoreResult,
    ProductOpportunity,
    ProvenanceStatus,
    TrendSignal,
)
from app.services.demo_repository import (
    DEMO_COMPETITORS,
    DEMO_OPPORTUNITIES,
    DEMO_PROBLEMS,
    DEMO_TRENDS,
    VERTICALS,
)
from app.services.scoring import compute_opportunity_score

router = APIRouter(prefix="/api/v1", tags=["intelligence"])


class ScoreRequest(BaseModel):
    dimensions: OpportunityScoreDimensions
    custom_weights: dict[str, float] | None = None
    rationales: dict[str, str] | None = None


@router.get("/provenance", response_model=ProvenanceStatus)
def get_provenance_status() -> ProvenanceStatus:
    settings = get_settings()
    if settings.is_supabase_configured:
        return ProvenanceStatus(
            mode="live",
            is_demo_active=False,
            banner_label="CONNECTED WORKSPACE (SUPABASE)",
            disclaimer="Live workspace connected. Records retain individual data_origin and verification_status provenance.",
            configured_connectors=["supabase_postgres"],
        )
    return ProvenanceStatus(
        mode="demo",
        is_demo_active=True,
        banner_label="DEMONSTRATION DATASET — LABELED SAMPLE DATA",
        disclaimer=(
            "External database and live API credentials are not configured. All displayed signals, problems, "
            "and opportunities are clearly labeled demonstration records—never live verified market observations."
        ),
        configured_connectors=["demo_seed"],
    )


@router.get("/verticals")
def list_verticals() -> dict[str, object]:
    return {"verticals": VERTICALS}


def _filter_problems(
    industry: str | None = None,
    category: str | None = None,
    geography: str | None = None,
    severity: str | None = None,
    search: str | None = None,
) -> list[ConsumerProblem]:
    results = list(DEMO_PROBLEMS)
    if industry and industry != "all":
        results = [p for p in results if p.industry_slug == industry]
    if category and category != "all":
        results = [p for p in results if p.category_slug == category]
    if geography and geography != "all":
        geo_lower = geography.lower()
        results = [p for p in results if any(geo_lower in g.lower() for g in p.geographic_context)]
    if severity and severity != "all":
        results = [p for p in results if p.severity == severity]
    if search:
        q = search.lower().strip()
        results = [
            p
            for p in results
            if q in p.title.lower() or q in p.explanation.lower() or q in p.category_name.lower()
        ]
    return results


def _filter_opportunities(
    industry: str | None = None,
    category: str | None = None,
    geography: str | None = None,
    status: str | None = None,
    min_score: float | None = None,
) -> list[ProductOpportunity]:
    results = list(DEMO_OPPORTUNITIES)
    if industry and industry != "all":
        results = [o for o in results if o.industry_slug == industry]
    if category and category != "all":
        results = [o for o in results if o.category_slug == category]
    if geography and geography != "all":
        geo_lower = geography.lower()
        results = [o for o in results if geo_lower in o.geography.lower()]
    if status and status != "all":
        results = [o for o in results if o.status == status]
    if min_score is not None:
        results = [o for o in results if o.score.total_score >= min_score]
    return sorted(results, key=lambda o: o.score.total_score, reverse=True)


def _filter_trends(industry: str | None = None) -> list[TrendSignal]:
    results = list(DEMO_TRENDS)
    if industry and industry != "all":
        results = [t for t in results if t.industry_slug == industry]
    return results


def _filter_competitors(industry: str | None = None) -> list[CompetitorProfile]:
    results = list(DEMO_COMPETITORS)
    if industry and industry != "all":
        results = [c for c in results if c.industry_slug == industry]
    return results


@router.get("/problems", response_model=list[ConsumerProblem])
def list_problems(
    industry: str | None = Query(default=None),
    category: str | None = Query(default=None),
    geography: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[ConsumerProblem]:
    return _filter_problems(
        industry=industry,
        category=category,
        geography=geography,
        severity=severity,
        search=search,
    )


@router.get("/problems/{problem_id}", response_model=ConsumerProblem)
def get_problem_detail(problem_id: str) -> ConsumerProblem:
    for problem in DEMO_PROBLEMS:
        if problem.id == problem_id or problem.slug == problem_id:
            return problem
    raise HTTPException(status_code=404, detail=f"Consumer problem '{problem_id}' not found.")


@router.get("/opportunities", response_model=list[ProductOpportunity])
def list_opportunities(
    industry: str | None = Query(default=None),
    category: str | None = Query(default=None),
    geography: str | None = Query(default=None),
    status: str | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0, le=100),
) -> list[ProductOpportunity]:
    return _filter_opportunities(
        industry=industry,
        category=category,
        geography=geography,
        status=status,
        min_score=min_score,
    )


@router.get("/opportunities/{opportunity_id}", response_model=ProductOpportunity)
def get_opportunity_detail(opportunity_id: str) -> ProductOpportunity:
    for opp in DEMO_OPPORTUNITIES:
        if opp.id == opportunity_id or opp.slug == opportunity_id:
            return opp
    raise HTTPException(status_code=404, detail=f"Product opportunity '{opportunity_id}' not found.")


@router.post("/opportunities/score", response_model=OpportunityScoreResult)
def score_opportunity(payload: ScoreRequest) -> OpportunityScoreResult:
    try:
        return compute_opportunity_score(
            dimensions=payload.dimensions,
            custom_weights=payload.custom_weights,
            rationales=payload.rationales,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/demand", response_model=list[TrendSignal])
def list_demand_signals(industry: str | None = Query(default=None)) -> list[TrendSignal]:
    return _filter_trends(industry=industry)


@router.get("/competitors", response_model=list[CompetitorProfile])
def list_competitors(industry: str | None = Query(default=None)) -> list[CompetitorProfile]:
    return _filter_competitors(industry=industry)


@router.get("/dashboard")
def get_dashboard_overview(
    industry: str | None = Query(default=None),
    geography: str | None = Query(default=None),
) -> dict[str, object]:
    problems = _filter_problems(industry=industry, geography=geography)
    opportunities = _filter_opportunities(industry=industry, geography=geography)
    trends = _filter_trends(industry=industry)
    competitors = _filter_competitors(industry=industry)

    independent_total = sum(p.independent_observation_count for p in problems)
    raw_total = sum(p.raw_mention_count for p in problems)
    avg_score = round(
        sum(o.score.total_score for o in opportunities) / len(opportunities), 1
    ) if opportunities else 0.0

    return {
        "provenance": get_provenance_status().model_dump(),
        "summary": {
            "detected_problems": len(problems),
            "independent_observations": independent_total,
            "raw_mentions_before_dedup": raw_total,
            "duplicates_filtered": raw_total - independent_total,
            "active_opportunities": len(opportunities),
            "average_opportunity_score": avg_score,
            "accelerating_signals": sum(1 for t in trends if t.stage == "accelerating"),
            "is_demo": True,
        },
        "top_problems": [p.model_dump() for p in problems[:4]],
        "top_opportunities": [o.model_dump() for o in opportunities[:4]],
        "emerging_trends": [t.model_dump() for t in trends],
        "competitor_weaknesses": [c.model_dump() for c in competitors],
    }
