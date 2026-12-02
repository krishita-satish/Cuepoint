"""Phase 3 FastAPI routes: Classifications, Demand History, Competitor Gaps, Ask Cuepoint RAG, Forecasts, Integrated Opportunities & PDF Reports."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field

from app.core.security import TenantContext, enforce_ai_rate_limit, get_rate_limiter, get_tenant_context
from app.services.ai.llm_provider import get_llm_provider_health
from app.services.classification import run_problem_classification
from app.services.competitor_gap import import_competitors_csv, run_market_gap_analysis
from app.services.demand_engine import DemandStageThresholds, run_demand_stage_analysis
from app.services.embeddings import get_embedding_adapter
from app.services.forecasting import (
    ForecastModel,
    compute_forecast_performance_summary,
    create_immutable_forecast,
    evaluate_forecast_outcome,
)
from app.services.opportunity_engine import build_integrated_opportunities
from app.services.rag import ask_cuepoint
from app.services.reporting import ReportType, generate_intelligence_report, render_report_pdf
from app.services.repositories import get_database_health, get_phase3_repository
from app.services.repositories.base import Phase3Repository
from app.services.storage import SignalStore, get_signal_store

router = APIRouter(prefix="/api/v1", tags=["phase3-intelligence"])


def _resolve_repo(store: SignalStore) -> Phase3Repository:
    try:
        return get_phase3_repository(store)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------
class ClassificationReviewRequest(BaseModel):
    action: Literal[
        "accepted",
        "edited",
        "rejected",
        "merged",
        "split",
        "insufficient_evidence",
    ]
    classification_label: str | None = None
    consumer_problem: str | None = None
    consumer_need: str | None = None
    severity: Literal["low", "moderate", "high", "critical"] | None = None
    existing_workaround: str | None = None
    unmet_need: str | None = None
    customer_segment: str | None = None
    product_category: str | None = None
    explanation: str | None = None
    notes: str | None = None


class DemandAnalyzeRequest(BaseModel):
    min_buckets: int = Field(default=3, ge=2, le=12)
    min_observations: int = Field(default=4, ge=2, le=100)
    accelerating_growth_rate: float = Field(default=0.25, ge=0.05, le=2.0)


class CompetitorOfferingCreate(BaseModel):
    brand_name: str = Field(min_length=1, max_length=120)
    product_name: str = Field(min_length=1, max_length=160)
    product_category: str = Field(min_length=1, max_length=120)
    product_description: str = Field(min_length=4, max_length=1500)
    target_segment: str | None = None
    claimed_features: list[str] = Field(default_factory=list)
    price_info: str | None = None
    geography: str = "Global"
    source_url: str | None = None
    linked_problem_ids: list[str] = Field(default_factory=list)


class ConversationCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)


class AskCuepointRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    conversation_id: str | None = None
    source_type: str | None = None
    category: str | None = None
    brand: str | None = None
    dataset_id: str | None = None
    date_from: str | None = None
    date_to: str | None = None


class HistoricalPoint(BaseModel):
    period: str
    value: float = Field(ge=0.0)


class ForecastCreateRequest(BaseModel):
    target_type: str = Field(default="observation_volume", max_length=80)
    subject_id: str = Field(min_length=1, max_length=120)
    subject_title: str = Field(min_length=2, max_length=200)
    product_category: str | None = None
    historical_window: list[HistoricalPoint]
    horizon_days: int = Field(default=30, ge=7, le=365)
    model_name: ForecastModel = "exponential_smoothing"
    assumptions: list[str] | None = None
    evidence_references: list[str] | None = None
    prediction_date: str | None = None


class ForecastEvaluateRequest(BaseModel):
    actual_value: float | None = Field(default=None, ge=0.0)
    coverage_changed_materially: bool = False
    coverage_limitation_note: str | None = None


class ReportGenerateRequest(BaseModel):
    report_type: ReportType = "weekly_intelligence"
    custom_title: str | None = None


# ---------------------------------------------------------------------------
# System & Provider Health (No Secrets Exposed)
# ---------------------------------------------------------------------------
@router.get("/system/health")
def system_health_endpoint(
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    db_health = get_database_health(store)
    llm_health = get_llm_provider_health()
    embedder = get_embedding_adapter()
    return {
        "database": {
            "provider": db_health.provider,
            "status": db_health.status,
            "pgvector_available": db_health.pgvector_available,
            "is_production_postgres": db_health.is_production_postgres,
            "details": db_health.details,
        },
        "llm": {
            "provider": llm_health.provider,
            "model": llm_health.model,
            "status": llm_health.status,
            "external_llm_enabled": llm_health.external_llm_enabled,
            "message": llm_health.message,
        },
        "embeddings": {
            "provider": embedder.provider_name,
            "model_name": embedder.model_name,
            "model_version": embedder.model_version,
            "dimensions": embedder.dimensions,
        },
        "rate_limiter": {
            "backend": get_rate_limiter().backend_name,
            "redis_required": False,
        },
    }


# ---------------------------------------------------------------------------
# Section 5: Consumer Problem Classification & Human Review
# ---------------------------------------------------------------------------
@router.post("/classifications/run")
def run_classifications_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    enforce_ai_rate_limit(ctx.tenant_id, scope="classification")
    repo = _resolve_repo(store)
    return run_problem_classification(store=store, repo=repo, tenant_id=ctx.tenant_id)


@router.get("/classifications")
def list_classifications_endpoint(
    review_status: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_classifications(
        ctx.tenant_id,
        review_status=review_status,
        limit=limit,
        offset=offset,
        include_archived=include_archived,
    )


@router.get("/classifications/{classification_id}")
def get_classification_endpoint(
    classification_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    item = repo.get_classification(ctx.tenant_id, classification_id)
    if not item:
        raise HTTPException(status_code=404, detail="Problem classification not found.")
    return item


@router.patch("/classifications/{classification_id}/review")
def review_classification_endpoint(
    classification_id: str,
    payload: ClassificationReviewRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    updates = payload.model_dump(exclude={"action", "notes"}, exclude_none=True)
    updated = repo.review_classification(
        ctx.tenant_id,
        classification_id,
        reviewer_id=ctx.user_id,
        action=payload.action,
        updates=updates,
        notes=payload.notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Problem classification not found.")
    repo.write_audit_log(
        ctx.tenant_id,
        ctx.user_id,
        f"classification_{payload.action}",
        "problem_classification",
        classification_id,
        {"notes": payload.notes},
    )
    return updated


@router.delete("/classifications/{classification_id}")
def archive_classification_endpoint(
    classification_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    """Safe archival of a problem classification (preserves review & evidence audit trail)."""
    repo = _resolve_repo(store)
    archived = repo.archive_classification(ctx.tenant_id, classification_id)
    if not archived:
        raise HTTPException(status_code=404, detail="Problem classification not found or already archived.")
    repo.write_audit_log(
        ctx.tenant_id,
        ctx.user_id,
        "archive_classification",
        "problem_classification",
        classification_id,
        {},
    )
    return {"archived": True, "id": classification_id}


# ---------------------------------------------------------------------------
# Section 6: Longitudinal Demand Stages
# ---------------------------------------------------------------------------
@router.post("/demand/analyze")
def analyze_demand_stages_endpoint(
    payload: DemandAnalyzeRequest | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    thresholds = (
        DemandStageThresholds(
            min_buckets=payload.min_buckets,
            min_observations=payload.min_observations,
            accelerating_growth_rate=payload.accelerating_growth_rate,
        )
        if payload
        else None
    )
    return run_demand_stage_analysis(
        store=store, repo=repo, tenant_id=ctx.tenant_id, thresholds=thresholds
    )


@router.get("/demand/history")
def list_demand_history_endpoint(
    subject_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_demand_history(ctx.tenant_id, subject_id=subject_id, limit=limit, offset=offset)


# ---------------------------------------------------------------------------
# Section 7: Competitor Intelligence & Market Gaps
# ---------------------------------------------------------------------------
@router.post("/competitors/offerings")
def create_competitor_offering_endpoint(
    payload: CompetitorOfferingCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    return repo.create_competitor_offering(
        {
            **payload.model_dump(),
            "tenant_id": ctx.tenant_id,
            "provenance": {"origin": "manual_entry", "entered_by": ctx.user_id},
        }
    )


@router.get("/competitors/offerings")
def list_competitor_offerings_endpoint(
    category: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_competitor_offerings(
        ctx.tenant_id,
        category=category,
        limit=limit,
        offset=offset,
        include_archived=include_archived,
    )


@router.delete("/competitors/offerings/{offering_id}")
def archive_competitor_offering_endpoint(
    offering_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    """Safe archival of a competitor offering record."""
    repo = _resolve_repo(store)
    archived = repo.archive_competitor_offering(ctx.tenant_id, offering_id)
    if not archived:
        raise HTTPException(status_code=404, detail="Competitor offering not found or already archived.")
    repo.write_audit_log(
        ctx.tenant_id,
        ctx.user_id,
        "archive_competitor_offering",
        "competitor_offering",
        offering_id,
        {},
    )
    return {"archived": True, "id": offering_id}


@router.post("/competitors/import-csv")
async def import_competitors_csv_endpoint(
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    raw = await file.read()
    try:
        return import_competitors_csv(
            repo=repo,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            filename=file.filename or "competitors.csv",
            raw_bytes=raw,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/market-gaps/analyze")
def analyze_market_gaps_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return run_market_gap_analysis(repo=repo, tenant_id=ctx.tenant_id)


@router.get("/market-gaps")
def list_market_gaps_endpoint(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_market_gaps(ctx.tenant_id, limit=limit, offset=offset)


# ---------------------------------------------------------------------------
# Section 8: Ask Cuepoint — Grounded RAG Assistant
# ---------------------------------------------------------------------------
@router.get("/research/conversations")
def list_conversations_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_conversations(ctx.tenant_id)


@router.post("/research/conversations")
def create_conversation_endpoint(
    payload: ConversationCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    return repo.create_conversation(ctx.tenant_id, ctx.user_id, payload.title)


@router.patch("/research/conversations/{conversation_id}")
def rename_conversation_endpoint(
    conversation_id: str,
    payload: ConversationCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    updated = repo.rename_conversation(ctx.tenant_id, conversation_id, payload.title)
    if not updated:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return updated


@router.delete("/research/conversations/{conversation_id}")
def delete_conversation_endpoint(
    conversation_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, bool]:
    repo = _resolve_repo(store)
    deleted = repo.delete_conversation(ctx.tenant_id, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"deleted": True}


@router.get("/research/conversations/{conversation_id}/messages")
def get_conversation_messages_endpoint(
    conversation_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    convs = [c for c in repo.list_conversations(ctx.tenant_id) if c["id"] == conversation_id]
    if not convs:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return repo.get_conversation_messages(ctx.tenant_id, conversation_id)


@router.post("/research/ask")
def ask_cuepoint_endpoint(
    payload: AskCuepointRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    enforce_ai_rate_limit(ctx.tenant_id, scope="rag")
    repo = _resolve_repo(store)
    try:
        return ask_cuepoint(
            store=store,
            repo=repo,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            question=payload.question,
            conversation_id=payload.conversation_id,
            filters={
                "source_type": payload.source_type,
                "category": payload.category,
                "brand": payload.brand,
                "dataset_id": payload.dataset_id,
                "date_from": payload.date_from,
                "date_to": payload.date_to,
            },
        )
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Section 9: Forecast Ledger & Outcome Evaluation
# ---------------------------------------------------------------------------
@router.post("/forecasts")
def create_forecast_endpoint(
    payload: ForecastCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    try:
        return create_immutable_forecast(
            repo=repo,
            tenant_id=ctx.tenant_id,
            target_type=payload.target_type,
            subject_id=payload.subject_id,
            subject_title=payload.subject_title,
            product_category=payload.product_category,
            historical_window=[p.model_dump() for p in payload.historical_window],
            horizon_days=payload.horizon_days,
            model_name=payload.model_name,
            assumptions=payload.assumptions,
            evidence_references=payload.evidence_references,
            prediction_date_iso=payload.prediction_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/forecasts/performance")
def forecast_performance_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    return compute_forecast_performance_summary(repo, ctx.tenant_id)


@router.get("/forecasts")
def list_forecasts_endpoint(
    status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_forecasts(ctx.tenant_id, status=status, limit=limit, offset=offset)


@router.get("/forecasts/{forecast_id}")
def get_forecast_endpoint(
    forecast_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    fct = repo.get_forecast(ctx.tenant_id, forecast_id)
    if not fct:
        raise HTTPException(status_code=404, detail="Forecast not found.")
    return fct


@router.post("/forecasts/{forecast_id}/evaluate")
def evaluate_forecast_endpoint(
    forecast_id: str,
    payload: ForecastEvaluateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    try:
        return evaluate_forecast_outcome(
            repo=repo,
            tenant_id=ctx.tenant_id,
            forecast_id=forecast_id,
            actual_value=payload.actual_value,
            coverage_changed_materially=payload.coverage_changed_materially,
            coverage_limitation_note=payload.coverage_limitation_note,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Section 10: Integrated Opportunity Intelligence
# ---------------------------------------------------------------------------
@router.get("/opportunities/integrated")
def integrated_opportunities_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return build_integrated_opportunities(repo=repo, tenant_id=ctx.tenant_id)


# ---------------------------------------------------------------------------
# Section 11: Evidence-Backed Reports & Server-Side PDF Export
# ---------------------------------------------------------------------------
@router.post("/reports/generate")
def generate_report_endpoint(
    payload: ReportGenerateRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    enforce_ai_rate_limit(ctx.tenant_id, scope="report")
    repo = _resolve_repo(store)
    return generate_intelligence_report(
        store=store,
        repo=repo,
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        report_type=payload.report_type,
        custom_title=payload.custom_title,
    )


@router.get("/reports")
def list_reports_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    repo = _resolve_repo(store)
    return repo.list_reports(ctx.tenant_id, limit=limit, offset=offset)


@router.get("/reports/{report_id}")
def get_report_endpoint(
    report_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    repo = _resolve_repo(store)
    report = repo.get_report(ctx.tenant_id, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found in tenant workspace.")
    return report


@router.get("/reports/{report_id}/pdf")
def download_report_pdf_endpoint(
    report_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> Response:
    """Strict tenant-verified PDF download from immutable report snapshot."""
    repo = _resolve_repo(store)
    report = repo.get_report(ctx.tenant_id, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found in tenant workspace.")
    pdf_bytes = render_report_pdf(report)
    repo.write_audit_log(
        ctx.tenant_id, ctx.user_id, "download_report_pdf", "research_report", report_id, {}
    )
    safe_filename = f"cuepoint-{report['report_type']}-{report['id']}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_filename}"'},
    )


@router.get("/audit-logs")
def list_audit_logs_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    """Tenant-scoped audit trail of human reviews, archives, exports, and system mutations."""
    repo = _resolve_repo(store)
    return repo.list_audit_logs(ctx.tenant_id, limit=limit, offset=offset)
