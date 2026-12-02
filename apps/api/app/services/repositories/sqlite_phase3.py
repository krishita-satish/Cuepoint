"""SQLite Phase 3 Intelligence Repository extending Phase 2 SignalStore cleanly."""
from __future__ import annotations

import json
import uuid
from typing import Any

from app.services.embeddings import cosine_similarity
from app.services.repositories.base import DatabaseHealth, validate_vector_dimensions
from app.services.storage import SignalStore, utc_now_iso

PHASE3_SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS problem_classifications (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  cluster_id TEXT,
  classification_label TEXT NOT NULL,
  industry_category TEXT NOT NULL,
  product_category TEXT NOT NULL,
  consumer_problem TEXT NOT NULL,
  consumer_need TEXT NOT NULL,
  severity TEXT NOT NULL,
  frequency_count INTEGER NOT NULL DEFAULT 0,
  recurrence_summary TEXT NOT NULL,
  emotional_intensity TEXT NOT NULL,
  existing_workaround TEXT NOT NULL,
  unmet_need TEXT NOT NULL,
  explicit_purchase_intent INTEGER NOT NULL DEFAULT 0,
  purchase_intent_evidence TEXT,
  customer_segment TEXT NOT NULL,
  geography TEXT NOT NULL DEFAULT 'Unspecified',
  commercial_relevance REAL NOT NULL DEFAULT 0,
  explanation TEXT NOT NULL,
  supporting_observation_ids_json TEXT NOT NULL DEFAULT '[]',
  evidence_excerpts_json TEXT NOT NULL DEFAULT '[]',
  confidence_score REAL NOT NULL DEFAULT 0,
  confidence_label TEXT NOT NULL,
  model_provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  limitations TEXT NOT NULL,
  review_status TEXT NOT NULL DEFAULT 'pending_review',
  record_status TEXT NOT NULL DEFAULT 'ANALYZED',
  original_machine_payload_json TEXT NOT NULL DEFAULT '{}',
  processed_at TEXT NOT NULL,
  archived_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classification_reviews (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  classification_id TEXT NOT NULL REFERENCES problem_classifications(id) ON DELETE CASCADE,
  reviewer_id TEXT NOT NULL,
  action TEXT NOT NULL,
  previous_state_json TEXT NOT NULL DEFAULT '{}',
  new_state_json TEXT NOT NULL DEFAULT '{}',
  notes TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS demand_stage_history (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  subject_title TEXT NOT NULL,
  product_category TEXT,
  current_stage TEXT NOT NULL,
  previous_stage TEXT,
  transitioned_at TEXT,
  observation_volume INTEGER NOT NULL DEFAULT 0,
  normalized_growth_rate REAL,
  acceleration REAL,
  persistence_score REAL NOT NULL DEFAULT 0,
  source_diversity_score REAL NOT NULL DEFAULT 0,
  independent_source_count INTEGER NOT NULL DEFAULT 0,
  collection_bias_adjusted INTEGER NOT NULL DEFAULT 1,
  window_buckets_json TEXT NOT NULL DEFAULT '[]',
  thresholds_used_json TEXT NOT NULL DEFAULT '{}',
  explanation TEXT NOT NULL,
  confidence_label TEXT NOT NULL,
  limitations TEXT NOT NULL,
  supporting_observation_ids_json TEXT NOT NULL DEFAULT '[]',
  recorded_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS competitor_offerings (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  brand_name TEXT NOT NULL,
  product_name TEXT NOT NULL,
  product_category TEXT NOT NULL,
  product_description TEXT NOT NULL,
  target_segment TEXT,
  claimed_features_json TEXT NOT NULL DEFAULT '[]',
  price_info TEXT,
  geography TEXT DEFAULT 'Global',
  source_url TEXT,
  last_observed_at TEXT,
  provenance_json TEXT NOT NULL DEFAULT '{}',
  linked_problem_ids_json TEXT NOT NULL DEFAULT '[]',
  archived_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS market_gap_assessments (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  problem_classification_id TEXT NOT NULL REFERENCES problem_classifications(id) ON DELETE CASCADE,
  gap_label TEXT NOT NULL,
  composite_gap_score REAL NOT NULL,
  dimension_scores_json TEXT NOT NULL DEFAULT '{}',
  dimension_weights_json TEXT NOT NULL DEFAULT '{}',
  adequately_served_needs_json TEXT NOT NULL DEFAULT '[]',
  partially_served_needs_json TEXT NOT NULL DEFAULT '[]',
  underserved_needs_json TEXT NOT NULL DEFAULT '[]',
  underserved_segments_json TEXT NOT NULL DEFAULT '[]',
  compared_competitor_ids_json TEXT NOT NULL DEFAULT '[]',
  supporting_observation_ids_json TEXT NOT NULL DEFAULT '[]',
  explanation TEXT NOT NULL,
  limitations TEXT NOT NULL,
  confidence_label TEXT NOT NULL,
  assessed_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_conversations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  title TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_messages (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL REFERENCES research_conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL,
  research_mode TEXT,
  content TEXT NOT NULL,
  structured_answer_json TEXT,
  confidence_label TEXT,
  limitations TEXT,
  model_provider TEXT,
  model_name TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_citations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  message_id TEXT NOT NULL REFERENCES research_messages(id) ON DELETE CASCADE,
  reference_type TEXT NOT NULL,
  reference_id TEXT NOT NULL,
  source_name TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_date TEXT,
  excerpt TEXT NOT NULL,
  original_url TEXT,
  evidence_status TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS forecasts (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  target_type TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  subject_title TEXT NOT NULL,
  product_category TEXT,
  baseline_value REAL NOT NULL,
  horizon_days INTEGER NOT NULL,
  prediction_date TEXT NOT NULL,
  target_date TEXT NOT NULL,
  predicted_value REAL NOT NULL,
  predicted_lower REAL,
  predicted_upper REAL,
  predicted_direction TEXT NOT NULL,
  historical_window_json TEXT NOT NULL DEFAULT '[]',
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  baseline_model_name TEXT NOT NULL,
  baseline_predicted_value REAL NOT NULL,
  confidence_explanation TEXT NOT NULL,
  assumptions_json TEXT NOT NULL DEFAULT '[]',
  evidence_references_json TEXT NOT NULL DEFAULT '[]',
  limitations TEXT NOT NULL,
  evaluation_status TEXT NOT NULL DEFAULT 'PENDING_OUTCOME',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS forecast_snapshots (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  forecast_id TEXT NOT NULL REFERENCES forecasts(id) ON DELETE CASCADE,
  immutable_payload_json TEXT NOT NULL,
  snapshot_hash TEXT NOT NULL,
  captured_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS forecast_evaluations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  forecast_id TEXT NOT NULL REFERENCES forecasts(id) ON DELETE CASCADE,
  actual_value REAL,
  mae REAL,
  rmse REAL,
  mase REAL,
  directional_correct INTEGER,
  within_interval INTEGER,
  coverage_limitation_note TEXT,
  evaluation_status TEXT NOT NULL,
  evaluated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_reports (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  created_by TEXT NOT NULL,
  report_type TEXT NOT NULL,
  title TEXT NOT NULL,
  executive_summary TEXT NOT NULL,
  content_json TEXT NOT NULL DEFAULT '{}',
  evidence_count INTEGER NOT NULL DEFAULT 0,
  limitations_note TEXT NOT NULL,
  is_demo INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'completed',
  archived_at TEXT,
  generated_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report_evidence_snapshots (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  report_id TEXT NOT NULL REFERENCES research_reports(id) ON DELETE CASCADE,
  snapshot_payload_json TEXT NOT NULL,
  observation_ids_json TEXT NOT NULL DEFAULT '[]',
  snapshot_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  actor_id TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
"""


class SqlitePhase3Repository:
    """Wraps SignalStore with all Phase 3 tenant-scoped intelligence tables."""

    def __init__(self, store: SignalStore) -> None:
        self.store = store
        with self.store.transaction() as conn:
            conn.executescript(PHASE3_SQLITE_SCHEMA)
            self._ensure_column(conn, "problem_classifications", "archived_at", "TEXT")
            self._ensure_column(conn, "competitor_offerings", "archived_at", "TEXT")
            self._ensure_column(conn, "research_reports", "archived_at", "TEXT")

    @staticmethod
    def _ensure_column(conn: Any, table: str, column: str, col_type: str) -> None:
        cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")

    def health(self) -> DatabaseHealth:
        return DatabaseHealth(
            provider="sqlite",
            status="LOCAL_FALLBACK",
            pgvector_available=False,
            is_production_postgres=False,
            details=f"Local SQLite database active ({self.store.db_path}). Set DATABASE_URL to use PostgreSQL + pgvector.",
        )

    # ------------------------------------------------------------------
    # Vector Similarity Search (SQLite cosine fallback, dimension-checked)
    # ------------------------------------------------------------------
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
        embeddings = [
            e
            for e in self.store.list_embeddings(tenant_id, model_name=model_name)
            if e["model_version"] == model_version and e["dimensions"] == expected_dimensions
        ]
        if not embeddings:
            return []

        obs_map = {o["id"]: o for o in self.store.list_observations(tenant_id, limit=500)}
        scored: list[tuple[float, dict[str, Any]]] = []
        for emb in embeddings:
            obs = obs_map.get(emb["observation_id"])
            if not obs:
                continue
            sim = cosine_similarity(query_vector, emb["vector"])
            scored.append((sim, {**obs, "similarity_score": sim}))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    # ------------------------------------------------------------------
    # Problem Classifications & Human Reviews
    # ------------------------------------------------------------------
    def _hydrate_classification(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "cluster_id": r["cluster_id"],
            "classification_label": r["classification_label"],
            "industry_category": r["industry_category"],
            "product_category": r["product_category"],
            "consumer_problem": r["consumer_problem"],
            "consumer_need": r["consumer_need"],
            "severity": r["severity"],
            "frequency_count": r["frequency_count"],
            "recurrence_summary": r["recurrence_summary"],
            "emotional_intensity": r["emotional_intensity"],
            "existing_workaround": r["existing_workaround"],
            "unmet_need": r["unmet_need"],
            "explicit_purchase_intent": bool(r["explicit_purchase_intent"]),
            "purchase_intent_evidence": r["purchase_intent_evidence"],
            "customer_segment": r["customer_segment"],
            "geography": r["geography"],
            "commercial_relevance": r["commercial_relevance"],
            "explanation": r["explanation"],
            "supporting_observation_ids": json.loads(r["supporting_observation_ids_json"]),
            "evidence_excerpts": json.loads(r["evidence_excerpts_json"]),
            "confidence_score": r["confidence_score"],
            "confidence_label": r["confidence_label"],
            "model_provider": r["model_provider"],
            "model_name": r["model_name"],
            "model_version": r["model_version"],
            "limitations": r["limitations"],
            "review_status": r["review_status"],
            "record_status": r["record_status"],
            "original_machine_payload": json.loads(r["original_machine_payload_json"]),
            "processed_at": r["processed_at"],
            "archived_at": r["archived_at"],
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def save_classification(self, record: dict[str, Any]) -> dict[str, Any]:
        cid = record.get("id") or f"cls-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        machine_snapshot = {
            k: v
            for k, v in record.items()
            if k not in ("original_machine_payload",)
        }
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO problem_classifications (
                  id, tenant_id, cluster_id, classification_label, industry_category,
                  product_category, consumer_problem, consumer_need, severity,
                  frequency_count, recurrence_summary, emotional_intensity,
                  existing_workaround, unmet_need, explicit_purchase_intent,
                  purchase_intent_evidence, customer_segment, geography,
                  commercial_relevance, explanation, supporting_observation_ids_json,
                  evidence_excerpts_json, confidence_score, confidence_label,
                  model_provider, model_name, model_version, limitations,
                  review_status, record_status, original_machine_payload_json,
                  processed_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid,
                    record["tenant_id"],
                    record.get("cluster_id"),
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
                    1 if record.get("explicit_purchase_intent") else 0,
                    record.get("purchase_intent_evidence"),
                    record["customer_segment"],
                    record.get("geography", "Unspecified"),
                    record["commercial_relevance"],
                    record["explanation"],
                    json.dumps(record.get("supporting_observation_ids", [])),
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
        return self.get_classification(record["tenant_id"], cid)  # type: ignore[return-value]

    def list_classifications(
        self,
        tenant_id: str,
        review_status: str | None = None,
        *,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if review_status and review_status != "all":
            clauses.append("review_status = ?")
            params.append(review_status)
        params.extend([limit, offset])
        with self.store._lock:
            rows = self.store._conn.execute(
                f"""
                SELECT * FROM problem_classifications
                WHERE {' AND '.join(clauses)}
                ORDER BY commercial_relevance DESC, created_at DESC
                LIMIT ? OFFSET ?
                """,
                params,
            ).fetchall()
        return [self._hydrate_classification(r) for r in rows]

    def archive_classification(self, tenant_id: str, classification_id: str) -> bool:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE problem_classifications
                SET archived_at = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND archived_at IS NULL
                """,
                (now, now, tenant_id, classification_id),
            )
        return cur.rowcount > 0

    def get_classification(self, tenant_id: str, classification_id: str) -> dict[str, Any] | None:
        with self.store._lock:
            row = self.store._conn.execute(
                "SELECT * FROM problem_classifications WHERE tenant_id = ? AND id = ?",
                (tenant_id, classification_id),
            ).fetchone()
            if not row:
                return None
            reviews = self.store._conn.execute(
                "SELECT * FROM classification_reviews WHERE tenant_id = ? AND classification_id = ? ORDER BY created_at DESC",
                (tenant_id, classification_id),
            ).fetchall()
        hydrated = self._hydrate_classification(row)
        hydrated["review_history"] = [
            {
                "id": rv["id"],
                "reviewer_id": rv["reviewer_id"],
                "action": rv["action"],
                "previous_state": json.loads(rv["previous_state_json"]),
                "new_state": json.loads(rv["new_state_json"]),
                "notes": rv["notes"],
                "created_at": rv["created_at"],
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
        sets = ["review_status = ?", "updated_at = ?"]
        params: list[Any] = [action, now]
        applied: dict[str, Any] = {"review_status": action}

        for k, v in (updates or {}).items():
            if k in editable_cols and v is not None:
                sets.append(f"{k} = ?")
                params.append(v)
                applied[k] = v

        if action == "insufficient_evidence":
            sets.append("confidence_label = ?")
            params.append("unsupported")
            applied["confidence_label"] = "unsupported"

        params.extend([tenant_id, classification_id])
        prev_snapshot = {k: existing[k] for k in applied if k in existing}

        with self.store.transaction() as conn:
            conn.execute(
                f"UPDATE problem_classifications SET {', '.join(sets)} WHERE tenant_id = ? AND id = ?",
                params,
            )
            conn.execute(
                """
                INSERT INTO classification_reviews (
                  id, tenant_id, classification_id, reviewer_id, action,
                  previous_state_json, new_state_json, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"rev-{uuid.uuid4().hex[:12]}",
                    tenant_id,
                    classification_id,
                    reviewer_id,
                    action,
                    json.dumps(prev_snapshot),
                    json.dumps(applied),
                    notes,
                    now,
                ),
            )
        return self.get_classification(tenant_id, classification_id)

    # ------------------------------------------------------------------
    # Demand Stage History
    # ------------------------------------------------------------------
    def record_demand_stage(self, record: dict[str, Any]) -> dict[str, Any]:
        did = record.get("id") or f"dem-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO demand_stage_history (
                  id, tenant_id, subject_id, subject_title, product_category,
                  current_stage, previous_stage, transitioned_at, observation_volume,
                  normalized_growth_rate, acceleration, persistence_score,
                  source_diversity_score, independent_source_count, collection_bias_adjusted,
                  window_buckets_json, thresholds_used_json, explanation, confidence_label,
                  limitations, supporting_observation_ids_json, recorded_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    did,
                    record["tenant_id"],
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
                    1 if record.get("collection_bias_adjusted", True) else 0,
                    json.dumps(record.get("window_buckets", [])),
                    json.dumps(record.get("thresholds_used", {})),
                    record["explanation"],
                    record["confidence_label"],
                    record["limitations"],
                    json.dumps(record.get("supporting_observation_ids", [])),
                    record.get("recorded_at") or now,
                    now,
                ),
            )
        return self.list_demand_history(record["tenant_id"], subject_id=record["subject_id"])[0]

    def list_demand_history(
        self,
        tenant_id: str,
        subject_id: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if subject_id:
            clauses.append("subject_id = ?")
            params.append(subject_id)
        params.extend([limit, offset])
        with self.store._lock:
            rows = self.store._conn.execute(
                f"""
                SELECT * FROM demand_stage_history
                WHERE {' AND '.join(clauses)}
                ORDER BY recorded_at DESC, created_at DESC
                LIMIT ? OFFSET ?
                """,
                params,
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "subject_id": r["subject_id"],
                "subject_title": r["subject_title"],
                "product_category": r["product_category"],
                "current_stage": r["current_stage"],
                "previous_stage": r["previous_stage"],
                "transitioned_at": r["transitioned_at"],
                "observation_volume": r["observation_volume"],
                "normalized_growth_rate": r["normalized_growth_rate"],
                "acceleration": r["acceleration"],
                "persistence_score": r["persistence_score"],
                "source_diversity_score": r["source_diversity_score"],
                "independent_source_count": r["independent_source_count"],
                "collection_bias_adjusted": bool(r["collection_bias_adjusted"]),
                "window_buckets": json.loads(r["window_buckets_json"]),
                "thresholds_used": json.loads(r["thresholds_used_json"]),
                "explanation": r["explanation"],
                "confidence_label": r["confidence_label"],
                "limitations": r["limitations"],
                "supporting_observation_ids": json.loads(r["supporting_observation_ids_json"]),
                "recorded_at": r["recorded_at"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Competitor Offerings & Market Gaps
    # ------------------------------------------------------------------
    def create_competitor_offering(self, record: dict[str, Any]) -> dict[str, Any]:
        oid = record.get("id") or f"cmp-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO competitor_offerings (
                  id, tenant_id, brand_name, product_name, product_category,
                  product_description, target_segment, claimed_features_json,
                  price_info, geography, source_url, last_observed_at,
                  provenance_json, linked_problem_ids_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    oid,
                    record["tenant_id"],
                    record["brand_name"],
                    record["product_name"],
                    record["product_category"],
                    record["product_description"],
                    record.get("target_segment"),
                    json.dumps(record.get("claimed_features", [])),
                    record.get("price_info"),
                    record.get("geography", "Global"),
                    record.get("source_url"),
                    record.get("last_observed_at") or now,
                    json.dumps(record.get("provenance", {})),
                    json.dumps(record.get("linked_problem_ids", [])),
                    now,
                    now,
                ),
            )
        return [c for c in self.list_competitor_offerings(record["tenant_id"]) if c["id"] == oid][0]

    def list_competitor_offerings(
        self,
        tenant_id: str,
        category: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
        include_archived: bool = False,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if not include_archived:
            clauses.append("archived_at IS NULL")
        if category and category != "all":
            clauses.append("LOWER(product_category) LIKE ?")
            params.append(f"%{category.lower()}%")
        params.extend([limit, offset])
        with self.store._lock:
            rows = self.store._conn.execute(
                f"""
                SELECT * FROM competitor_offerings
                WHERE {' AND '.join(clauses)}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                params,
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "brand_name": r["brand_name"],
                "product_name": r["product_name"],
                "product_category": r["product_category"],
                "product_description": r["product_description"],
                "target_segment": r["target_segment"],
                "claimed_features": json.loads(r["claimed_features_json"]),
                "price_info": r["price_info"],
                "geography": r["geography"],
                "source_url": r["source_url"],
                "last_observed_at": r["last_observed_at"],
                "provenance": json.loads(r["provenance_json"]),
                "linked_problem_ids": json.loads(r["linked_problem_ids_json"]),
                "archived_at": r["archived_at"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def archive_competitor_offering(self, tenant_id: str, offering_id: str) -> bool:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE competitor_offerings
                SET archived_at = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND archived_at IS NULL
                """,
                (now, now, tenant_id, offering_id),
            )
        return cur.rowcount > 0

    def save_market_gap(self, record: dict[str, Any]) -> dict[str, Any]:
        gid = record.get("id") or f"gap-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO market_gap_assessments (
                  id, tenant_id, problem_classification_id, gap_label, composite_gap_score,
                  dimension_scores_json, dimension_weights_json, adequately_served_needs_json,
                  partially_served_needs_json, underserved_needs_json, underserved_segments_json,
                  compared_competitor_ids_json, supporting_observation_ids_json,
                  explanation, limitations, confidence_label, assessed_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    gid,
                    record["tenant_id"],
                    record["problem_classification_id"],
                    record["gap_label"],
                    record["composite_gap_score"],
                    json.dumps(record.get("dimension_scores", {})),
                    json.dumps(record.get("dimension_weights", {})),
                    json.dumps(record.get("adequately_served_needs", [])),
                    json.dumps(record.get("partially_served_needs", [])),
                    json.dumps(record.get("underserved_needs", [])),
                    json.dumps(record.get("underserved_segments", [])),
                    json.dumps(record.get("compared_competitor_ids", [])),
                    json.dumps(record.get("supporting_observation_ids", [])),
                    record["explanation"],
                    record["limitations"],
                    record["confidence_label"],
                    now,
                    now,
                    now,
                ),
            )
        return [g for g in self.list_market_gaps(record["tenant_id"]) if g["id"] == gid][0]

    def list_market_gaps(
        self, tenant_id: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                """
                SELECT g.*, p.classification_label, p.consumer_problem, p.product_category
                FROM market_gap_assessments g
                JOIN problem_classifications p ON p.id = g.problem_classification_id
                WHERE g.tenant_id = ?
                ORDER BY g.composite_gap_score DESC, g.assessed_at DESC
                LIMIT ? OFFSET ?
                """,
                (tenant_id, limit, offset),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "problem_classification_id": r["problem_classification_id"],
                "problem_title": r["classification_label"],
                "consumer_problem": r["consumer_problem"],
                "product_category": r["product_category"],
                "gap_label": r["gap_label"],
                "composite_gap_score": r["composite_gap_score"],
                "dimension_scores": json.loads(r["dimension_scores_json"]),
                "dimension_weights": json.loads(r["dimension_weights_json"]),
                "adequately_served_needs": json.loads(r["adequately_served_needs_json"]),
                "partially_served_needs": json.loads(r["partially_served_needs_json"]),
                "underserved_needs": json.loads(r["underserved_needs_json"]),
                "underserved_segments": json.loads(r["underserved_segments_json"]),
                "compared_competitor_ids": json.loads(r["compared_competitor_ids_json"]),
                "supporting_observation_ids": json.loads(r["supporting_observation_ids_json"]),
                "explanation": r["explanation"],
                "limitations": r["limitations"],
                "confidence_label": r["confidence_label"],
                "assessed_at": r["assessed_at"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Ask Cuepoint Research Conversations
    # ------------------------------------------------------------------
    def create_conversation(self, tenant_id: str, user_id: str, title: str) -> dict[str, Any]:
        cid = f"conv-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                "INSERT INTO research_conversations (id, tenant_id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (cid, tenant_id, user_id, title[:160], now, now),
            )
        return {
            "id": cid,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "title": title[:160],
            "created_at": now,
            "updated_at": now,
        }

    def list_conversations(self, tenant_id: str, user_id: str | None = None) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if user_id:
            clauses.append("user_id = ?")
            params.append(user_id)
        with self.store._lock:
            rows = self.store._conn.execute(
                f"SELECT * FROM research_conversations WHERE {' AND '.join(clauses)} ORDER BY updated_at DESC",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def rename_conversation(self, tenant_id: str, conversation_id: str, title: str) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self.store.transaction() as conn:
            cur = conn.execute(
                "UPDATE research_conversations SET title = ?, updated_at = ? WHERE tenant_id = ? AND id = ?",
                (title[:160], now, tenant_id, conversation_id),
            )
            if cur.rowcount == 0:
                return None
        matches = [c for c in self.list_conversations(tenant_id) if c["id"] == conversation_id]
        return matches[0] if matches else None

    def delete_conversation(self, tenant_id: str, conversation_id: str) -> bool:
        with self.store.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM research_conversations WHERE tenant_id = ? AND id = ?",
                (tenant_id, conversation_id),
            )
        return cur.rowcount > 0

    def add_research_message(
        self, record: dict[str, Any], citations: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        mid = f"msg-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO research_messages (
                  id, tenant_id, conversation_id, role, research_mode, content,
                  structured_answer_json, confidence_label, limitations,
                  model_provider, model_name, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid,
                    record["tenant_id"],
                    record["conversation_id"],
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
            conn.execute(
                "UPDATE research_conversations SET updated_at = ? WHERE tenant_id = ? AND id = ?",
                (now, record["tenant_id"], record["conversation_id"]),
            )
            saved_citations: list[dict[str, Any]] = []
            for cit in citations or []:
                cit_id = f"cit-{uuid.uuid4().hex[:12]}"
                conn.execute(
                    """
                    INSERT INTO research_citations (
                      id, tenant_id, message_id, reference_type, reference_id,
                      source_name, source_type, source_date, excerpt,
                      original_url, evidence_status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cit_id,
                        record["tenant_id"],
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
        return {
            "id": mid,
            **record,
            "citations": saved_citations,
            "created_at": now,
        }

    def get_conversation_messages(self, tenant_id: str, conversation_id: str) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                "SELECT * FROM research_messages WHERE tenant_id = ? AND conversation_id = ? ORDER BY created_at ASC",
                (tenant_id, conversation_id),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                cits = self.store._conn.execute(
                    "SELECT * FROM research_citations WHERE tenant_id = ? AND message_id = ? ORDER BY created_at ASC",
                    (tenant_id, r["id"]),
                ).fetchall()
                out.append(
                    {
                        "id": r["id"],
                        "conversation_id": r["conversation_id"],
                        "role": r["role"],
                        "research_mode": r["research_mode"],
                        "content": r["content"],
                        "structured_answer": json.loads(r["structured_answer_json"]) if r["structured_answer_json"] else None,
                        "confidence_label": r["confidence_label"],
                        "limitations": r["limitations"],
                        "model_provider": r["model_provider"],
                        "model_name": r["model_name"],
                        "citations": [dict(c) for c in cits],
                        "created_at": r["created_at"],
                    }
                )
        return out

    # ------------------------------------------------------------------
    # Forecast Ledger (Immutable Snapshots & Evaluations)
    # ------------------------------------------------------------------
    def _hydrate_forecast(self, r: Any, snapshot: Any | None, evals: list[Any]) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "target_type": r["target_type"],
            "subject_id": r["subject_id"],
            "subject_title": r["subject_title"],
            "product_category": r["product_category"],
            "baseline_value": r["baseline_value"],
            "horizon_days": r["horizon_days"],
            "prediction_date": r["prediction_date"],
            "target_date": r["target_date"],
            "predicted_value": r["predicted_value"],
            "predicted_lower": r["predicted_lower"],
            "predicted_upper": r["predicted_upper"],
            "predicted_direction": r["predicted_direction"],
            "historical_window": json.loads(r["historical_window_json"]),
            "model_name": r["model_name"],
            "model_version": r["model_version"],
            "baseline_model_name": r["baseline_model_name"],
            "baseline_predicted_value": r["baseline_predicted_value"],
            "confidence_explanation": r["confidence_explanation"],
            "assumptions": json.loads(r["assumptions_json"]),
            "evidence_references": json.loads(r["evidence_references_json"]),
            "limitations": r["limitations"],
            "evaluation_status": r["evaluation_status"],
            "snapshot_hash": snapshot["snapshot_hash"] if snapshot else None,
            "evaluations": [
                {
                    "id": e["id"],
                    "actual_value": e["actual_value"],
                    "mae": e["mae"],
                    "rmse": e["rmse"],
                    "mase": e["mase"],
                    "directional_correct": bool(e["directional_correct"]) if e["directional_correct"] is not None else None,
                    "within_interval": bool(e["within_interval"]) if e["within_interval"] is not None else None,
                    "coverage_limitation_note": e["coverage_limitation_note"],
                    "evaluation_status": e["evaluation_status"],
                    "evaluated_at": e["evaluated_at"],
                }
                for e in evals
            ],
            "created_at": r["created_at"],
        }

    def create_forecast(self, forecast: dict[str, Any], snapshot_hash: str) -> dict[str, Any]:
        fid = forecast.get("id") or f"fct-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        payload_with_id = {**forecast, "id": fid, "created_at": now}
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO forecasts (
                  id, tenant_id, target_type, subject_id, subject_title, product_category,
                  baseline_value, horizon_days, prediction_date, target_date,
                  predicted_value, predicted_lower, predicted_upper, predicted_direction,
                  historical_window_json, model_name, model_version, baseline_model_name,
                  baseline_predicted_value, confidence_explanation, assumptions_json,
                  evidence_references_json, limitations, evaluation_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fid,
                    forecast["tenant_id"],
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
                    json.dumps(forecast.get("assumptions", [])),
                    json.dumps(forecast.get("evidence_references", [])),
                    forecast["limitations"],
                    forecast.get("evaluation_status", "PENDING_OUTCOME"),
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO forecast_snapshots (id, tenant_id, forecast_id, immutable_payload_json, snapshot_hash, captured_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    f"fsnp-{uuid.uuid4().hex[:12]}",
                    forecast["tenant_id"],
                    fid,
                    json.dumps(payload_with_id, sort_keys=True),
                    snapshot_hash,
                    now,
                ),
            )
        return self.get_forecast(forecast["tenant_id"], fid)  # type: ignore[return-value]

    def list_forecasts(
        self,
        tenant_id: str,
        status: str | None = None,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if status and status != "all":
            clauses.append("evaluation_status = ?")
            params.append(status)
        params.extend([limit, offset])
        with self.store._lock:
            rows = self.store._conn.execute(
                f"""
                SELECT * FROM forecasts
                WHERE {' AND '.join(clauses)}
                ORDER BY prediction_date DESC, created_at DESC
                LIMIT ? OFFSET ?
                """,
                params,
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                snap = self.store._conn.execute(
                    "SELECT * FROM forecast_snapshots WHERE forecast_id = ? LIMIT 1", (r["id"],)
                ).fetchone()
                evals = self.store._conn.execute(
                    "SELECT * FROM forecast_evaluations WHERE forecast_id = ? ORDER BY evaluated_at DESC",
                    (r["id"],),
                ).fetchall()
                out.append(self._hydrate_forecast(r, snap, evals))
        return out

    def get_forecast(self, tenant_id: str, forecast_id: str) -> dict[str, Any] | None:
        with self.store._lock:
            r = self.store._conn.execute(
                "SELECT * FROM forecasts WHERE tenant_id = ? AND id = ?",
                (tenant_id, forecast_id),
            ).fetchone()
            if not r:
                return None
            snap = self.store._conn.execute(
                "SELECT * FROM forecast_snapshots WHERE forecast_id = ? LIMIT 1", (r["id"],)
            ).fetchone()
            evals = self.store._conn.execute(
                "SELECT * FROM forecast_evaluations WHERE forecast_id = ? ORDER BY evaluated_at DESC",
                (r["id"],),
            ).fetchall()
        return self._hydrate_forecast(r, snap, evals)

    def record_forecast_evaluation(self, evaluation: dict[str, Any]) -> dict[str, Any]:
        eid = f"fev-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO forecast_evaluations (
                  id, tenant_id, forecast_id, actual_value, mae, rmse, mase,
                  directional_correct, within_interval, coverage_limitation_note,
                  evaluation_status, evaluated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    eid,
                    evaluation["tenant_id"],
                    evaluation["forecast_id"],
                    evaluation.get("actual_value"),
                    evaluation.get("mae"),
                    evaluation.get("rmse"),
                    evaluation.get("mase"),
                    None if evaluation.get("directional_correct") is None else (1 if evaluation["directional_correct"] else 0),
                    None if evaluation.get("within_interval") is None else (1 if evaluation["within_interval"] else 0),
                    evaluation.get("coverage_limitation_note"),
                    evaluation["evaluation_status"],
                    now,
                ),
            )
            conn.execute(
                "UPDATE forecasts SET evaluation_status = ? WHERE tenant_id = ? AND id = ?",
                (evaluation["evaluation_status"], evaluation["tenant_id"], evaluation["forecast_id"]),
            )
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
        rid = report.get("id") or f"rpt-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO research_reports (
                  id, tenant_id, created_by, report_type, title, executive_summary,
                  content_json, evidence_count, limitations_note, is_demo, status,
                  generated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid,
                    report["tenant_id"],
                    report["created_by"],
                    report["report_type"],
                    report["title"],
                    report["executive_summary"],
                    json.dumps(report["content"]),
                    report["evidence_count"],
                    report["limitations_note"],
                    1 if report.get("is_demo") else 0,
                    report.get("status", "completed"),
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO report_evidence_snapshots (
                  id, tenant_id, report_id, snapshot_payload_json, observation_ids_json,
                  snapshot_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"rsnp-{uuid.uuid4().hex[:12]}",
                    report["tenant_id"],
                    rid,
                    json.dumps(snapshot_payload, sort_keys=True),
                    json.dumps(observation_ids),
                    snapshot_hash,
                    now,
                ),
            )
        return self.get_report(report["tenant_id"], rid)  # type: ignore[return-value]

    def _hydrate_report(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "created_by": r["created_by"],
            "report_type": r["report_type"],
            "title": r["title"],
            "executive_summary": r["executive_summary"],
            "content": json.loads(r["content_json"]),
            "evidence_count": r["evidence_count"],
            "limitations_note": r["limitations_note"],
            "is_demo": bool(r["is_demo"]),
            "status": r["status"],
            "snapshot_hash": r["snapshot_hash"],
            "observation_ids": json.loads(r["observation_ids_json"]) if r["observation_ids_json"] else [],
            "archived_at": r["archived_at"],
            "generated_at": r["generated_at"],
        }

    def list_reports(
        self, tenant_id: str, *, limit: int = 50, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                """
                SELECT r.*, s.snapshot_hash, s.observation_ids_json
                FROM research_reports r
                LEFT JOIN report_evidence_snapshots s ON s.report_id = r.id
                WHERE r.tenant_id = ? AND r.archived_at IS NULL
                ORDER BY r.generated_at DESC
                LIMIT ? OFFSET ?
                """,
                (tenant_id, limit, offset),
            ).fetchall()
        return [self._hydrate_report(r) for r in rows]

    def get_report(self, tenant_id: str, report_id: str) -> dict[str, Any] | None:
        with self.store._lock:
            row = self.store._conn.execute(
                """
                SELECT r.*, s.snapshot_hash, s.observation_ids_json
                FROM research_reports r
                LEFT JOIN report_evidence_snapshots s ON s.report_id = r.id
                WHERE r.tenant_id = ? AND r.id = ?
                LIMIT 1
                """,
                (tenant_id, report_id),
            ).fetchone()
        return self._hydrate_report(row) if row else None

    def write_audit_log(
        self,
        tenant_id: str,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self.store.transaction() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (id, tenant_id, actor_id, action, resource_type, resource_id, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"aud-{uuid.uuid4().hex[:12]}",
                    tenant_id,
                    actor_id,
                    action,
                    resource_type,
                    resource_id,
                    json.dumps(details or {}),
                    utc_now_iso(),
                ),
            )

    def list_audit_logs(
        self, tenant_id: str, *, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store._conn.execute(
                """
                SELECT * FROM audit_logs
                WHERE tenant_id = ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (tenant_id, limit, offset),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "actor_id": r["actor_id"],
                "action": r["action"],
                "resource_type": r["resource_type"],
                "resource_id": r["resource_id"],
                "details": json.loads(r["details_json"]) if r["details_json"] else {},
                "created_at": r["created_at"],
            }
            for r in rows
        ]
