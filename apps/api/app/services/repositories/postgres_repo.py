"""Production PostgreSQL + pgvector Repository implementing full Phase 3 CRUD parity.

Enforces explicit tenant_id scoping, parameterized SQL, transactional writes,
UTC ISO-8601 timestamps, safe archival, pagination, and strict pgvector
dimension/model/version space isolation.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Callable

from app.core.security import redact_secrets
from app.services.repositories.base import DatabaseHealth, validate_vector_dimensions
from app.services.storage import utc_now_iso

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover
    psycopg = None  # type: ignore[assignment]
    dict_row = None  # type: ignore[assignment]

NAMESPACE_CUEPOINT = uuid.UUID("7f3b8c52-29ab-4f4c-a9f8-6c1b9e0d3a11")


def to_pg_uuid(raw_id: str | None) -> str | None:
    """Map either native UUID strings or deterministic local IDs to valid PostgreSQL UUIDs."""
    if raw_id is None:
        return None
    try:
        return str(uuid.UUID(str(raw_id)))
    except ValueError:
        return str(uuid.uuid5(NAMESPACE_CUEPOINT, str(raw_id)))


def format_pgvector(vector: list[float]) -> str:
    return "[" + ",".join(f"{float(v):.6f}" for v in vector) + "]"


def _iso(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val)


def _json_load(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    return json.loads(val)


ALLOWED_MIGRATION_TABLES: set[str] = {
    "imported_datasets",
    "observations",
    "observation_duplicates",
    "observation_embedding_vectors",
    "signal_clusters",
    "cluster_memberships",
    "ingestion_jobs",
    "ingestion_job_errors",
    "problem_classifications",
    "classification_reviews",
    "demand_stage_history",
    "competitor_offerings",
    "market_gap_assessments",
    "research_conversations",
    "research_messages",
    "research_citations",
    "forecasts",
    "forecast_snapshots",
    "forecast_evaluations",
    "research_reports",
    "report_evidence_snapshots",
    "audit_logs",
}


JSONB_MIGRATION_COLUMNS: set[str] = {
    "column_mapping",
    "metadata",
    "provenance",
    "raw_payload",
    "evidence_excerpts",
    "original_machine_payload",
    "previous_state",
    "new_state",
    "window_buckets",
    "thresholds_used",
    "dimension_scores",
    "dimension_weights",
    "structured_answer",
    "historical_window",
    "immutable_payload",
    "content_json",
    "snapshot_payload",
    "details",
}


class PostgresSignalRepository:
    """Full Phase 3 CRUD + pgvector repository for Supabase / PostgreSQL."""

    def __init__(
        self,
        database_url: str,
        *,
        connect_fn: Callable[[], Any] | None = None,
    ) -> None:
        if not database_url and connect_fn is None:
            raise ValueError("DATABASE_URL is required for PostgresSignalRepository.")
        self.database_url = database_url
        self._connect_fn = connect_fn

    def _connect(self):
        if self._connect_fn is not None:
            return self._connect_fn()
        if psycopg is None:
            raise RuntimeError("psycopg package is not installed.")
        return psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=5)

    def health(self) -> DatabaseHealth:
        if self._connect_fn is None and psycopg is None:
            return DatabaseHealth(
                provider="postgres",
                status="UNAVAILABLE",
                pgvector_available=False,
                is_production_postgres=True,
                details="psycopg driver is not installed.",
            )
        try:
            with self._connect() as conn, conn.cursor() as cur:
                cur.execute("SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector') AS has_vec")
                row = cur.fetchone()
                has_vec = bool(row["has_vec"]) if row else False
            return DatabaseHealth(
                provider="postgres",
                status="CONNECTED",
                pgvector_available=has_vec,
                is_production_postgres=True,
                details="Connected to PostgreSQL."
                + (" pgvector extension active." if has_vec else " pgvector extension not enabled."),
            )
        except Exception as exc:
            return DatabaseHealth(
                provider="postgres",
                status="UNAVAILABLE",
                pgvector_available=False,
                is_production_postgres=True,
                details=f"PostgreSQL connection failed: {redact_secrets(str(exc))}",
            )

    # ------------------------------------------------------------------
    # pgvector Embeddings & Semantic Retrieval
    # ------------------------------------------------------------------
    def upsert_embedding_vector(
        self,
        *,
        tenant_id: str,
        observation_id: str,
        provider: str,
        model_name: str,
        model_version: str,
        vector: list[float],
        expected_dimensions: int,
    ) -> None:
        validate_vector_dimensions(vector, expected_dimensions, model_name)
        vec_literal = format_pgvector(vector)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.observation_embedding_vectors (
                  tenant_id, observation_id, provider, model_name, model_version, dimensions, embedding
                ) VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                ON CONFLICT (observation_id, model_name, model_version) DO UPDATE SET
                  dimensions = EXCLUDED.dimensions,
                  embedding = EXCLUDED.embedding,
                  provider = EXCLUDED.provider,
                  updated_at = NOW()
                """,
                (
                    to_pg_uuid(tenant_id),
                    to_pg_uuid(observation_id),
                    provider,
                    model_name,
                    model_version,
                    expected_dimensions,
                    vec_literal,
                ),
            )
            conn.commit()

    def semantic_search_observations(
        self,
        tenant_id: str,
        query_vector: list[float],
        *,
        model_name: str,
        model_version: str,
        expected_dimensions: int,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        validate_vector_dimensions(query_vector, expected_dimensions, model_name)
        vec_literal = format_pgvector(query_vector)
        tid = to_pg_uuid(tenant_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT o.id::text AS id,
                       o.tenant_id::text AS tenant_id,
                       o.source_type,
                       o.source_name,
                       o.original_url,
                       o.canonical_url,
                       o.content,
                       o.normalized_content,
                       o.published_at,
                       o.collected_at,
                       o.product_category,
                       o.brand_reference,
                       o.geography,
                       o.record_status::text AS record_status,
                       ROUND((1 - (v.embedding <=> %s::vector))::numeric, 4) AS similarity_score
                FROM public.observation_embedding_vectors v
                JOIN public.observations o ON o.id = v.observation_id
                WHERE v.tenant_id = %s
                  AND o.tenant_id = %s
                  AND v.model_name = %s
                  AND v.model_version = %s
                  AND v.dimensions = %s
                ORDER BY v.embedding <=> %s::vector ASC
                LIMIT %s
                """,
                (
                    vec_literal,
                    tid,
                    tid,
                    model_name,
                    model_version,
                    expected_dimensions,
                    vec_literal,
                    limit,
                ),
            )
            return [dict(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # Problem Classifications & Human Review History
    # ------------------------------------------------------------------
    def _hydrate_classification(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "cluster_id": str(r["cluster_id"]) if r.get("cluster_id") else None,
            "classification_label": r["classification_label"],
            "industry_category": r["industry_category"],
            "product_category": r["product_category"],
            "consumer_problem": r["consumer_problem"],
            "consumer_need": r["consumer_need"],
            "severity": r["severity"],
            "frequency_count": int(r["frequency_count"]),
            "recurrence_summary": r["recurrence_summary"],
            "emotional_intensity": r["emotional_intensity"],
            "existing_workaround": r["existing_workaround"],
            "unmet_need": r["unmet_need"],
            "explicit_purchase_intent": bool(r["explicit_purchase_intent"]),
            "purchase_intent_evidence": r.get("purchase_intent_evidence"),
            "customer_segment": r["customer_segment"],
            "geography": r["geography"],
            "commercial_relevance": float(r["commercial_relevance"]),
            "explanation": r["explanation"],
            "supporting_observation_ids": list(r.get("supporting_observation_ids") or []),
            "evidence_excerpts": _json_load(r.get("evidence_excerpts"), []),
            "confidence_score": float(r["confidence_score"]),
            "confidence_label": r["confidence_label"],
            "model_provider": r["model_provider"],
            "model_name": r["model_name"],
            "model_version": r["model_version"],
            "limitations": r["limitations"],
            "review_status": r["review_status"],
            "record_status": r["record_status"],
            "original_machine_payload": _json_load(r.get("original_machine_payload"), {}),
            "processed_at": _iso(r.get("processed_at")),
            "created_at": _iso(r.get("created_at")),
            "updated_at": _iso(r.get("updated_at")),
        }

    def save_classification(self, record: dict[str, Any]) -> dict[str, Any]:
        cid = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        tid = to_pg_uuid(record["tenant_id"])
        now = utc_now_iso()
        machine_snapshot = {k: v for k, v in record.items() if k != "original_machine_payload"}
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.problem_classifications (
                  id, tenant_id, cluster_id, classification_label, industry_category,
                  product_category, consumer_problem, consumer_need, severity,
                  frequency_count, recurrence_summary, emotional_intensity,
                  existing_workaround, unmet_need, explicit_purchase_intent,
                  purchase_intent_evidence, customer_segment, geography,
                  commercial_relevance, explanation, supporting_observation_ids,
                  evidence_excerpts, confidence_score, confidence_label,
                  model_provider, model_name, model_version, limitations,
                  review_status, record_status, original_machine_payload,
                  processed_at, created_at, updated_at
                ) VALUES (
                  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                  %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb,
                  %s, %s, %s
                )
                RETURNING *
                """,
                (
                    cid,
                    tid,
                    to_pg_uuid(record.get("cluster_id")),
                    record["classification_label"],
                    record["industry_category"],
                    record["product_category"],
                    record["consumer_problem"],
                    record["consumer_need"],
                    record["severity"],
                    record["frequency_count"],
                    record["recurrence_summary"],
                    record["emotional_intensity"],
                    record["existing_workaround"],
                    record["unmet_need"],
                    bool(record.get("explicit_purchase_intent")),
                    record.get("purchase_intent_evidence"),
                    record["customer_segment"],
                    record.get("geography", "Unspecified"),
                    record["commercial_relevance"],
                    record["explanation"],
                    record.get("supporting_observation_ids", []),
                    json.dumps(record.get("evidence_excerpts", [])),
                    record["confidence_score"],
                    record["confidence_label"],
                    record["model_provider"],
                    record["model_name"],
                    record["model_version"],
                    record["limitations"],
                    record.get("review_status", "pending_review"),
                    record.get("record_status", "ANALYZED"),
                    json.dumps(record.get("original_machine_payload", machine_snapshot)),
                    record.get("processed_at") or now,
                    now,
                    now,
                ),
            )
            row = cur.fetchone()
            conn.commit()
        return self._hydrate_classification(dict(row))

    def list_classifications(
        self,
        tenant_id: str,
        review_status: str | None = None,
        *,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if review_status and review_status != "all":
            clauses.append("review_status = %s")
            params.append(review_status)
        params.extend([limit, offset])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.problem_classifications WHERE {' AND '.join(clauses)} "
                "ORDER BY commercial_relevance DESC, created_at DESC LIMIT %s OFFSET %s",
                params,
            )
            return [self._hydrate_classification(dict(r)) for r in cur.fetchall()]

    def get_classification(self, tenant_id: str, classification_id: str) -> dict[str, Any] | None:
        tid = to_pg_uuid(tenant_id)
        cid = to_pg_uuid(classification_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.problem_classifications WHERE tenant_id = %s AND id = %s",
                (tid, cid),
            )
            row = cur.fetchone()
            if not row:
                return None
            cur.execute(
                "SELECT * FROM public.classification_reviews WHERE tenant_id = %s AND classification_id = %s ORDER BY created_at DESC",
                (tid, cid),
            )
            reviews = cur.fetchall()
        hydrated = self._hydrate_classification(dict(row))
        hydrated["review_history"] = [
            {
                "id": str(rv["id"]),
                "reviewer_id": rv["reviewer_id"],
                "action": rv["action"],
                "previous_state": _json_load(rv.get("previous_state"), {}),
                "new_state": _json_load(rv.get("new_state"), {}),
                "notes": rv.get("notes"),
                "created_at": _iso(rv.get("created_at")),
            }
            for rv in reviews
        ]
        return hydrated

    def review_classification(
        self,
        tenant_id: str,
        classification_id: str,
        *,
        reviewer_id: str,
        action: str,
        updates: dict[str, Any] | None = None,
        notes: str | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_classification(tenant_id, classification_id)
        if not existing:
            return None

        editable_cols = {
            "classification_label",
            "consumer_problem",
            "consumer_need",
            "severity",
            "existing_workaround",
            "unmet_need",
            "customer_segment",
            "product_category",
            "explanation",
        }
        now = utc_now_iso()
        sets = ["review_status = %s", "updated_at = %s"]
        params: list[Any] = [action, now]
        applied: dict[str, Any] = {"review_status": action}

        for k, v in (updates or {}).items():
            if k in editable_cols and v is not None:
                sets.append(f"{k} = %s")
                params.append(v)
                applied[k] = v
        if action == "insufficient_evidence":
            sets.append("confidence_label = %s")
            params.append("unsupported")
            applied["confidence_label"] = "unsupported"

        tid = to_pg_uuid(tenant_id)
        cid = to_pg_uuid(classification_id)
        params.extend([tid, cid])
        prev_snapshot = {k: existing[k] for k in applied if k in existing}

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"UPDATE public.problem_classifications SET {', '.join(sets)} WHERE tenant_id = %s AND id = %s",
                params,
            )
            cur.execute(
                """
                INSERT INTO public.classification_reviews (
                  id, tenant_id, classification_id, reviewer_id, action,
                  previous_state, new_state, notes, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    tid,
                    cid,
                    reviewer_id,
                    action,
                    json.dumps(prev_snapshot),
                    json.dumps(applied),
                    notes,
                    now,
                ),
            )
            conn.commit()
        return self.get_classification(tenant_id, classification_id)

    def archive_classification(self, tenant_id: str, classification_id: str) -> bool:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.problem_classifications SET archived_at = NOW(), updated_at = NOW() WHERE tenant_id = %s AND id = %s AND archived_at IS NULL",
                (to_pg_uuid(tenant_id), to_pg_uuid(classification_id)),
            )
            changed = cur.rowcount > 0
            conn.commit()
        return changed

    # ------------------------------------------------------------------
    # Demand Stage History
    # ------------------------------------------------------------------
    def _hydrate_demand(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "subject_id": r["subject_id"],
            "subject_title": r["subject_title"],
            "product_category": r.get("product_category"),
            "current_stage": r["current_stage"],
            "previous_stage": r.get("previous_stage"),
            "transitioned_at": _iso(r.get("transitioned_at")),
            "observation_volume": int(r["observation_volume"]),
            "normalized_growth_rate": float(r["normalized_growth_rate"]) if r.get("normalized_growth_rate") is not None else None,
            "acceleration": float(r["acceleration"]) if r.get("acceleration") is not None else None,
            "persistence_score": float(r["persistence_score"]),
            "source_diversity_score": float(r["source_diversity_score"]),
            "independent_source_count": int(r["independent_source_count"]),
            "collection_bias_adjusted": bool(r["collection_bias_adjusted"]),
            "window_buckets": _json_load(r.get("window_buckets"), []),
            "thresholds_used": _json_load(r.get("thresholds_used"), {}),
            "explanation": r["explanation"],
            "confidence_label": r["confidence_label"],
            "limitations": r["limitations"],
            "supporting_observation_ids": list(r.get("supporting_observation_ids") or []),
            "recorded_at": _iso(r.get("recorded_at")),
        }

    def record_demand_stage(self, record: dict[str, Any]) -> dict[str, Any]:
        did = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.demand_stage_history (
                  id, tenant_id, subject_id, subject_title, product_category,
                  current_stage, previous_stage, transitioned_at, observation_volume,
                  normalized_growth_rate, acceleration, persistence_score,
                  source_diversity_score, independent_source_count, collection_bias_adjusted,
                  window_buckets, thresholds_used, explanation, confidence_label,
                  limitations, supporting_observation_ids, recorded_at, created_at
                ) VALUES (
                  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                  %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s, %s
                )
                RETURNING *
                """,
                (
                    did,
                    to_pg_uuid(record["tenant_id"]),
                    record["subject_id"],
                    record["subject_title"],
                    record.get("product_category"),
                    record["current_stage"],
                    record.get("previous_stage"),
                    record.get("transitioned_at"),
                    record["observation_volume"],
                    record.get("normalized_growth_rate"),
                    record.get("acceleration"),
                    record.get("persistence_score", 0.0),
                    record.get("source_diversity_score", 0.0),
                    record.get("independent_source_count", 0),
                    bool(record.get("collection_bias_adjusted", True)),
                    json.dumps(record.get("window_buckets", [])),
                    json.dumps(record.get("thresholds_used", {})),
                    record["explanation"],
                    record["confidence_label"],
                    record["limitations"],
                    record.get("supporting_observation_ids", []),
                    record.get("recorded_at") or now,
                    now,
                ),
            )
            row = cur.fetchone()
            conn.commit()
        return self._hydrate_demand(dict(row))

    def list_demand_history(
        self,
        tenant_id: str,
        subject_id: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if subject_id:
            clauses.append("subject_id = %s")
            params.append(subject_id)
        params.extend([limit, offset])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.demand_stage_history WHERE {' AND '.join(clauses)} "
                "ORDER BY recorded_at DESC, created_at DESC LIMIT %s OFFSET %s",
                params,
            )
            return [self._hydrate_demand(dict(r)) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # Competitor Offerings & Market-Gap Assessments
    # ------------------------------------------------------------------
    def _hydrate_competitor(self, r: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "brand_name": r["brand_name"],
            "product_name": r["product_name"],
            "product_category": r["product_category"],
            "product_description": r["product_description"],
            "target_segment": r.get("target_segment"),
            "claimed_features": list(r.get("claimed_features") or []),
            "price_info": r.get("price_info"),
            "geography": r.get("geography") or "Global",
            "source_url": r.get("source_url"),
            "last_observed_at": _iso(r.get("last_observed_at")),
            "provenance": _json_load(r.get("provenance"), {}),
            "linked_problem_ids": list(r.get("linked_problem_ids") or []),
            "created_at": _iso(r.get("created_at")),
        }

    def create_competitor_offering(self, record: dict[str, Any]) -> dict[str, Any]:
        oid = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.competitor_offerings (
                  id, tenant_id, brand_name, product_name, product_category,
                  product_description, target_segment, claimed_features, price_info,
                  geography, source_url, last_observed_at, provenance,
                  linked_problem_ids, created_at, updated_at
                ) VALUES (
                  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s
                )
                RETURNING *
                """,
                (
                    oid,
                    to_pg_uuid(record["tenant_id"]),
                    record["brand_name"],
                    record["product_name"],
                    record["product_category"],
                    record["product_description"],
                    record.get("target_segment"),
                    record.get("claimed_features", []),
                    record.get("price_info"),
                    record.get("geography", "Global"),
                    record.get("source_url"),
                    record.get("last_observed_at") or now,
                    json.dumps(record.get("provenance", {})),
                    record.get("linked_problem_ids", []),
                    now,
                    now,
                ),
            )
            row = cur.fetchone()
            conn.commit()
        return self._hydrate_competitor(dict(row))

    def list_competitor_offerings(
        self,
        tenant_id: str,
        category: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if category and category != "all":
            clauses.append("LOWER(product_category) LIKE %s")
            params.append(f"%{category.lower()}%")
        params.extend([limit, offset])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.competitor_offerings WHERE {' AND '.join(clauses)} "
                "ORDER BY created_at DESC LIMIT %s OFFSET %s",
                params,
            )
            return [self._hydrate_competitor(dict(r)) for r in cur.fetchall()]

    def archive_competitor_offering(self, tenant_id: str, offering_id: str) -> bool:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE public.competitor_offerings SET archived_at = NOW(), updated_at = NOW() WHERE tenant_id = %s AND id = %s AND archived_at IS NULL",
                (to_pg_uuid(tenant_id), to_pg_uuid(offering_id)),
            )
            changed = cur.rowcount > 0
            conn.commit()
        return changed

    def save_market_gap(self, record: dict[str, Any]) -> dict[str, Any]:
        gid = to_pg_uuid(record.get("id")) or str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.market_gap_assessments (
                  id, tenant_id, problem_classification_id, gap_label, composite_gap_score,
                  dimension_scores, dimension_weights, adequately_served_needs,
                  partially_served_needs, underserved_needs, underserved_segments,
                  compared_competitor_ids, supporting_observation_ids, explanation,
                  limitations, confidence_label, assessed_at, created_at, updated_at
                ) VALUES (
                  %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s, %s,
                  %s, %s, %s, %s, %s, %s
                )
                """,
                (
                    gid,
                    to_pg_uuid(record["tenant_id"]),
                    to_pg_uuid(record["problem_classification_id"]),
                    record["gap_label"],
                    record["composite_gap_score"],
                    json.dumps(record.get("dimension_scores", {})),
                    json.dumps(record.get("dimension_weights", {})),
                    record.get("adequately_served_needs", []),
                    record.get("partially_served_needs", []),
                    record.get("underserved_needs", []),
                    record.get("underserved_segments", []),
                    record.get("compared_competitor_ids", []),
                    record.get("supporting_observation_ids", []),
                    record["explanation"],
                    record["limitations"],
                    record["confidence_label"],
                    now,
                    now,
                    now,
                ),
            )
            conn.commit()
        matches = [g for g in self.list_market_gaps(record["tenant_id"]) if g["id"] == gid]
        return matches[0] if matches else {"id": gid, **record}

    def list_market_gaps(
        self, tenant_id: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT g.*, p.classification_label, p.consumer_problem, p.product_category
                FROM public.market_gap_assessments g
                JOIN public.problem_classifications p ON p.id = g.problem_classification_id
                WHERE g.tenant_id = %s
                ORDER BY g.composite_gap_score DESC, g.assessed_at DESC
                LIMIT %s OFFSET %s
                """,
                (to_pg_uuid(tenant_id), limit, offset),
            )
            rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "tenant_id": str(r["tenant_id"]),
                "problem_classification_id": str(r["problem_classification_id"]),
                "problem_title": r["classification_label"],
                "consumer_problem": r["consumer_problem"],
                "product_category": r["product_category"],
                "gap_label": r["gap_label"],
                "composite_gap_score": float(r["composite_gap_score"]),
                "dimension_scores": _json_load(r.get("dimension_scores"), {}),
                "dimension_weights": _json_load(r.get("dimension_weights"), {}),
                "adequately_served_needs": list(r.get("adequately_served_needs") or []),
                "partially_served_needs": list(r.get("partially_served_needs") or []),
                "underserved_needs": list(r.get("underserved_needs") or []),
                "underserved_segments": list(r.get("underserved_segments") or []),
                "compared_competitor_ids": list(r.get("compared_competitor_ids") or []),
                "supporting_observation_ids": list(r.get("supporting_observation_ids") or []),
                "explanation": r["explanation"],
                "limitations": r["limitations"],
                "confidence_label": r["confidence_label"],
                "assessed_at": _iso(r.get("assessed_at")),
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Ask Cuepoint Conversations, Messages & Citations
    # ------------------------------------------------------------------
    def create_conversation(self, tenant_id: str, user_id: str, title: str) -> dict[str, Any]:
        cid = str(uuid.uuid4())
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.research_conversations (id, tenant_id, user_id, title, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (cid, to_pg_uuid(tenant_id), user_id, title[:160], now, now),
            )
            r = dict(cur.fetchone())
            conn.commit()
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "user_id": r["user_id"],
            "title": r["title"],
            "created_at": _iso(r["created_at"]),
            "updated_at": _iso(r["updated_at"]),
        }

    def list_conversations(self, tenant_id: str, user_id: str | None = None) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s", "archived_at IS NULL"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if user_id:
            clauses.append("user_id = %s")
            params.append(user_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.research_conversations WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC",
                params,
            )
            return [
                {
                    "id": str(r["id"]),
                    "tenant_id": str(r["tenant_id"]),
                    "user_id": r["user_id"],
                    "title": r["title"],
                    "created_at": _iso(r["created_at"]),
                    "updated_at": _iso(r["updated_at"]),
                }
                for r in cur.fetchall()
            ]

    def rename_conversation(self, tenant_id: str, conversation_id: str, title: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.research_conversations
                SET title = %s, updated_at = %s
                WHERE tenant_id = %s AND id = %s
                RETURNING *
                """,
                (title[:160], now, to_pg_uuid(tenant_id), to_pg_uuid(conversation_id)),
            )
            r = cur.fetchone()
            conn.commit()
        if not r:
            return None
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "user_id": r["user_id"],
            "title": r["title"],
            "created_at": _iso(r["created_at"]),
            "updated_at": _iso(r["updated_at"]),
        }

    def delete_conversation(self, tenant_id: str, conversation_id: str) -> bool:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM public.research_conversations WHERE tenant_id = %s AND id = %s",
                (to_pg_uuid(tenant_id), to_pg_uuid(conversation_id)),
            )
            deleted = cur.rowcount > 0
            conn.commit()
        return deleted

    def add_research_message(
        self, record: dict[str, Any], citations: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        mid = str(uuid.uuid4())
        now = utc_now_iso()
        tid = to_pg_uuid(record["tenant_id"])
        conv_id = to_pg_uuid(record["conversation_id"])
        saved_citations: list[dict[str, Any]] = []
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.research_messages (
                  id, tenant_id, conversation_id, role, research_mode, content,
                  structured_answer, confidence_label, limitations,
                  model_provider, model_name, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s)
                """,
                (
                    mid,
                    tid,
                    conv_id,
                    record["role"],
                    record.get("research_mode"),
                    record["content"],
                    json.dumps(record.get("structured_answer")) if record.get("structured_answer") else None,
                    record.get("confidence_label"),
                    record.get("limitations"),
                    record.get("model_provider"),
                    record.get("model_name"),
                    now,
                ),
            )
            cur.execute(
                "UPDATE public.research_conversations SET updated_at = %s WHERE tenant_id = %s AND id = %s",
                (now, tid, conv_id),
            )
            for cit in citations or []:
                cit_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO public.research_citations (
                      id, tenant_id, message_id, reference_type, reference_id,
                      source_name, source_type, source_date, excerpt,
                      original_url, evidence_status, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        cit_id,
                        tid,
                        mid,
                        cit["reference_type"],
                        cit["reference_id"],
                        cit["source_name"],
                        cit["source_type"],
                        cit.get("source_date"),
                        cit["excerpt"],
                        cit.get("original_url"),
                        cit["evidence_status"],
                        now,
                    ),
                )
                saved_citations.append({**cit, "id": cit_id})
            conn.commit()
        return {"id": mid, **record, "citations": saved_citations, "created_at": now}

    def get_conversation_messages(self, tenant_id: str, conversation_id: str) -> list[dict[str, Any]]:
        tid = to_pg_uuid(tenant_id)
        conv_id = to_pg_uuid(conversation_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.research_messages WHERE tenant_id = %s AND conversation_id = %s ORDER BY created_at ASC",
                (tid, conv_id),
            )
            msgs = cur.fetchall()
            out: list[dict[str, Any]] = []
            for r in msgs:
                cur.execute(
                    "SELECT * FROM public.research_citations WHERE tenant_id = %s AND message_id = %s ORDER BY created_at ASC",
                    (tid, r["id"]),
                )
                cits = [dict(c) for c in cur.fetchall()]
                out.append(
                    {
                        "id": str(r["id"]),
                        "conversation_id": str(r["conversation_id"]),
                        "role": r["role"],
                        "research_mode": r.get("research_mode"),
                        "content": r["content"],
                        "structured_answer": _json_load(r.get("structured_answer"), None),
                        "confidence_label": r.get("confidence_label"),
                        "limitations": r.get("limitations"),
                        "model_provider": r.get("model_provider"),
                        "model_name": r.get("model_name"),
                        "citations": cits,
                        "created_at": _iso(r.get("created_at")),
                    }
                )
        return out

    # ------------------------------------------------------------------
    # Forecast Ledger: Immutable Snapshots & Evaluations
    # ------------------------------------------------------------------
    def _hydrate_forecast(self, r: dict[str, Any], snap: dict[str, Any] | None, evals: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "id": str(r["id"]),
            "tenant_id": str(r["tenant_id"]),
            "target_type": r["target_type"],
            "subject_id": r["subject_id"],
            "subject_title": r["subject_title"],
            "product_category": r.get("product_category"),
            "baseline_value": float(r["baseline_value"]),
            "horizon_days": int(r["horizon_days"]),
            "prediction_date": _iso(r["prediction_date"]),
            "target_date": _iso(r["target_date"]),
            "predicted_value": float(r["predicted_value"]),
            "predicted_lower": float(r["predicted_lower"]) if r.get("predicted_lower") is not None else None,
            "predicted_upper": float(r["predicted_upper"]) if r.get("predicted_upper") is not None else None,
            "predicted_direction": r["predicted_direction"],
            "historical_window": _json_load(r.get("historical_window"), []),
            "model_name": r["model_name"],
            "model_version": r["model_version"],
            "baseline_model_name": r["baseline_model_name"],
            "baseline_predicted_value": float(r["baseline_predicted_value"]),
            "confidence_explanation": r["confidence_explanation"],
            "assumptions": list(r.get("assumptions") or []),
            "evidence_references": list(r.get("evidence_references") or []),
            "limitations": r["limitations"],
            "evaluation_status": r["evaluation_status"],
            "snapshot_hash": snap["snapshot_hash"] if snap else None,
            "evaluations": [
                {
                    "id": str(e["id"]),
                    "actual_value": float(e["actual_value"]) if e.get("actual_value") is not None else None,
                    "mae": float(e["mae"]) if e.get("mae") is not None else None,
                    "rmse": float(e["rmse"]) if e.get("rmse") is not None else None,
                    "mase": float(e["mase"]) if e.get("mase") is not None else None,
                    "directional_correct": e.get("directional_correct"),
                    "within_interval": e.get("within_interval"),
                    "coverage_limitation_note": e.get("coverage_limitation_note"),
                    "evaluation_status": e["evaluation_status"],
                    "evaluated_at": _iso(e.get("evaluated_at")),
                }
                for e in evals
            ],
            "created_at": _iso(r.get("created_at")),
        }

    def create_forecast(self, forecast: dict[str, Any], snapshot_hash: str) -> dict[str, Any]:
        fid = to_pg_uuid(forecast.get("id")) or str(uuid.uuid4())
        tid = to_pg_uuid(forecast["tenant_id"])
        now = utc_now_iso()
        payload_with_id = {**forecast, "id": fid, "created_at": now}
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.forecasts (
                  id, tenant_id, target_type, subject_id, subject_title, product_category,
                  baseline_value, horizon_days, prediction_date, target_date,
                  predicted_value, predicted_lower, predicted_upper, predicted_direction,
                  historical_window, model_name, model_version, baseline_model_name,
                  baseline_predicted_value, confidence_explanation, assumptions,
                  evidence_references, limitations, evaluation_status, created_at
                ) VALUES (
                  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                  %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                (
                    fid,
                    tid,
                    forecast["target_type"],
                    forecast["subject_id"],
                    forecast["subject_title"],
                    forecast.get("product_category"),
                    forecast["baseline_value"],
                    forecast["horizon_days"],
                    forecast["prediction_date"],
                    forecast["target_date"],
                    forecast["predicted_value"],
                    forecast.get("predicted_lower"),
                    forecast.get("predicted_upper"),
                    forecast["predicted_direction"],
                    json.dumps(forecast.get("historical_window", [])),
                    forecast["model_name"],
                    forecast["model_version"],
                    forecast["baseline_model_name"],
                    forecast["baseline_predicted_value"],
                    forecast["confidence_explanation"],
                    forecast.get("assumptions", []),
                    forecast.get("evidence_references", []),
                    forecast["limitations"],
                    forecast.get("evaluation_status", "PENDING_OUTCOME"),
                    now,
                ),
            )
            cur.execute(
                """
                INSERT INTO public.forecast_snapshots (id, tenant_id, forecast_id, immutable_payload, snapshot_hash, captured_at)
                VALUES (%s, %s, %s, %s::jsonb, %s, %s)
                """,
                (str(uuid.uuid4()), tid, fid, json.dumps(payload_with_id, sort_keys=True), snapshot_hash, now),
            )
            conn.commit()
        return self.get_forecast(forecast["tenant_id"], fid)  # type: ignore[return-value]

    def list_forecasts(
        self,
        tenant_id: str,
        status: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = %s"]
        params: list[Any] = [to_pg_uuid(tenant_id)]
        if status and status != "all":
            clauses.append("evaluation_status = %s")
            params.append(status)
        params.extend([limit, offset])
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM public.forecasts WHERE {' AND '.join(clauses)} "
                "ORDER BY prediction_date DESC, created_at DESC LIMIT %s OFFSET %s",
                params,
            )
            rows = cur.fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                cur.execute(
                    "SELECT * FROM public.forecast_snapshots WHERE forecast_id = %s LIMIT 1",
                    (r["id"],),
                )
                snap = cur.fetchone()
                cur.execute(
                    "SELECT * FROM public.forecast_evaluations WHERE forecast_id = %s ORDER BY evaluated_at DESC",
                    (r["id"],),
                )
                evals = cur.fetchall()
                out.append(self._hydrate_forecast(dict(r), dict(snap) if snap else None, [dict(e) for e in evals]))
        return out

    def get_forecast(self, tenant_id: str, forecast_id: str) -> dict[str, Any] | None:
        tid = to_pg_uuid(tenant_id)
        fid = to_pg_uuid(forecast_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.forecasts WHERE tenant_id = %s AND id = %s",
                (tid, fid),
            )
            r = cur.fetchone()
            if not r:
                return None
            cur.execute(
                "SELECT * FROM public.forecast_snapshots WHERE forecast_id = %s LIMIT 1", (r["id"],)
            )
            snap = cur.fetchone()
            cur.execute(
                "SELECT * FROM public.forecast_evaluations WHERE forecast_id = %s ORDER BY evaluated_at DESC",
                (r["id"],),
            )
            evals = cur.fetchall()
        return self._hydrate_forecast(dict(r), dict(snap) if snap else None, [dict(e) for e in evals])

    def record_forecast_evaluation(self, evaluation: dict[str, Any]) -> dict[str, Any]:
        tid = to_pg_uuid(evaluation["tenant_id"])
        fid = to_pg_uuid(evaluation["forecast_id"])
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.forecast_evaluations (
                  id, tenant_id, forecast_id, actual_value, mae, rmse, mase,
                  directional_correct, within_interval, coverage_limitation_note,
                  evaluation_status, evaluated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    tid,
                    fid,
                    evaluation.get("actual_value"),
                    evaluation.get("mae"),
                    evaluation.get("rmse"),
                    evaluation.get("mase"),
                    evaluation.get("directional_correct"),
                    evaluation.get("within_interval"),
                    evaluation.get("coverage_limitation_note"),
                    evaluation["evaluation_status"],
                    now,
                ),
            )
            cur.execute(
                "UPDATE public.forecasts SET evaluation_status = %s WHERE tenant_id = %s AND id = %s",
                (evaluation["evaluation_status"], tid, fid),
            )
            conn.commit()
        return self.get_forecast(evaluation["tenant_id"], evaluation["forecast_id"])  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Reports & Immutable Evidence Snapshots
    # ------------------------------------------------------------------
    def save_report(
        self,
        report: dict[str, Any],
        snapshot_payload: dict[str, Any],
        observation_ids: list[str],
        snapshot_hash: str,
    ) -> dict[str, Any]:
        rid = to_pg_uuid(report.get("id")) or str(uuid.uuid4())
        tid = to_pg_uuid(report["tenant_id"])
        now = utc_now_iso()
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.research_reports (
                  id, organization_id, tenant_id, created_by_ref, report_type, title,
                  executive_summary, content_json, evidence_count, limitations_note,
                  is_demo, status, generated_at, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s)
                """,
                (
                    rid,
                    tid,
                    tid,
                    report["created_by"],
                    report["report_type"],
                    report["title"],
                    report["executive_summary"],
                    json.dumps(report["content"]),
                    report["evidence_count"],
                    report["limitations_note"],
                    bool(report.get("is_demo")),
                    report.get("status", "completed"),
                    now,
                    now,
                ),
            )
            cur.execute(
                """
                INSERT INTO public.report_evidence_snapshots (
                  id, tenant_id, report_id, snapshot_payload, observation_ids, snapshot_hash, created_at
                ) VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s)
                """,
                (
                    str(uuid.uuid4()),
                    tid,
                    rid,
                    json.dumps(snapshot_payload, sort_keys=True),
                    observation_ids,
                    snapshot_hash,
                    now,
                ),
            )
            conn.commit()
        return self.get_report(report["tenant_id"], rid)  # type: ignore[return-value]

    def list_reports(
        self, tenant_id: str, *, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        tid = to_pg_uuid(tenant_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.*, s.snapshot_hash, s.observation_ids
                FROM public.research_reports r
                LEFT JOIN public.report_evidence_snapshots s ON s.report_id = r.id
                WHERE COALESCE(r.tenant_id, r.organization_id) = %s AND r.archived_at IS NULL
                ORDER BY r.generated_at DESC
                LIMIT %s OFFSET %s
                """,
                (tid, limit, offset),
            )
            rows = cur.fetchall()
        return [
            {
                "id": str(r["id"]),
                "tenant_id": str(r.get("tenant_id") or r.get("organization_id")),
                "created_by": r.get("created_by_ref") or str(r.get("created_by") or ""),
                "report_type": r["report_type"],
                "title": r["title"],
                "executive_summary": r["executive_summary"],
                "content": _json_load(r.get("content_json"), {}),
                "evidence_count": int(r["evidence_count"]),
                "limitations_note": r["limitations_note"],
                "is_demo": bool(r["is_demo"]),
                "status": r.get("status") or "completed",
                "snapshot_hash": r.get("snapshot_hash"),
                "observation_ids": list(r.get("observation_ids") or []),
                "generated_at": _iso(r.get("generated_at")),
            }
            for r in rows
        ]

    def get_report(self, tenant_id: str, report_id: str) -> dict[str, Any] | None:
        tid = to_pg_uuid(tenant_id)
        rid = to_pg_uuid(report_id)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.*, s.snapshot_hash, s.observation_ids
                FROM public.research_reports r
                LEFT JOIN public.report_evidence_snapshots s ON s.report_id = r.id
                WHERE COALESCE(r.tenant_id, r.organization_id) = %s AND r.id = %s
                """,
                (tid, rid),
            )
            r = cur.fetchone()
        if not r:
            return None
        return {
            "id": str(r["id"]),
            "tenant_id": str(r.get("tenant_id") or r.get("organization_id")),
            "created_by": r.get("created_by_ref") or str(r.get("created_by") or ""),
            "report_type": r["report_type"],
            "title": r["title"],
            "executive_summary": r["executive_summary"],
            "content": _json_load(r.get("content_json"), {}),
            "evidence_count": int(r["evidence_count"]),
            "limitations_note": r["limitations_note"],
            "is_demo": bool(r["is_demo"]),
            "status": r.get("status") or "completed",
            "snapshot_hash": r.get("snapshot_hash"),
            "observation_ids": list(r.get("observation_ids") or []),
            "generated_at": _iso(r.get("generated_at")),
        }

    # ------------------------------------------------------------------
    # Audit Logs
    # ------------------------------------------------------------------
    def write_audit_log(
        self,
        tenant_id: str,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.audit_logs (id, tenant_id, actor_id, action, resource_type, resource_id, details, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                """,
                (
                    str(uuid.uuid4()),
                    to_pg_uuid(tenant_id),
                    actor_id,
                    action,
                    resource_type,
                    resource_id,
                    json.dumps(details or {}),
                    utc_now_iso(),
                ),
            )
            conn.commit()

    def list_audit_logs(
        self, tenant_id: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.audit_logs WHERE tenant_id = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
                (to_pg_uuid(tenant_id), limit, offset),
            )
            return [
                {
                    "id": str(r["id"]),
                    "tenant_id": str(r["tenant_id"]),
                    "actor_id": r["actor_id"],
                    "action": r["action"],
                    "resource_type": r["resource_type"],
                    "resource_id": r.get("resource_id"),
                    "details": _json_load(r.get("details"), {}),
                    "created_at": _iso(r.get("created_at")),
                }
                for r in cur.fetchall()
            ]

    # ------------------------------------------------------------------
    # Idempotent Data Migration Insert Helper (All Phase 2 + Phase 3 Tables)
    # ------------------------------------------------------------------
    def insert_migrated_row(
        self, table: str, columns: list[str], values: list[Any], conflict_clause: str
    ) -> bool:
        if table not in ALLOWED_MIGRATION_TABLES:
            raise ValueError(f"Unsupported migration target table '{table}'.")
        placeholders = ", ".join(
            [
                "%s::vector"
                if col == "embedding"
                else ("%s::jsonb" if col in JSONB_MIGRATION_COLUMNS else "%s")
                for col in columns
            ]
        )
        col_list = ", ".join(columns)
        serialized: list[Any] = []
        for col, v in zip(columns, values):
            if col == "embedding" and isinstance(v, list):
                serialized.append(format_pgvector(v))
            elif col in JSONB_MIGRATION_COLUMNS:
                serialized.append(None if v is None else json.dumps(v))
            elif isinstance(v, dict):
                serialized.append(json.dumps(v))
            else:
                serialized.append(v)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO public.{table} ({col_list}) VALUES ({placeholders}) ON CONFLICT {conflict_clause} DO NOTHING",
                serialized,
            )
            inserted = cur.rowcount > 0
            conn.commit()
            return inserted
