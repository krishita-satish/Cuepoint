"""Phase 4 Validation Lab FastAPI Router (Tenant-Scoped APIs + Rate-Limited Public Survey & Landing-Page Routes)."""
from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import (
    TenantContext,
    enforce_ai_rate_limit,
    get_rate_limiter,
    get_tenant_context,
)
from app.services.repositories import get_phase3_repository, get_validation_repository
from app.services.repositories.base import Phase3Repository
from app.services.repositories.validation_base import ValidationRepository
from app.services.storage import SignalStore, get_signal_store
from app.services.validation.decision_engine import (
    ValidationStatus,
    ValidationThresholds,
    validate_status_transition,
)
from app.services.validation.pricing_and_research import (
    analyze_pricing_experiment,
    analyze_survey,
    assert_no_payment_card_data,
    check_leading_question,
    export_interviews_csv,
    export_survey_responses_csv,
    hash_privacy_identifier,
    parse_campaign_analytics_csv,
    parse_interviews_csv,
)
from app.services.validation.workspace_service import (
    ValidationReportType,
    ask_validation_assistant,
    bootstrap_project_from_opportunity,
    build_validation_workspace,
    generate_validation_report,
)

router = APIRouter(prefix="/api/v1", tags=["phase4-validation-lab"])

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{3,48}$")


def _repos(store: SignalStore) -> tuple[ValidationRepository, Phase3Repository]:
    try:
        return get_validation_repository(store), get_phase3_repository(store)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------
class ProjectBootstrapRequest(BaseModel):
    opportunity_id: str = Field(min_length=1, max_length=120)
    title: str | None = Field(default=None, max_length=200)
    consumer_problem: str | None = Field(default=None, max_length=2000)
    target_segment: str | None = Field(default=None, max_length=200)
    proposed_solution: str | None = Field(default=None, max_length=2000)
    product_category: str | None = Field(default=None, max_length=120)
    industry_category: str | None = Field(default=None, max_length=120)


class ProjectUpdateRequest(BaseModel):
    title: str | None = None
    consumer_problem: str | None = None
    target_segment: str | None = None
    proposed_solution: str | None = None
    problem_validation: dict[str, Any] | None = None
    demand_validation: dict[str, Any] | None = None
    competitive_validation: dict[str, Any] | None = None
    feasibility_validation: dict[str, Any] | None = None
    validation_thresholds: dict[str, Any] | None = None


class HypothesisCreateRequest(BaseModel):
    concept_name: str = Field(min_length=2, max_length=160)
    proposed_solution: str = Field(min_length=4, max_length=1500)
    core_value_proposition: str = Field(min_length=4, max_length=1000)
    differentiation: str = Field(min_length=2, max_length=1000)
    target_customer: str = Field(min_length=2, max_length=200)
    expected_outcome: str = Field(min_length=2, max_length=600)
    main_assumptions: list[str] = Field(default_factory=list)
    rejection_reasons: list[str] = Field(default_factory=list)


class HypothesisUpdateRequest(BaseModel):
    concept_name: str | None = None
    proposed_solution: str | None = None
    core_value_proposition: str | None = None
    differentiation: str | None = None
    target_customer: str | None = None
    expected_outcome: str | None = None
    main_assumptions: list[str] | None = None
    rejection_reasons: list[str] | None = None
    status: Literal["active", "validated", "invalidated", "archived"] | None = None


ExperimentType = Literal[
    "customer_interviews",
    "consumer_surveys",
    "landing_page_test",
    "waitlist_experiment",
    "concept_test",
    "price_sensitivity",
    "competitor_comparison",
    "prototype_feedback",
    "preorder_deposit",
    "manual_research",
]
ExperimentStatus = Literal["DRAFT", "PLANNED", "ACTIVE", "COMPLETED", "CANCELLED"]


class ExperimentCreateRequest(BaseModel):
    hypothesis_id: str | None = None
    name: str = Field(min_length=2, max_length=180)
    experiment_type: ExperimentType
    objective: str = Field(min_length=3, max_length=1000)
    hypothesis: str = Field(min_length=3, max_length=1000)
    target_segment: str = Field(min_length=2, max_length=200)
    method: str = Field(min_length=3, max_length=1000)
    sample_size_target: int = Field(default=15, ge=1, le=100000)
    success_criteria: str = Field(min_length=3, max_length=800)
    failure_criteria: str = Field(min_length=3, max_length=800)
    start_date: str | None = None
    end_date: str | None = None
    status: ExperimentStatus = "DRAFT"


