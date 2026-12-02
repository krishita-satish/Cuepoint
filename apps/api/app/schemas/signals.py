"""Pydantic v2 schemas for Cuepoint Phase 2 Signal Intelligence Engine."""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

RecordStatus = Literal["DEMO", "IMPORTED", "OBSERVED", "ANALYZED", "VALIDATED"]
SourceType = Literal["csv_upload", "reddit_api", "rss_feed", "youtube_api", "google_trends", "demo_seed"]
DuplicateMatchType = Literal["exact_hash", "near_lexical", "semantic"]
DuplicateReviewStatus = Literal["pending", "confirmed_duplicate", "distinct_experience"]
ConnectorHealthStatus = Literal[
    "CONNECTED",
    "NOT_CONFIGURED",
    "AUTH_ERROR",
    "RATE_LIMITED",
    "ERROR",
    "READY",
]


class CanonicalObservation(BaseModel):
    id: str
    tenant_id: str
    dataset_id: str | None = None
    source_type: SourceType
    source_name: str
    source_record_id: str | None = None
    original_url: str | None = None
    canonical_url: str | None = None
    content: str
    normalized_content: str
    content_hash: str
    language: str = "en"
    author_reference: str | None = None
    published_at: str | None = None
    collected_at: str
    imported_at: str | None = None
    product_category: str | None = None
    brand_reference: str | None = None
    product_reference: str | None = None
    geography: str | None = None
    rating: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)
    record_status: RecordStatus = "IMPORTED"
    ingestion_status: str = "stored"
    cluster_id: str | None = None
    cluster_title: str | None = None
    duplicate_candidate_count: int = 0
    is_demo: bool = False
    created_at: str


class DuplicateRelationship(BaseModel):
    id: str
    tenant_id: str
    source_observation_id: str
    candidate_observation_id: str
    source_excerpt: str
    candidate_excerpt: str
    match_type: DuplicateMatchType
    similarity_score: float = Field(ge=0.0, le=1.0)
    threshold_used: float = Field(ge=0.0, le=1.0)
    review_status: DuplicateReviewStatus = "pending"
    reviewed_at: str | None = None
    created_at: str


class CsvRowError(BaseModel):
    row_number: int
    error_code: str
    error_message: str
    raw_row: dict[str, str] = Field(default_factory=dict)


class CsvPreviewResponse(BaseModel):
    filename: str
    file_size_bytes: int
    encoding_used: str
    total_rows: int
    headers: list[str]
    detected_mapping: dict[str, str | None]
    preview_rows: list[dict[str, str]]
    valid_row_count: int
    invalid_row_count: int
    exact_duplicate_count: int
    near_duplicate_candidate_count: int
    errors: list[CsvRowError]


class CsvImportSummary(BaseModel):
    dataset_id: str
    job_id: str
    filename: str
    status: str
    total_rows: int
    imported_count: int
    exact_duplicate_count: int
    near_duplicate_candidates: int
    rejected_count: int
    errors: list[CsvRowError]
    created_at: str


class DatasetSummary(BaseModel):
    id: str
    tenant_id: str
    filename: str
    file_size_bytes: int
    total_rows: int
    imported_rows: int
    duplicate_rows_skipped: int
    rejected_rows: int
    column_mapping: dict[str, str | None]
    status: str
    created_at: str


class ConnectorDescriptor(BaseModel):
    connector_type: SourceType
    display_name: str
    access_policy: str
    status: ConnectorHealthStatus
    configured: bool
    required_env_vars: list[str]
    last_tested_at: str | None = None
    last_synced_at: str | None = None
    last_attempted_at: str | None = None
    last_error: str | None = None
    quota_info: dict[str, Any] = Field(default_factory=dict)
    description: str


class ConnectorTestResult(BaseModel):
    connector_type: SourceType
    status: ConnectorHealthStatus
    ok: bool
    message: str
    checked_at: str
    details: dict[str, Any] = Field(default_factory=dict)


class ClusterSummary(BaseModel):
    id: str
    tenant_id: str
    title: str
    description: str
    product_category: str | None = None
    observation_count: int
    distinct_source_count: int
    first_observed_at: str | None = None
    last_observed_at: str | None = None
    confidence: Literal["low", "medium", "high"]
    processing_version: str
    is_generated_summary: bool = True
    evidence_disclaimer: str = (
        "Generated cluster summary derived from grouped observations. "
        "Cluster membership reflects thematic similarity, not verified commercial demand."
    )
    representative_observations: list[CanonicalObservation] = Field(default_factory=list)
    created_at: str


class IngestionJobRecord(BaseModel):
    id: str
    tenant_id: str
    dataset_id: str | None = None
    job_type: str
    source_type: str
    idempotency_key: str | None = None
    status: str
    retrieved_count: int
    imported_count: int
    duplicate_count: int
    rejected_count: int
    retry_count: int
    max_retries: int
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    started_at: str | None = None
    finished_at: str | None = None
    created_at: str
