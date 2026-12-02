"""Phase 2 Signal Intelligence Engine FastAPI endpoints (CSV, Connectors, Evidence, Clusters, Operations)."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.core.security import SSRFError, TenantContext, get_tenant_context
from app.schemas.signals import (
    CanonicalObservation,
    ClusterSummary,
    ConnectorDescriptor,
    ConnectorTestResult,
    CsvImportSummary,
    CsvPreviewResponse,
    DatasetSummary,
    DuplicateRelationship,
    DuplicateReviewStatus,
    IngestionJobRecord,
    SourceType,
)
from app.services.clustering import cluster_tenant_observations
from app.services.connectors.registry import (
    list_connector_descriptors,
    run_connector_sync,
    run_connector_test,
)
from app.services.csv_ingestion import import_csv_upload, preview_csv_upload
from app.services.embeddings import run_embedding_pipeline
from app.services.storage import SignalStore, get_signal_store

router = APIRouter(prefix="/api/v1", tags=["signal-engine"])


class DuplicateReviewRequest(BaseModel):
    review_status: DuplicateReviewStatus


class ClusterRunRequest(BaseModel):
    similarity_threshold: float | None = Field(default=None, ge=0.1, le=0.99)
    min_cluster_size: int = Field(default=2, ge=2, le=50)


class EmbedRunRequest(BaseModel):
    semantic_duplicate_threshold: float | None = Field(default=None, ge=0.3, le=0.99)


class ConnectorActionRequest(BaseModel):
    feed_url: str | None = None
    subreddit: str | None = None
    query: str | None = None
    product_category: str | None = None
    limit: int = Field(default=25, ge=1, le=100)
    include_comments: bool = True
    idempotency_key: str | None = None


def _parse_mapping_json(raw: str | None) -> dict[str, str | None] | None:
    if not raw or not raw.strip():
        return None
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("Mapping must be a JSON object.")
        return {str(k): (str(v) if v else None) for k, v in parsed.items()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid column_mapping JSON: {exc}") from exc


# ----------------------------------------------------------------------------
# Module A: CSV Ingestion
# ----------------------------------------------------------------------------
@router.post("/ingest/csv/preview", response_model=CsvPreviewResponse)
async def csv_preview_endpoint(
    file: UploadFile = File(...),
    column_mapping: str | None = Form(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> CsvPreviewResponse:
    raw_bytes = await file.read()
    mapping = _parse_mapping_json(column_mapping)
    try:
        return preview_csv_upload(
            store=store,
            tenant_id=ctx.tenant_id,
            filename=file.filename or "upload.csv",
            raw_bytes=raw_bytes,
            override_mapping=mapping,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/ingest/csv/import", response_model=CsvImportSummary)
async def csv_import_endpoint(
    file: UploadFile = File(...),
    column_mapping: str | None = Form(default=None),
    idempotency_key: str | None = Form(default=None),
    near_duplicate_threshold: float | None = Form(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> CsvImportSummary:
    raw_bytes = await file.read()
    mapping = _parse_mapping_json(column_mapping)
    try:
        return import_csv_upload(
            store=store,
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            filename=file.filename or "upload.csv",
            raw_bytes=raw_bytes,
            column_mapping=mapping,
            idempotency_key=idempotency_key,
            near_duplicate_threshold=near_duplicate_threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/datasets", response_model=list[DatasetSummary])
def list_datasets_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    return store.list_datasets(ctx.tenant_id)


# ----------------------------------------------------------------------------
# Module F: Evidence Explorer & Module D: Duplicate Review
# ----------------------------------------------------------------------------
@router.get("/observations", response_model=list[CanonicalObservation])
def list_observations_endpoint(
    search: str | None = Query(default=None),
    source_type: str | None = Query(default=None),
    category: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    dataset_id: str | None = Query(default=None),
    record_status: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    return store.list_observations(
        ctx.tenant_id,
        search=search,
        source_type=source_type,
        category=category,
        brand=brand,
        dataset_id=dataset_id,
        record_status=record_status,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )


@router.get("/observations/{observation_id}", response_model=CanonicalObservation)
def get_observation_endpoint(
    observation_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    obs = store.get_observation(ctx.tenant_id, observation_id)
    if not obs:
        raise HTTPException(status_code=404, detail="Observation not found in tenant workspace.")
    return obs


@router.get("/duplicates", response_model=list[DuplicateRelationship])
def list_duplicates_endpoint(
    review_status: str | None = Query(default=None),
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    return store.list_duplicates(ctx.tenant_id, review_status=review_status)


@router.patch("/duplicates/{duplicate_id}", response_model=DuplicateRelationship)
def review_duplicate_endpoint(
    duplicate_id: str,
    payload: DuplicateReviewRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    updated = store.review_duplicate(
        ctx.tenant_id, duplicate_id, payload.review_status, ctx.user_id
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Duplicate candidate not found.")
    return updated


# ----------------------------------------------------------------------------
# Module E: Embeddings & Traceable Clustering
# ----------------------------------------------------------------------------
@router.post("/pipeline/embed")
def run_embeddings_endpoint(
    payload: EmbedRunRequest | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, object]:
    return run_embedding_pipeline(
        store=store,
        tenant_id=ctx.tenant_id,
        semantic_dup_threshold=payload.semantic_duplicate_threshold if payload else None,
    )


@router.post("/pipeline/cluster")
def run_clustering_endpoint(
    payload: ClusterRunRequest | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    return cluster_tenant_observations(
        store=store,
        tenant_id=ctx.tenant_id,
        similarity_threshold=payload.similarity_threshold if payload else None,
        min_cluster_size=payload.min_cluster_size if payload else 2,
    )


@router.get("/clusters", response_model=list[ClusterSummary])
def list_clusters_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    return store.list_clusters(ctx.tenant_id)


@router.get("/clusters/{cluster_id}")
def get_cluster_detail_endpoint(
    cluster_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    detail = store.get_cluster_detail(ctx.tenant_id, cluster_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Cluster not found in tenant workspace.")
    return detail


# ----------------------------------------------------------------------------
# Module B: Connectors & Module G: Ingestion Operations Center
# ----------------------------------------------------------------------------
@router.get("/connectors", response_model=list[ConnectorDescriptor])
def list_connectors_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[ConnectorDescriptor]:
    return list_connector_descriptors(store, ctx.tenant_id)


@router.post("/connectors/{connector_type}/test", response_model=ConnectorTestResult)
def test_connector_endpoint(
    connector_type: SourceType,
    payload: ConnectorActionRequest | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> ConnectorTestResult:
    try:
        return run_connector_test(
            store,
            ctx.tenant_id,
            connector_type,
            payload.model_dump(exclude_none=True) if payload else {},
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/connectors/{connector_type}/sync")
def sync_connector_endpoint(
    connector_type: SourceType,
    payload: ConnectorActionRequest | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    try:
        return run_connector_sync(
            store=store,
            tenant_id=ctx.tenant_id,
            connector_type=connector_type,
            params=payload.model_dump(exclude_none=True) if payload else {},
            idempotency_key=payload.idempotency_key if payload else None,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (SSRFError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=424, detail=str(exc)) from exc


@router.get("/operations/overview")
def operations_overview_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    return {
        "tenant_id": ctx.tenant_id,
        "metrics": store.get_operations_metrics(ctx.tenant_id),
        "connectors": [c.model_dump() for c in list_connector_descriptors(store, ctx.tenant_id)],
        "recent_jobs": store.list_jobs(ctx.tenant_id, limit=20),
        "datasets": store.list_datasets(ctx.tenant_id),
    }


@router.get("/jobs", response_model=list[IngestionJobRecord])
def list_jobs_endpoint(
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    return store.list_jobs(ctx.tenant_id, limit=50)


@router.get("/jobs/{job_id}/errors")
def list_job_errors_endpoint(
    job_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> list[dict[str, Any]]:
    job = store.get_job(ctx.tenant_id, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Ingestion job not found.")
    return store.list_job_errors(ctx.tenant_id, job_id)


@router.post("/jobs/{job_id}/retry", response_model=IngestionJobRecord)
def retry_job_endpoint(
    job_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    store: SignalStore = Depends(get_signal_store),
) -> dict[str, Any]:
    job = store.increment_job_retry(ctx.tenant_id, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Ingestion job not found.")
    return job