class ExperimentUpdateRequest(BaseModel):
    name: str | None = None
    objective: str | None = None
    hypothesis: str | None = None
    target_segment: str | None = None
    method: str | None = None
    sample_size_target: int | None = Field(default=None, ge=1, le=100000)
    success_criteria: str | None = None
    failure_criteria: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    status: ExperimentStatus | None = None
    interpretation: str | None = None
    next_steps: str | None = None


class ExperimentResultRequest(BaseModel):
    sample_size_actual: int = Field(ge=0, le=100000)
    positive_signals: int = Field(default=0, ge=0)
    negative_signals: int = Field(default=0, ge=0)
    neutral_signals: int = Field(default=0, ge=0)
    outcome_summary: str = Field(min_length=3, max_length=2000)
    metrics: dict[str, Any] = Field(default_factory=dict)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    passed_success_criteria: bool | None = None
    interpretation: str | None = None


class InterviewQAItem(BaseModel):
    question_text: str = Field(min_length=2, max_length=600)
    response_text: str = Field(min_length=1, max_length=3000)


class InterviewCreateRequest(BaseModel):
    experiment_id: str | None = None
    participant_code: str = Field(min_length=1, max_length=64)
    display_alias: str | None = Field(default=None, max_length=80)
    segment: str = Field(min_length=1, max_length=120)
    geography: str = "Unspecified"
    acquisition_channel: str | None = None
    interview_date: str | None = None
    objective: str = Field(min_length=3, max_length=500)
    notes: str = Field(default="", max_length=4000)
    pain_points: list[str] = Field(default_factory=list)
    existing_solutions: list[str] = Field(default_factory=list)
    unmet_needs: list[str] = Field(default_factory=list)
    purchase_behaviour: str | None = None
    explicit_wtp_statement: str | None = None
    wtp_amount: float | None = Field(default=None, ge=0)
    wtp_currency: str = "USD"
    contradicts_hypothesis: bool = False
    follow_up_required: bool = False
    follow_up_notes: str | None = None
    responses: list[InterviewQAItem] = Field(default_factory=list)


class SurveyQuestionCreate(BaseModel):
    question_type: Literal[
        "multiple_choice",
        "single_choice",
        "multiple_select",
        "rating_scale",
        "numeric",
        "short_text",
        "long_text",
        "price_selection",
        "ranking",
    ]
    prompt: str = Field(min_length=3, max_length=500)
    options: list[str] = Field(default_factory=list)
    required: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class SurveyCreateRequest(BaseModel):
    experiment_id: str | None = None
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(default="", max_length=1200)
    target_segment: str = Field(min_length=2, max_length=160)
    target_responses: int = Field(default=30, ge=1, le=50000)
    status: Literal["DRAFT", "PUBLISHED"] = "DRAFT"
    questions: list[SurveyQuestionCreate] = Field(min_length=1, max_length=40)


class PublicSurveySubmitRequest(BaseModel):
    segment: str | None = Field(default=None, max_length=120)
    answers: dict[str, Any]
    completed: bool = True
    # Anti-spam honeypot field — must remain empty for legitimate submissions
    website_url_hp: str = ""


class LandingPageCreateRequest(BaseModel):
    experiment_id: str | None = None
    product_concept: str = Field(min_length=3, max_length=200)
    headline: str = Field(min_length=3, max_length=200)
    value_proposition: str = Field(min_length=5, max_length=1500)
    target_audience: str = Field(min_length=2, max_length=200)
    primary_cta: str = Field(default="Join Early-Access Waitlist", min_length=2, max_length=80)
    price_display: str | None = Field(default=None, max_length=80)
    duration_days: int = Field(default=14, ge=1, le=365)
    success_criteria: str = Field(min_length=3, max_length=600)
    status: Literal["DRAFT", "PUBLISHED", "CLOSED"] = "PUBLISHED"
    is_demo: bool = False


class PublicLandingEventRequest(BaseModel):
    event_type: Literal["page_visit", "cta_click", "waitlist_signup"]
    visitor_key: str = Field(min_length=2, max_length=120)
    traffic_source: str = Field(default="direct", max_length=80)
    contact_email_or_handle: str | None = Field(default=None, max_length=160)
    segment: str | None = Field(default=None, max_length=120)
    stated_note: str | None = Field(default=None, max_length=500)
    is_demo: bool = False
    website_url_hp: str = ""


