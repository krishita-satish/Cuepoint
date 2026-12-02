"""Safe, idempotent SQLite -> PostgreSQL migration & backfill utility (Phase 3.1 Full Parity).

Migrates ALL Phase 2 and Phase 3 entities in strict foreign-key dependency order:
  1. datasets -> imported_datasets
  2. observations -> observations
  3. observation_duplicates -> observation_duplicates
  4. observation_embeddings -> observation_embedding_vectors (dimension-validated)
  5. clusters -> signal_clusters
  6. cluster_memberships -> cluster_memberships
  7. ingestion_jobs -> ingestion_jobs
  8. ingestion_job_errors -> ingestion_job_errors
  9. problem_classifications -> problem_classifications
  10. classification_reviews -> classification_reviews
  11. demand_stage_history -> demand_stage_history
  12. competitor_offerings -> competitor_offerings
  13. market_gap_assessments -> market_gap_assessments
  14. research_conversations -> research_conversations
  15. research_messages -> research_messages
  16. research_citations -> research_citations
  17. forecasts -> forecasts
  18. forecast_snapshots -> forecast_snapshots
  19. forecast_evaluations -> forecast_evaluations
  20. research_reports -> research_reports
  21. report_evidence_snapshots -> report_evidence_snapshots
  22. audit_logs -> audit_logs

NEVER modifies or deletes the source SQLite database. Supports dry-run, deterministic
UUID mapping, idempotent re-runs, partial-failure continuation, and checkpoint-based
recovery from interrupted runs.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from app.services.repositories.base import EmbeddingSpaceError, validate_vector_dimensions

NAMESPACE_CUEPOINT = uuid.UUID("7f3b8c52-29ab-4f4c-a9f8-6c1b9e0d3a11")


def deterministic_uuid(raw_id: str | None) -> str | None:
    if raw_id is None:
        return None
    try:
        return str(uuid.UUID(str(raw_id)))
    except ValueError:
        return str(uuid.uuid5(NAMESPACE_CUEPOINT, str(raw_id)))


def _safe_json(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    return json.loads(raw)


def _sqlite_tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {str(r[0]) for r in rows}


def _row_get(row: sqlite3.Row, col: str, default: Any = None) -> Any:
    try:
        return row[col]
    except IndexError:
        return default


@dataclass
class MigrationSummary:
    source_sqlite_path: str
    dry_run: bool
    tables_processed: dict[str, dict[str, int]] = field(default_factory=dict)
    failures: list[dict[str, Any]] = field(default_factory=list)
    sqlite_preserved: bool = True
    completed_tables: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_sqlite_path": self.source_sqlite_path,
            "dry_run": self.dry_run,
            "tables_processed": self.tables_processed,
            "completed_tables": self.completed_tables,
            "failures": self.failures,
            "sqlite_preserved": self.sqlite_preserved,
            "total_read": sum(t.get("read", 0) for t in self.tables_processed.values()),
            "total_migrated": sum(t.get("migrated", 0) for t in self.tables_processed.values()),
            "total_skipped": sum(t.get("skipped", 0) for t in self.tables_processed.values()),
            "total_failed": len(self.failures),
        }


def migrate_sqlite_to_postgres(
    sqlite_path: str | Path,
    insert_fn: Callable[[str, list[str], list[Any], str], bool],
    *,
    dry_run: bool = False,
    only_tables: set[str] | None = None,
    checkpoint_path: str | Path | None = None,
) -> MigrationSummary:
    """Migrate all Phase 2 & Phase 3 SQLite records into PostgreSQL idempotently.

    Opens SQLite strictly read-only (`mode=ro`) and never alters or deletes it.
    """
    path = Path(sqlite_path)
    if not path.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {path}")

    summary = MigrationSummary(source_sqlite_path=str(path), dry_run=dry_run)
    ckpt_file = Path(checkpoint_path) if checkpoint_path else None
    prior_completed: set[str] = set()
    if ckpt_file and ckpt_file.exists():
        try:
            ckpt_data = json.loads(ckpt_file.read_text(encoding="utf-8"))
            prior_completed = set(ckpt_data.get("completed_tables", []))
        except Exception:
            prior_completed = set()

    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    available = _sqlite_tables(conn)

    def _save_checkpoint() -> None:
        if ckpt_file and not dry_run:
            ckpt_file.parent.mkdir(parents=True, exist_ok=True)
            ckpt_file.write_text(
                json.dumps({"completed_tables": sorted(prior_completed | set(summary.completed_tables))}, indent=2),
                encoding="utf-8",
            )

    def _run_table(
        sqlite_table: str,
        pg_table: str,
        query: str,
        conflict_clause: str,
        mapper: Callable[[sqlite3.Row], tuple[list[str], list[Any]]],
    ) -> None:
        if only_tables is not None and pg_table not in only_tables:
            return
        stats = {"read": 0, "migrated": 0, "skipped": 0, "failed": 0}
        if sqlite_table not in available:
            summary.tables_processed[pg_table] = stats
            return
        for row in conn.execute(query):
            stats["read"] += 1
            src_id = _row_get(row, "id", f"row-{stats['read']}")
            try:
                cols, vals = mapper(row)
                if dry_run:
                    stats["migrated"] += 1
                else:
                    if insert_fn(pg_table, cols, vals, conflict_clause):
                        stats["migrated"] += 1
                    else:
                        stats["skipped"] += 1
            except Exception as exc:
                stats["failed"] += 1
                summary.failures.append(
                    {"table": pg_table, "source_id": str(src_id), "error": str(exc)}
                )
        summary.tables_processed[pg_table] = stats
        if stats["failed"] == 0:
            summary.completed_tables.append(pg_table)
            _save_checkpoint()

    try:
        # 1. Datasets -> imported_datasets
        _run_table(
            "datasets",
            "imported_datasets",
            "SELECT * FROM datasets ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "organization_id", "filename", "file_size_bytes",
                    "column_mapping", "total_rows", "imported_rows",
                    "duplicate_rows_skipped", "invalid_rows_skipped", "status", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["filename"],
                    r["file_size_bytes"],
                    _safe_json(r["column_mapping_json"], {}),
                    r["total_rows"],
                    r["imported_rows"],
                    r["duplicate_rows_skipped"],
                    r["rejected_rows"],
                    "completed" if r["status"] == "completed_with_errors" else r["status"],
                    r["created_at"],
                ],
            ),
        )

        # 2. Observations
        def _map_observation(r: sqlite3.Row) -> tuple[list[str], list[Any]]:
            prov = _safe_json(r["provenance_json"], {})
            prov["migrated_from_sqlite_id"] = r["id"]
            return (
                [
                    "id", "tenant_id", "dataset_id", "source_type", "source_name",
                    "source_record_id", "original_url", "canonical_url", "content",
                    "normalized_content", "content_hash", "language", "author_reference",
                    "published_at", "collected_at", "imported_at", "product_category",
                    "brand_reference", "product_reference", "geography", "rating",
                    "metadata", "provenance", "record_status", "ingestion_status",
                    "is_demo", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["dataset_id"]),
                    r["source_type"],
                    r["source_name"],
                    r["source_record_id"],
                    r["original_url"],
                    r["canonical_url"],
                    r["content"],
                    r["normalized_content"],
                    r["content_hash"],
                    r["language"],
                    r["author_reference"],
                    r["published_at"],
                    r["collected_at"],
                    r["imported_at"],
                    r["product_category"],
                    r["brand_reference"],
                    r["product_reference"],
                    r["geography"],
                    r["rating"],
                    _safe_json(r["metadata_json"], {}),
                    prov,
                    r["record_status"],
                    r["ingestion_status"],
                    bool(r["is_demo"]),
                    r["created_at"],
                ],
            )

        _run_table(
            "observations",
            "observations",
            "SELECT * FROM observations ORDER BY created_at ASC",
            "(id)",
            _map_observation,
        )

        # 3. Observation Duplicates
        _run_table(
            "observation_duplicates",
            "observation_duplicates",
            "SELECT * FROM observation_duplicates ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "source_observation_id", "candidate_observation_id",
                    "match_type", "similarity_score", "threshold_used", "review_status",
                    "reviewed_at", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["source_observation_id"]),
                    deterministic_uuid(r["candidate_observation_id"]),
                    r["match_type"],
                    r["similarity_score"],
                    r["threshold_used"],
                    r["review_status"],
                    r["reviewed_at"],
                    r["created_at"],
                ],
            ),
        )

        # 4. Observation Embeddings -> observation_embedding_vectors (dimension-checked!)
        def _map_embedding(r: sqlite3.Row) -> tuple[list[str], list[Any]]:
            vector = _safe_json(r["vector_json"], [])
            expected_dims = int(r["dimensions"])
            validate_vector_dimensions(vector, expected_dims, r["model_name"])
            return (
                [
                    "id", "tenant_id", "observation_id", "provider", "model_name",
                    "model_version", "dimensions", "embedding", "created_at", "updated_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["observation_id"]),
                    r["provider"],
                    r["model_name"],
                    r["model_version"],
                    expected_dims,
                    vector,
                    r["created_at"],
                    r["created_at"],
                ],
            )

        _run_table(
            "observation_embeddings",
            "observation_embedding_vectors",
            "SELECT * FROM observation_embeddings ORDER BY created_at ASC",
            "(observation_id, model_name, model_version)",
            _map_embedding,
        )

        # 5. Clusters -> signal_clusters
        _run_table(
            "clusters",
            "signal_clusters",
            "SELECT * FROM clusters ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "title", "description", "product_category",
                    "observation_count", "distinct_source_count", "first_observed_at",
                    "last_observed_at", "confidence", "processing_version", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["title"],
                    r["description"],
                    r["product_category"],
                    r["observation_count"],
                    r["distinct_source_count"],
                    r["first_observed_at"],
                    r["last_observed_at"],
                    r["confidence"],
                    r["processing_version"],
                    r["created_at"],
                ],
            ),
        )

        # 6. Cluster Memberships
        _run_table(
            "cluster_memberships",
            "cluster_memberships",
            "SELECT * FROM cluster_memberships ORDER BY created_at ASC",
            "(cluster_id, observation_id)",
            lambda r: (
                [
                    "id", "tenant_id", "cluster_id", "observation_id",
                    "similarity_to_centroid", "is_representative", "processing_version", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["cluster_id"]),
                    deterministic_uuid(r["observation_id"]),
                    r["similarity_to_centroid"],
                    bool(r["is_representative"]),
                    r["processing_version"],
                    r["created_at"],
                ],
            ),
        )

        # 7. Ingestion Jobs
        _run_table(
            "ingestion_jobs",
            "ingestion_jobs",
            "SELECT * FROM ingestion_jobs ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "dataset_id", "job_type", "source_type",
                    "idempotency_key", "status", "retrieved_count", "imported_count",
                    "duplicate_count", "rejected_count", "retry_count", "max_retries",
                    "error_message", "metadata", "started_at", "finished_at", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["dataset_id"]),
                    r["job_type"],
                    r["source_type"],
                    r["idempotency_key"],
                    r["status"],
                    r["retrieved_count"],
                    r["imported_count"],
                    r["duplicate_count"],
                    r["rejected_count"],
                    r["retry_count"],
                    r["max_retries"],
                    r["error_message"],
                    _safe_json(r["metadata_json"], {}),
                    r["started_at"],
                    r["finished_at"],
                    r["created_at"],
                ],
            ),
        )

        # 8. Ingestion Job Errors
        _run_table(
            "ingestion_job_errors",
            "ingestion_job_errors",
            "SELECT * FROM ingestion_job_errors ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "job_id", "row_number", "error_code",
                    "error_message", "raw_payload", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["job_id"]),
                    r["row_number"],
                    r["error_code"],
                    r["error_message"],
                    _safe_json(r["raw_payload_json"], {}),
                    r["created_at"],
                ],
            ),
        )

        # 9. Problem Classifications
        _run_table(
            "problem_classifications",
            "problem_classifications",
            "SELECT * FROM problem_classifications ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "cluster_id", "classification_label", "industry_category",
                    "product_category", "consumer_problem", "consumer_need", "severity",
                    "frequency_count", "recurrence_summary", "emotional_intensity",
                    "existing_workaround", "unmet_need", "explicit_purchase_intent",
                    "purchase_intent_evidence", "customer_segment", "geography",
                    "commercial_relevance", "explanation", "supporting_observation_ids",
                    "evidence_excerpts", "confidence_score", "confidence_label",
                    "model_provider", "model_name", "model_version", "limitations",
                    "review_status", "record_status", "original_machine_payload",
                    "processed_at", "archived_at", "created_at", "updated_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["cluster_id"]),
                    r["classification_label"],
                    r["industry_category"],
                    r["product_category"],
                    r["consumer_problem"],
                    r["consumer_need"],
                    r["severity"],
                    r["frequency_count"],
                    r["recurrence_summary"],
                    r["emotional_intensity"],
                    r["existing_workaround"],
                    r["unmet_need"],
                    bool(r["explicit_purchase_intent"]),
                    r["purchase_intent_evidence"],
                    r["customer_segment"],
                    r["geography"],
                    r["commercial_relevance"],
                    r["explanation"],
                    _safe_json(r["supporting_observation_ids_json"], []),
                    _safe_json(r["evidence_excerpts_json"], []),
                    r["confidence_score"],
                    r["confidence_label"],
                    r["model_provider"],
                    r["model_name"],
                    r["model_version"],
                    r["limitations"],
                    r["review_status"],
                    r["record_status"],
                    _safe_json(r["original_machine_payload_json"], {}),
                    r["processed_at"],
                    _row_get(r, "archived_at"),
                    r["created_at"],
                    r["updated_at"],
                ],
            ),
        )

        # 10. Classification Reviews
        _run_table(
            "classification_reviews",
            "classification_reviews",
            "SELECT * FROM classification_reviews ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "classification_id", "reviewer_id", "action",
                    "previous_state", "new_state", "notes", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["classification_id"]),
                    r["reviewer_id"],
                    r["action"],
                    _safe_json(r["previous_state_json"], {}),
                    _safe_json(r["new_state_json"], {}),
                    r["notes"],
                    r["created_at"],
                ],
            ),
        )

        # 11. Demand Stage History
        _run_table(
            "demand_stage_history",
            "demand_stage_history",
            "SELECT * FROM demand_stage_history ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "subject_id", "subject_title", "product_category",
                    "current_stage", "previous_stage", "transitioned_at", "observation_volume",
                    "normalized_growth_rate", "acceleration", "persistence_score",
                    "source_diversity_score", "independent_source_count", "collection_bias_adjusted",
                    "window_buckets", "thresholds_used", "explanation", "confidence_label",
                    "limitations", "supporting_observation_ids", "recorded_at", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["subject_id"],
                    r["subject_title"],
                    r["product_category"],
                    r["current_stage"],
                    r["previous_stage"],
                    r["transitioned_at"],
                    r["observation_volume"],
                    r["normalized_growth_rate"],
                    r["acceleration"],
                    r["persistence_score"],
                    r["source_diversity_score"],
                    r["independent_source_count"],
                    bool(r["collection_bias_adjusted"]),
                    _safe_json(r["window_buckets_json"], []),
                    _safe_json(r["thresholds_used_json"], {}),
                    r["explanation"],
                    r["confidence_label"],
                    r["limitations"],
                    _safe_json(r["supporting_observation_ids_json"], []),
                    r["recorded_at"],
                    r["created_at"],
                ],
            ),
        )

        # 12. Competitor Offerings
        _run_table(
            "competitor_offerings",
            "competitor_offerings",
            "SELECT * FROM competitor_offerings ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "brand_name", "product_name", "product_category",
                    "product_description", "target_segment", "claimed_features",
                    "price_info", "geography", "source_url", "last_observed_at",
                    "provenance", "linked_problem_ids", "archived_at", "created_at", "updated_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["brand_name"],
                    r["product_name"],
                    r["product_category"],
                    r["product_description"],
                    r["target_segment"],
                    _safe_json(r["claimed_features_json"], []),
                    r["price_info"],
                    r["geography"],
                    r["source_url"],
                    r["last_observed_at"],
                    _safe_json(r["provenance_json"], {}),
                    _safe_json(r["linked_problem_ids_json"], []),
                    _row_get(r, "archived_at"),
                    r["created_at"],
                    r["updated_at"],
                ],
            ),
        )

        # 13. Market Gap Assessments
        _run_table(
            "market_gap_assessments",
            "market_gap_assessments",
            "SELECT * FROM market_gap_assessments ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "problem_classification_id", "gap_label",
                    "composite_gap_score", "dimension_scores", "dimension_weights",
                    "adequately_served_needs", "partially_served_needs",
                    "underserved_needs", "underserved_segments",
                    "compared_competitor_ids", "supporting_observation_ids",
                    "explanation", "limitations", "confidence_label",
                    "assessed_at", "created_at", "updated_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["problem_classification_id"]),
                    r["gap_label"],
                    r["composite_gap_score"],
                    _safe_json(r["dimension_scores_json"], {}),
                    _safe_json(r["dimension_weights_json"], {}),
                    _safe_json(r["adequately_served_needs_json"], []),
                    _safe_json(r["partially_served_needs_json"], []),
                    _safe_json(r["underserved_needs_json"], []),
                    _safe_json(r["underserved_segments_json"], []),
                    _safe_json(r["compared_competitor_ids_json"], []),
                    _safe_json(r["supporting_observation_ids_json"], []),
                    r["explanation"],
                    r["limitations"],
                    r["confidence_label"],
                    r["assessed_at"],
                    r["created_at"],
                    r["updated_at"],
                ],
            ),
        )

        # 14. Research Conversations
        _run_table(
            "research_conversations",
            "research_conversations",
            "SELECT * FROM research_conversations ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                ["id", "tenant_id", "user_id", "title", "created_at", "updated_at"],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["user_id"],
                    r["title"],
                    r["created_at"],
                    r["updated_at"],
                ],
            ),
        )

        # 15. Research Messages
        _run_table(
            "research_messages",
            "research_messages",
            "SELECT * FROM research_messages ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "conversation_id", "role", "research_mode",
                    "content", "structured_answer", "confidence_label", "limitations",
                    "model_provider", "model_name", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["conversation_id"]),
                    r["role"],
                    r["research_mode"],
                    r["content"],
                    _safe_json(r["structured_answer_json"], None),
                    r["confidence_label"],
                    r["limitations"],
                    r["model_provider"],
                    r["model_name"],
                    r["created_at"],
                ],
            ),
        )

        # 16. Research Citations
        _run_table(
            "research_citations",
            "research_citations",
            "SELECT * FROM research_citations ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "message_id", "reference_type", "reference_id",
                    "source_name", "source_type", "source_date", "excerpt",
                    "original_url", "evidence_status", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["message_id"]),
                    r["reference_type"],
                    r["reference_id"],
                    r["source_name"],
                    r["source_type"],
                    r["source_date"],
                    r["excerpt"],
                    r["original_url"],
                    r["evidence_status"],
                    r["created_at"],
                ],
            ),
        )

        # 17. Forecasts
        _run_table(
            "forecasts",
            "forecasts",
            "SELECT * FROM forecasts ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "target_type", "subject_id", "subject_title",
                    "product_category", "baseline_value", "horizon_days",
                    "prediction_date", "target_date", "predicted_value",
                    "predicted_lower", "predicted_upper", "predicted_direction",
                    "historical_window", "model_name", "model_version",
                    "baseline_model_name", "baseline_predicted_value",
                    "confidence_explanation", "assumptions", "evidence_references",
                    "limitations", "evaluation_status", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["target_type"],
                    r["subject_id"],
                    r["subject_title"],
                    r["product_category"],
                    r["baseline_value"],
                    r["horizon_days"],
                    r["prediction_date"],
                    r["target_date"],
                    r["predicted_value"],
                    r["predicted_lower"],
                    r["predicted_upper"],
                    r["predicted_direction"],
                    _safe_json(r["historical_window_json"], []),
                    r["model_name"],
                    r["model_version"],
                    r["baseline_model_name"],
                    r["baseline_predicted_value"],
                    r["confidence_explanation"],
                    _safe_json(r["assumptions_json"], []),
                    _safe_json(r["evidence_references_json"], []),
                    r["limitations"],
                    r["evaluation_status"],
                    r["created_at"],
                ],
            ),
        )

        # 18. Forecast Snapshots
        _run_table(
            "forecast_snapshots",
            "forecast_snapshots",
            "SELECT * FROM forecast_snapshots ORDER BY captured_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "forecast_id", "immutable_payload",
                    "snapshot_hash", "captured_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["forecast_id"]),
                    _safe_json(r["immutable_payload_json"], {}),
                    r["snapshot_hash"],
                    r["captured_at"],
                ],
            ),
        )

        # 19. Forecast Evaluations
        _run_table(
            "forecast_evaluations",
            "forecast_evaluations",
            "SELECT * FROM forecast_evaluations ORDER BY evaluated_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "forecast_id", "actual_value", "mae", "rmse",
                    "mase", "directional_correct", "within_interval",
                    "coverage_limitation_note", "evaluation_status", "evaluated_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["forecast_id"]),
                    r["actual_value"],
                    r["mae"],
                    r["rmse"],
                    r["mase"],
                    None if r["directional_correct"] is None else bool(r["directional_correct"]),
                    None if r["within_interval"] is None else bool(r["within_interval"]),
                    r["coverage_limitation_note"],
                    r["evaluation_status"],
                    r["evaluated_at"],
                ],
            ),
        )

        # 20. Research Reports
        _run_table(
            "research_reports",
            "research_reports",
            "SELECT * FROM research_reports ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "organization_id", "tenant_id", "created_by_ref", "report_type",
                    "title", "executive_summary", "content_json", "evidence_count",
                    "limitations_note", "is_demo", "status", "archived_at",
                    "generated_at", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["created_by"],
                    r["report_type"],
                    r["title"],
                    r["executive_summary"],
                    _safe_json(r["content_json"], {}),
                    r["evidence_count"],
                    r["limitations_note"],
                    bool(r["is_demo"]),
                    r["status"],
                    _row_get(r, "archived_at"),
                    r["generated_at"],
                    r["created_at"],
                ],
            ),
        )

        # 21. Report Evidence Snapshots
        _run_table(
            "report_evidence_snapshots",
            "report_evidence_snapshots",
            "SELECT * FROM report_evidence_snapshots ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "report_id", "snapshot_payload",
                    "observation_ids", "snapshot_hash", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    deterministic_uuid(r["report_id"]),
                    _safe_json(r["snapshot_payload_json"], {}),
                    _safe_json(r["observation_ids_json"], []),
                    r["snapshot_hash"],
                    r["created_at"],
                ],
            ),
        )

        # 22. Audit Logs
        _run_table(
            "audit_logs",
            "audit_logs",
            "SELECT * FROM audit_logs ORDER BY created_at ASC",
            "(id)",
            lambda r: (
                [
                    "id", "tenant_id", "actor_id", "action", "resource_type",
                    "resource_id", "details", "created_at",
                ],
                [
                    deterministic_uuid(r["id"]),
                    deterministic_uuid(r["tenant_id"]),
                    r["actor_id"],
                    r["action"],
                    r["resource_type"],
                    r["resource_id"],
                    _safe_json(r["details_json"], {}),
                    r["created_at"],
                ],
            ),
        )
    finally:
        conn.close()

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Migrate Cuepoint SQLite data to PostgreSQL idempotently.")
    parser.add_argument("--sqlite", required=True, help="Path to source SQLite database file.")
    parser.add_argument("--database-url", default="", help="Target PostgreSQL DATABASE_URL (falls back to env).")
    parser.add_argument("--dry-run", action="store_true", help="Inspect and validate without writing to PostgreSQL.")
    parser.add_argument("--checkpoint", default="", help="Optional JSON checkpoint path for resumable migrations.")
    args = parser.parse_args(argv)

    from app.core.config import get_settings
    from app.services.repositories.postgres_repo import PostgresSignalRepository

    if args.dry_run:
        summary = migrate_sqlite_to_postgres(
            args.sqlite,
            lambda *_args: True,
            dry_run=True,
            checkpoint_path=args.checkpoint or None,
        )
    else:
        dsn = args.database_url or get_settings().database_url
        if not dsn:
            print("ERROR: --database-url or DATABASE_URL environment variable is required for live migration.", file=sys.stderr)
            return 2
        repo = PostgresSignalRepository(dsn)
        summary = migrate_sqlite_to_postgres(
            args.sqlite,
            repo.insert_migrated_row,
            dry_run=False,
            checkpoint_path=args.checkpoint or None,
        )

    print(json.dumps(summary.to_dict(), indent=2))
    return 0 if not summary.failures else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