class PricingExperimentCreateRequest(BaseModel):
    experiment_id: str | None = None
    name: str = Field(min_length=2, max_length=180)
    method: Literal["price_survey", "van_westendorp", "gabor_granger", "landing_page_price_test", "preorder_deposit"]
    proposed_price: float = Field(ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    pricing_model: Literal["one_time", "subscription", "bundle", "tiered", "deposit"] = "one_time"
    target_segment: str = Field(min_length=2, max_length=160)
    test_price_points: list[float] = Field(default_factory=list)
    evidence_source: str = Field(default="direct_research", max_length=120)


class PricingResponseCreateRequest(BaseModel):
    respondent_code: str = Field(min_length=1, max_length=64)
    segment: str | None = None
    behaviour_type: Literal[
        "hypothetical_survey",
        "stated_interview_wtp",
        "landing_page_click",
        "deposit_or_preorder",
        "verified_purchase",
    ]
    tested_price: float | None = Field(default=None, ge=0)
    would_buy: bool | None = None
    actual_amount_paid: float | None = Field(default=None, ge=0)
    vw_too_cheap: float | None = Field(default=None, ge=0)
    vw_bargain: float | None = Field(default=None, ge=0)
    vw_expensive: float | None = Field(default=None, ge=0)
    vw_too_expensive: float | None = Field(default=None, ge=0)
    evidence_source: str = Field(default="user_entry", max_length=120)
    notes: str | None = Field(default=None, max_length=800)


class EvidenceLinkCreateRequest(BaseModel):
    source_kind: Literal[
        "observation", "classification", "competitor", "interview", "survey",
        "landing_page", "pricing", "experiment", "manual_note"
    ]
    source_ref_id: str | None = None
    source_label: str = Field(min_length=2, max_length=160)
    collection_method: str = Field(min_length=2, max_length=120)
    collection_date: str | None = None
    excerpt: str = Field(min_length=3, max_length=2000)
    stance: Literal["supporting", "contradicting", "alternative_explanation", "neutral"]
    evidence_type: Literal["OBSERVED", "USER_SUBMITTED", "EXPERIMENTAL", "INFERRED", "HYPOTHESIS", "VALIDATED"]
    is_independent: bool = True
    is_user_submitted: bool = False
    is_inferred: bool = False
    is_critical_contradiction: bool = False


class ResolveContradictionRequest(BaseModel):
    resolution_note: str = Field(min_length=4, max_length=1000)


class DecisionCreateRequest(BaseModel):
    new_status: ValidationStatus
    reason: str = Field(min_length=5, max_length=1500)


class ValidationAssistantRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


class ValidationReportGenerateRequest(BaseModel):
    report_type: ValidationReportType = "opportunity_validation"
    custom_title: str | None = None


# ---------------------------------------------------------------------------
# 1. Validation Lab Overview & Projects CRUD
# ---------------------------------------------------------------------------
@router.get("/validation/overview")
def validation_overview_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    projects = val_repo.list_projects(ctx.tenant_id, limit=200)
    experiments = val_repo.list_experiments(ctx.tenant_id, limit=200)
    decisions = val_repo.list_decisions(ctx.tenant_id, limit=15)

    counts = {
        "total_projects": len(projects),
        "active_experiments": sum(1 for e in experiments if e["status"] == "ACTIVE"),
        "completed_experiments": sum(1 for e in experiments if e["status"] == "COMPLETED"),
        "promising_opportunities": sum(1 for p in projects if p["validation_status"] == "PROMISING"),
        "validated_opportunities": sum(1 for p in projects if p["validation_status"] == "VALIDATED"),
        "needs_more_evidence": sum(
            1 for p in projects if p["validation_status"] in ("NEEDS_MORE_EVIDENCE", "WEAK_EVIDENCE", "UNVALIDATED")
        ),
        "rejected_opportunities": sum(1 for p in projects if p["validation_status"] == "REJECTED"),
    }
    return {
        "counts": counts,
        "projects": projects,
        "recent_decisions": decisions,
    }


@router.post("/validation/projects/from-opportunity")
def bootstrap_project_endpoint(
    payload: ProjectBootstrapRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, p3_repo = _repos(store)
    try:
        return bootstrap_project_from_opportunity(
            val_repo=val_repo,
            p3_repo=p3_repo,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            opportunity_id=payload.opportunity_id,
            overrides=payload.model_dump(exclude={"opportunity_id"}, exclude_none=True),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/validation/projects")
def list_projects_endpoint(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    val_repo, _ = _repos(store)
    return val_repo.list_projects(ctx.tenant_id, status=status, limit=limit, offset=offset)


@router.get("/validation/projects/{project_id}")
def get_validation_workspace_endpoint(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, p3_repo = _repos(store)
    try:
        return build_validation_workspace(
            val_repo=val_repo, p3_repo=p3_repo, tenant_id=ctx.tenant_id, project_id_or_opp_id=project_id
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/validation/projects/{project_id}")
def update_project_endpoint(
    project_id: str,
    payload: ProjectUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    updates = payload.model_dump(exclude_none=True)
    try:
        assert_no_payment_card_data(updates)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    updated = val_repo.update_project(ctx.tenant_id, project_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    val_repo.write_validation_audit(
        ctx.tenant_id, updated["id"], ctx.user_id, "update_validation_project", "validation_project", updated["id"],
        {"updated_fields": list(updates.keys())},
    )
    return updated


@router.delete("/validation/projects/{project_id}")
def archive_project_endpoint(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    if not val_repo.archive_project(ctx.tenant_id, project_id):
        raise HTTPException(status_code=404, detail="Validation project not found or already archived.")
    return {"archived": True, "id": project_id}


# ---------------------------------------------------------------------------
# 2. Hypotheses (Multiple Solution Concepts per Problem)
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/hypotheses")
def create_hypothesis_endpoint(
    project_id: str,
    payload: HypothesisCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    created = val_repo.create_hypothesis({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "created_by": ctx.user_id,
    })
    val_repo.write_validation_audit(
        ctx.tenant_id, proj["id"], ctx.user_id, "create_hypothesis", "validation_hypothesis", created["id"], {}
    )
    return created


@router.patch("/validation/hypotheses/{hypothesis_id}")
def update_hypothesis_endpoint(
    hypothesis_id: str,
    payload: HypothesisUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    updated = val_repo.update_hypothesis(ctx.tenant_id, hypothesis_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Hypothesis not found.")
    return updated


@router.delete("/validation/hypotheses/{hypothesis_id}")
def archive_hypothesis_endpoint(
    hypothesis_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    if not val_repo.archive_hypothesis(ctx.tenant_id, hypothesis_id):
        raise HTTPException(status_code=404, detail="Hypothesis not found.")
    return {"archived": True, "id": hypothesis_id}


# ---------------------------------------------------------------------------
# 3. Experiment Builder & Results
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/experiments")
def create_experiment_endpoint(
    project_id: str,
    payload: ExperimentCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    created = val_repo.create_experiment({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "created_by": ctx.user_id,
    })
    val_repo.write_validation_audit(
        ctx.tenant_id, proj["id"], ctx.user_id, "create_experiment", "val_experiment", created["id"],
        {"experiment_type": payload.experiment_type, "status": payload.status},
    )
    return created


@router.patch("/validation/experiments/{experiment_id}")
def update_experiment_endpoint(
    experiment_id: str,
    payload: ExperimentUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    updated = val_repo.update_experiment(ctx.tenant_id, experiment_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return updated


@router.post("/validation/experiments/{experiment_id}/duplicate")
def duplicate_experiment_endpoint(
    experiment_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    dup = val_repo.duplicate_experiment(ctx.tenant_id, experiment_id, ctx.user_id)
    if not dup:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return dup


@router.delete("/validation/experiments/{experiment_id}")
def archive_experiment_endpoint(
    experiment_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    if not val_repo.archive_experiment(ctx.tenant_id, experiment_id):
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return {"archived": True, "id": experiment_id}


@router.post("/validation/experiments/{experiment_id}/results")
def record_experiment_result_endpoint(
    experiment_id: str,
    payload: ExperimentResultRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    exp = val_repo.get_experiment(ctx.tenant_id, experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    res = val_repo.record_experiment_result({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "experiment_id": exp["id"],
        "project_id": exp["project_id"],
        "recorded_by": ctx.user_id,
    })
    val_repo.write_validation_audit(
        ctx.tenant_id, exp["project_id"], ctx.user_id, "record_experiment_result", "val_experiment_result", res["id"],
        {"experiment_id": exp["id"], "passed": payload.passed_success_criteria},
    )
    return res


# ---------------------------------------------------------------------------
# 4. Customer Interviews (Templates + CSV Import/Export)
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/interviews")
def create_interview_endpoint(
    project_id: str,
    payload: InterviewCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    try:
        assert_no_payment_card_data(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    participant = val_repo.upsert_participant({
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "participant_code": payload.participant_code,
        "display_alias": payload.display_alias or payload.participant_code,
        "segment": payload.segment,
        "geography": payload.geography,
        "acquisition_channel": payload.acquisition_channel,
    })
    qas = [
        {
            "question_text": qa.question_text,
            "response_text": qa.response_text,
            "is_leading_flagged": check_leading_question(qa.question_text),
        }
        for qa in payload.responses
    ]
    created = val_repo.create_interview(
        {
            **payload.model_dump(exclude={"participant_code", "display_alias", "segment", "geography", "acquisition_channel", "responses"}),
            "tenant_id": ctx.tenant_id,
            "project_id": proj["id"],
            "participant_id": participant["id"],
            "recorded_by": ctx.user_id,
        },
        qa_responses=qas,
    )
    val_repo.write_validation_audit(
        ctx.tenant_id, proj["id"], ctx.user_id, "record_interview", "customer_interview", created["id"],
        {"participant_code": payload.participant_code, "contradicts": payload.contradicts_hypothesis},
    )
    return created


@router.post("/validation/projects/{project_id}/interviews/import-csv")
async def import_interviews_csv_endpoint(
    project_id: str,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    raw = await file.read()
    max_bytes = get_settings().csv_max_file_bytes
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"CSV file exceeds maximum size limit ({max_bytes // 1024} KiB).",
        )
    try:
        rows, errors = parse_interviews_csv(raw, max_rows=get_settings().csv_max_rows)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    imported = 0
    for row in rows:
        part = val_repo.upsert_participant({
            "tenant_id": ctx.tenant_id,
            "project_id": proj["id"],
            "participant_code": row["participant_code"],
            "display_alias": row["display_alias"],
            "segment": row["segment"],
            "geography": row["geography"],
        })
        val_repo.create_interview({
            "tenant_id": ctx.tenant_id,
            "project_id": proj["id"],
            "participant_id": part["id"],
            "interview_date": row["interview_date"],
            "objective": row["objective"],
            "notes": row["notes"],
            "pain_points": row["pain_points"],
            "existing_solutions": row["existing_solutions"],
            "unmet_needs": row["unmet_needs"],
            "purchase_behaviour": row["purchase_behaviour"],
            "explicit_wtp_statement": row["explicit_wtp_statement"],
            "wtp_amount": row["wtp_amount"],
            "wtp_currency": row["wtp_currency"],
            "contradicts_hypothesis": row["contradicts_hypothesis"],
            "recorded_by": ctx.user_id,
        })
        imported += 1
    return {"imported_count": imported, "rejected_count": len(errors), "errors": errors}


@router.get("/validation/projects/{project_id}/interviews/export-csv")
def export_interviews_csv_endpoint(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> Response:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    csv_text = export_interviews_csv(val_repo.list_interviews(ctx.tenant_id, proj["id"], limit=500))
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cuepoint-interviews-{proj["id"]}.csv"'},
    )


# ---------------------------------------------------------------------------
# 5. Survey Builder & Secure Public Survey Endpoints
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/surveys")
def create_survey_endpoint(
    project_id: str,
    payload: SurveyCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    return val_repo.create_survey(
        {
            "tenant_id": ctx.tenant_id,
            "project_id": proj["id"],
            "experiment_id": payload.experiment_id,
            "title": payload.title,
            "description": payload.description,
            "target_segment": payload.target_segment,
            "target_responses": payload.target_responses,
            "status": payload.status,
            "created_by": ctx.user_id,
        },
        [q.model_dump() for q in payload.questions],
    )


@router.patch("/validation/surveys/{survey_id}/status")
def update_survey_status_endpoint(
    survey_id: str,
    status: Literal["DRAFT", "PUBLISHED", "CLOSED"] = Query(...),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    updated = val_repo.update_survey_status(ctx.tenant_id, survey_id, status)
    if not updated:
        raise HTTPException(status_code=404, detail="Survey not found.")
    return updated


@router.get("/validation/surveys/{survey_id}/analytics")
def survey_analytics_endpoint(
    survey_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    survey = val_repo.get_survey(ctx.tenant_id, survey_id)
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found.")
    responses = val_repo.list_survey_responses(ctx.tenant_id, survey_id)
    return analyze_survey(survey, responses)


@router.get("/validation/surveys/{survey_id}/export-csv")
def export_survey_csv_endpoint(
    survey_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> Response:
    val_repo, _ = _repos(store)
    survey = val_repo.get_survey(ctx.tenant_id, survey_id)
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found.")
    responses = val_repo.list_survey_responses(ctx.tenant_id, survey_id)
    csv_text = export_survey_responses_csv(survey, responses)
    return Response(
        content=csv_text.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cuepoint-survey-{survey["id"]}.csv"'},
    )


@router.get("/public/surveys/{public_slug}")
def get_public_survey_endpoint(
    public_slug: str,
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    """Public-safe survey schema — NEVER exposes tenant_id, project_id, or private responses."""
    if not _SLUG_RE.match(public_slug):
        raise HTTPException(status_code=400, detail="Invalid survey identifier.")
    val_repo, _ = _repos(store)
    survey = val_repo.get_public_survey_by_slug(public_slug)
    if not survey or survey["status"] != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Survey not found or not currently accepting responses.")
    return {
        "public_slug": survey["public_slug"],
        "title": survey["title"],
        "description": survey["description"],
        "target_segment": survey["target_segment"],
        "status": survey["status"],
        "questions": survey["questions"],
    }


@router.post("/public/surveys/{public_slug}/submit")
def submit_public_survey_endpoint(
    public_slug: str,
    payload: PublicSurveySubmitRequest,
    request: Request,
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    """Rate-limited, spam-protected public survey response submission."""
    if not _SLUG_RE.match(public_slug):
        raise HTTPException(status_code=400, detail="Invalid survey identifier.")
    if payload.website_url_hp.strip():
        raise HTTPException(status_code=400, detail="Spam check failed.")
    client_ip = (request.client.host if request.client else "anon")
    get_rate_limiter().check(f"public_survey:{public_slug}:{client_ip}", 20)

    if len(payload.answers) > 60:
        raise HTTPException(status_code=413, detail="Survey submission contains too many answer fields.")
    for k, v in payload.answers.items():
        if len(str(k)) > 120 or len(str(v)) > 4000:
            raise HTTPException(status_code=413, detail="Survey answer field exceeds maximum allowed length (4000 chars).")

    try:
        assert_no_payment_card_data(payload.answers)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    val_repo, _ = _repos(store)
    survey = val_repo.get_public_survey_by_slug(public_slug)
    if not survey or survey["status"] != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Survey is closed or unavailable.")

    valid_q_ids = {q["id"] for q in survey["questions"]}
    sanitized_answers = {k: v for k, v in payload.answers.items() if k in valid_q_ids}

    # Validate required questions
    for q in survey["questions"]:
        if q["required"] and (q["id"] not in sanitized_answers or sanitized_answers[q["id"]] in (None, "", [])):
            raise HTTPException(status_code=400, detail=f"Missing required answer for question: '{q['prompt']}'.")

    resp_hash = hash_privacy_identifier(f"{client_ip}:{request.headers.get('user-agent', '')[:40]}", survey["id"])
    if not survey.get("allow_multiple_per_device", False):
        existing_resps = val_repo.list_survey_responses(survey["tenant_id"], survey["id"])
        if any(r["respondent_hash"] == resp_hash for r in existing_resps):
            raise HTTPException(
                status_code=409,
                detail="A response from this device has already been recorded for this survey.",
            )

    saved = val_repo.submit_survey_response({
        "tenant_id": survey["tenant_id"],
        "survey_id": survey["id"],
        "respondent_hash": resp_hash,
        "segment": payload.segment,
        "answers": sanitized_answers,
        "completed": payload.completed,
        "is_demo": False,
        "evidence_type": "USER_SUBMITTED",
    })
    return {"accepted": True, "submission_id": saved["id"], "submitted_at": saved["submitted_at"]}


# ---------------------------------------------------------------------------
# 6. Landing-Page & Waitlist Experiments (+ Public Tracking & Campaign CSV)
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/landing-pages")
def create_landing_page_endpoint(
    project_id: str,
    payload: LandingPageCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    return val_repo.create_landing_page({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "created_by": ctx.user_id,
    })


@router.patch("/validation/landing-pages/{landing_page_id}/status")
def update_landing_page_status_endpoint(
    landing_page_id: str,
    status: Literal["DRAFT", "PUBLISHED", "CLOSED"] = Query(...),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    updated = val_repo.update_landing_page_status(ctx.tenant_id, landing_page_id, status)
    if not updated:
        raise HTTPException(status_code=404, detail="Landing-page experiment not found.")
    return updated


@router.post("/validation/landing-pages/{landing_page_id}/import-campaign-csv")
async def import_campaign_csv_endpoint(
    landing_page_id: str,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    # Verify tenant owns landing page
    pages = [p for proj in val_repo.list_projects(ctx.tenant_id, limit=200) for p in val_repo.list_landing_pages(ctx.tenant_id, proj["id"])]
    target = next((p for p in pages if p["id"] == landing_page_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Landing-page experiment not found.")
    raw = await file.read()
    max_bytes = get_settings().csv_max_file_bytes
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Campaign CSV file exceeds maximum size limit ({max_bytes // 1024} KiB).",
        )
    try:
        rows, errors = parse_campaign_analytics_csv(raw, max_rows=get_settings().csv_max_rows)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    visits_added = clicks_added = signups_added = 0
    for idx, r in enumerate(rows):
        src = r["traffic_source"]
        for i in range(min(r["visits"], 500)):
            val_repo.record_landing_page_event({
                "tenant_id": ctx.tenant_id,
                "landing_page_id": landing_page_id,
                "event_type": "page_visit",
                "visitor_hash": hash_privacy_identifier(f"csv-{idx}-v-{i}", landing_page_id),
                "traffic_source": src,
                "is_demo": False,
                "metadata": {"origin": "csv_campaign_import"},
            })
            visits_added += 1
        for i in range(min(r["cta_clicks"], 500)):
            val_repo.record_landing_page_event({
                "tenant_id": ctx.tenant_id,
                "landing_page_id": landing_page_id,
                "event_type": "cta_click",
                "visitor_hash": hash_privacy_identifier(f"csv-{idx}-c-{i}", landing_page_id),
                "traffic_source": src,
                "is_demo": False,
            })
            clicks_added += 1
        for i in range(min(r["signups"], 500)):
            val_repo.register_waitlist({
                "tenant_id": ctx.tenant_id,
                "landing_page_id": landing_page_id,
                "contact_hash": hash_privacy_identifier(f"csv-{idx}-w-{i}", landing_page_id),
                "contact_label": f"campaign-{src}-{i + 1}",
                "traffic_source": src,
                "is_demo": False,
            })
            signups_added += 1
    return {
        "imported_visits": visits_added,
        "imported_clicks": clicks_added,
        "imported_signups": signups_added,
        "errors": errors,
        "stats": val_repo.get_landing_page_stats(ctx.tenant_id, landing_page_id),
    }


@router.get("/public/landing-pages/{public_slug}")
def get_public_landing_page_endpoint(
    public_slug: str,
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    if not _SLUG_RE.match(public_slug):
        raise HTTPException(status_code=400, detail="Invalid landing-page identifier.")
    val_repo, _ = _repos(store)
    lp = val_repo.get_public_landing_page_by_slug(public_slug)
    if not lp or lp["status"] != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Experiment landing page not found or closed.")
    return {
        "public_slug": lp["public_slug"],
        "product_concept": lp["product_concept"],
        "headline": lp["headline"],
        "value_proposition": lp["value_proposition"],
        "target_audience": lp["target_audience"],
        "primary_cta": lp["primary_cta"],
        "price_display": lp["price_display"],
        "is_demo": lp["is_demo"],
    }


@router.post("/public/landing-pages/{public_slug}/event")
def track_public_landing_event_endpoint(
    public_slug: str,
    payload: PublicLandingEventRequest,
    request: Request,
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    if not _SLUG_RE.match(public_slug):
        raise HTTPException(status_code=400, detail="Invalid landing-page identifier.")
    if payload.website_url_hp.strip():
        raise HTTPException(status_code=400, detail="Spam check failed.")
    client_ip = request.client.host if request.client else "anon"
    get_rate_limiter().check(f"public_lp:{public_slug}:{client_ip}", 40)

    try:
        assert_no_payment_card_data(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    val_repo, _ = _repos(store)
    lp = val_repo.get_public_landing_page_by_slug(public_slug)
    if not lp or lp["status"] != "PUBLISHED":
        raise HTTPException(status_code=404, detail="Experiment landing page not found or closed.")

    v_hash = hash_privacy_identifier(payload.visitor_key, lp["id"])
    evt = val_repo.record_landing_page_event({
        "tenant_id": lp["tenant_id"],
        "landing_page_id": lp["id"],
        "event_type": payload.event_type,
        "visitor_hash": v_hash,
        "traffic_source": payload.traffic_source,
        "is_demo": bool(payload.is_demo or lp["is_demo"]),
    })
    wl_res = None
    if payload.event_type == "waitlist_signup":
        contact = (payload.contact_email_or_handle or "").strip()
        if len(contact) < 3:
            raise HTTPException(status_code=400, detail="Waitlist registration requires an email or contact handle.")
        masked = contact[:2] + "***" + (contact[contact.find("@") :] if "@" in contact else "")
        wl_res = val_repo.register_waitlist({
            "tenant_id": lp["tenant_id"],
            "landing_page_id": lp["id"],
            "contact_hash": hash_privacy_identifier(contact, lp["id"]),
            "contact_label": masked,
            "segment": payload.segment,
            "traffic_source": payload.traffic_source,
            "stated_note": payload.stated_note,
            "is_demo": bool(payload.is_demo or lp["is_demo"]),
        })
    return {"recorded": True, "event_id": evt["id"], "waitlist": wl_res}


# ---------------------------------------------------------------------------
# 7. Pricing / Willingness-to-Pay Experiments
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/pricing")
def create_pricing_experiment_endpoint(
    project_id: str,
    payload: PricingExperimentCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    return val_repo.create_pricing_experiment({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "created_by": ctx.user_id,
    })


@router.post("/validation/pricing/{pricing_experiment_id}/responses")
def record_pricing_response_endpoint(
    pricing_experiment_id: str,
    payload: PricingResponseCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    try:
        assert_no_payment_card_data(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    val_repo, _ = _repos(store)
    # Verify tenant owns pricing experiment
    all_exps = [
        pe
        for proj in val_repo.list_projects(ctx.tenant_id, limit=200)
        for pe in val_repo.list_pricing_experiments(ctx.tenant_id, proj["id"])
    ]
    exp = next((pe for pe in all_exps if pe["id"] == pricing_experiment_id), None)
    if not exp:
        raise HTTPException(status_code=404, detail="Pricing experiment not found.")
    saved = val_repo.record_pricing_response({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "pricing_experiment_id": pricing_experiment_id,
    })
    responses = val_repo.list_pricing_responses(ctx.tenant_id, pricing_experiment_id)
    return {"response": saved, "analytics": analyze_pricing_experiment(exp, responses)}


# ---------------------------------------------------------------------------
# 8. Supporting & Contradicting Evidence Links
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/evidence")
def add_evidence_link_endpoint(
    project_id: str,
    payload: EvidenceLinkCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    proj = val_repo.get_project(ctx.tenant_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Validation project not found.")
    created = val_repo.add_evidence_link({
        **payload.model_dump(),
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "created_by": ctx.user_id,
    })
    val_repo.write_validation_audit(
        ctx.tenant_id, proj["id"], ctx.user_id, "add_evidence_link", "validation_evidence_link", created["id"],
        {"stance": payload.stance, "evidence_type": payload.evidence_type, "critical": payload.is_critical_contradiction},
    )
    return created


@router.patch("/validation/evidence/{link_id}/resolve")
def resolve_contradiction_endpoint(
    link_id: str,
    payload: ResolveContradictionRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, _ = _repos(store)
    updated = val_repo.resolve_contradiction(ctx.tenant_id, link_id, payload.resolution_note)
    if not updated:
        raise HTTPException(status_code=404, detail="Evidence record not found.")
    return updated


# ---------------------------------------------------------------------------
# 9. Validation Score Assessment, Decisions, Assistant & Reports
# ---------------------------------------------------------------------------
@router.post("/validation/projects/{project_id}/assess")
def run_validation_assessment_endpoint(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    val_repo, p3_repo = _repos(store)
    try:
        ws = build_validation_workspace(
            val_repo=val_repo,
            p3_repo=p3_repo,
            tenant_id=ctx.tenant_id,
            project_id_or_opp_id=project_id,
            persist_assessment=True,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "assessment": ws["current_assessment"],
        "contradictions": ws["contradictions"],
        "promotion_gates": ws["promotion_gates"],
    }


@router.post("/validation/projects/{project_id}/decisions")
def record_validation_decision_endpoint(
    project_id: str,
    payload: DecisionCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    """Promote, reject, downgrade, or request more evidence with threshold gating & immutable audit log."""
    val_repo, p3_repo = _repos(store)
    try:
        ws = build_validation_workspace(
            val_repo=val_repo,
            p3_repo=p3_repo,
            tenant_id=ctx.tenant_id,
            project_id_or_opp_id=project_id,
            persist_assessment=True,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    proj = ws["project"]
    thresholds = ValidationThresholds.from_overrides(proj.get("validation_thresholds"))
    try:
        gate_eval = validate_status_transition(
            current_status=proj["validation_status"],
            target_status=payload.new_status,
            assessment=ws["current_assessment"],
            thresholds=thresholds,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    decision = val_repo.record_decision({
        "tenant_id": ctx.tenant_id,
        "project_id": proj["id"],
        "previous_status": proj["validation_status"],
        "new_status": payload.new_status,
        "actor_id": ctx.user_id,
        "actor_type": "user",
        "reason": payload.reason,
        "evidence_considered": ws["current_assessment"]["evidence_counts"],
        "threshold_check": gate_eval,
    })
    val_repo.write_validation_audit(
        ctx.tenant_id, proj["id"], ctx.user_id, "validation_status_decision", "validation_decision", decision["id"],
        {"from": proj["validation_status"], "to": payload.new_status, "reason": payload.reason},
    )
    return decision


@router.post("/validation/projects/{project_id}/assistant")
def validation_assistant_endpoint(
    project_id: str,
    payload: ValidationAssistantRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    enforce_ai_rate_limit(ctx.tenant_id, scope="validation_rag")
    val_repo, p3_repo = _repos(store)
    try:
        return ask_validation_assistant(
            val_repo=val_repo,
            p3_repo=p3_repo,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            project_id_or_opp_id=project_id,
            question=payload.question,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/validation/projects/{project_id}/reports/generate")
def generate_validation_report_endpoint(
    project_id: str,
    payload: ValidationReportGenerateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    enforce_ai_rate_limit(ctx.tenant_id, scope="report")
    val_repo, p3_repo = _repos(store)
    try:
        return generate_validation_report(
            store=store,
            val_repo=val_repo,
            p3_repo=p3_repo,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            project_id_or_opp_id=project_id,
            report_type=payload.report_type,
            custom_title=payload.custom_title,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
