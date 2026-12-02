"""Transactional SQLite storage for Cuepoint Phase 2 Signal Intelligence Engine.

Provides zero-cost persistent storage mirroring the Supabase PostgreSQL schema
in 0004_phase2_signal_engine.sql, with strict tenant_id isolation on all queries.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.core.config import get_settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS datasets (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  filename TEXT NOT NULL,
  file_size_bytes INTEGER NOT NULL DEFAULT 0,
  column_mapping_json TEXT NOT NULL DEFAULT '{}',
  total_rows INTEGER NOT NULL DEFAULT 0,
  imported_rows INTEGER NOT NULL DEFAULT 0,
  duplicate_rows_skipped INTEGER NOT NULL DEFAULT 0,
  rejected_rows INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'completed',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observations (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  dataset_id TEXT REFERENCES datasets(id) ON DELETE SET NULL,
  source_type TEXT NOT NULL,
  source_name TEXT NOT NULL,
  source_record_id TEXT,
  original_url TEXT,
  canonical_url TEXT,
  content TEXT NOT NULL,
  normalized_content TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  language TEXT NOT NULL DEFAULT 'en',
  author_reference TEXT,
  published_at TEXT,
  collected_at TEXT NOT NULL,
  imported_at TEXT,
  product_category TEXT,
  brand_reference TEXT,
  product_reference TEXT,
  geography TEXT,
  rating REAL,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  provenance_json TEXT NOT NULL DEFAULT '{}',
  record_status TEXT NOT NULL DEFAULT 'IMPORTED',
  ingestion_status TEXT NOT NULL DEFAULT 'stored',
  is_demo INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_obs_tenant_hash ON observations(tenant_id, content_hash);
CREATE INDEX IF NOT EXISTS idx_obs_tenant_created ON observations(tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_obs_tenant_dataset ON observations(tenant_id, dataset_id);

CREATE TABLE IF NOT EXISTS observation_duplicates (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
  candidate_observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
  match_type TEXT NOT NULL,
  similarity_score REAL NOT NULL,
  threshold_used REAL NOT NULL,
  review_status TEXT NOT NULL DEFAULT 'pending',
  reviewed_by TEXT,
  reviewed_at TEXT,
  created_at TEXT NOT NULL,
  UNIQUE (tenant_id, source_observation_id, candidate_observation_id)
);

CREATE TABLE IF NOT EXISTS observation_embeddings (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
  provider TEXT NOT NULL,
  model_name TEXT NOT NULL,
  model_version TEXT NOT NULL,
  dimensions INTEGER NOT NULL,
  vector_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (observation_id, model_name, model_version)
);

CREATE TABLE IF NOT EXISTS clusters (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  product_category TEXT,
  observation_count INTEGER NOT NULL DEFAULT 0,
  distinct_source_count INTEGER NOT NULL DEFAULT 0,
  first_observed_at TEXT,
  last_observed_at TEXT,
  confidence TEXT NOT NULL DEFAULT 'medium',
  processing_version TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cluster_memberships (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  cluster_id TEXT NOT NULL REFERENCES clusters(id) ON DELETE CASCADE,
  observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
  similarity_to_centroid REAL NOT NULL,
  is_representative INTEGER NOT NULL DEFAULT 0,
  processing_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (cluster_id, observation_id)
);

CREATE TABLE IF NOT EXISTS connector_states (
  tenant_id TEXT NOT NULL,
  connector_type TEXT NOT NULL,
  status TEXT NOT NULL,
  last_tested_at TEXT,
  last_synced_at TEXT,
  last_attempted_at TEXT,
  last_error TEXT,
  config_json TEXT NOT NULL DEFAULT '{}',
  quota_json TEXT NOT NULL DEFAULT '{}',
  PRIMARY KEY (tenant_id, connector_type)
);

CREATE TABLE IF NOT EXISTS ingestion_jobs (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  dataset_id TEXT,
  job_type TEXT NOT NULL,
  source_type TEXT NOT NULL,
  idempotency_key TEXT,
  status TEXT NOT NULL,
  retrieved_count INTEGER NOT NULL DEFAULT 0,
  imported_count INTEGER NOT NULL DEFAULT 0,
  duplicate_count INTEGER NOT NULL DEFAULT 0,
  rejected_count INTEGER NOT NULL DEFAULT 0,
  retry_count INTEGER NOT NULL DEFAULT 0,
  max_retries INTEGER NOT NULL DEFAULT 3,
  error_message TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  started_at TEXT,
  finished_at TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_job_errors (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  job_id TEXT NOT NULL REFERENCES ingestion_jobs(id) ON DELETE CASCADE,
  row_number INTEGER,
  error_code TEXT NOT NULL,
  error_message TEXT NOT NULL,
  raw_payload_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
"""


class SignalStore:
    """Thread-safe transactional repository enforcing tenant isolation."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        settings = get_settings()
        raw_path = str(db_path if db_path is not None else settings.cuepoint_sqlite_path)
        self.db_path = raw_path
        self._lock = threading.RLock()
        if raw_path != ":memory:":
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(raw_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA_SQL)
            self._conn.commit()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    # ------------------------------------------------------------------
    # Datasets
    # ------------------------------------------------------------------
    def create_dataset(
        self,
        *,
        tenant_id: str,
        filename: str,
        file_size_bytes: int,
        column_mapping: dict[str, str | None],
        total_rows: int,
        imported_rows: int,
        duplicate_rows_skipped: int,
        rejected_rows: int,
        status: str,
    ) -> dict[str, Any]:
        dataset_id = f"ds-{uuid.uuid4().hex[:12]}"
        created_at = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO datasets (
                  id, tenant_id, filename, file_size_bytes, column_mapping_json,
                  total_rows, imported_rows, duplicate_rows_skipped, rejected_rows,
                  status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id,
                    tenant_id,
                    filename,
                    file_size_bytes,
                    json.dumps(column_mapping),
                    total_rows,
                    imported_rows,
                    duplicate_rows_skipped,
                    rejected_rows,
                    status,
                    created_at,
                ),
            )
        return {
            "id": dataset_id,
            "tenant_id": tenant_id,
            "filename": filename,
            "file_size_bytes": file_size_bytes,
            "column_mapping": column_mapping,
            "total_rows": total_rows,
            "imported_rows": imported_rows,
            "duplicate_rows_skipped": duplicate_rows_skipped,
            "rejected_rows": rejected_rows,
            "status": status,
            "created_at": created_at,
        }

    def list_datasets(self, tenant_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM datasets WHERE tenant_id = ? ORDER BY created_at DESC",
                (tenant_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "filename": r["filename"],
                "file_size_bytes": r["file_size_bytes"],
                "column_mapping": json.loads(r["column_mapping_json"]),
                "total_rows": r["total_rows"],
                "imported_rows": r["imported_rows"],
                "duplicate_rows_skipped": r["duplicate_rows_skipped"],
                "rejected_rows": r["rejected_rows"],
                "status": r["status"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Observations
    # ------------------------------------------------------------------
    def get_existing_hashes(self, tenant_id: str) -> dict[str, str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, content_hash FROM observations WHERE tenant_id = ?",
                (tenant_id,),
            ).fetchall()
        return {r["content_hash"]: r["id"] for r in rows}

    def insert_observation(self, record: dict[str, Any]) -> dict[str, Any]:
        obs_id = record.get("id") or f"obs-{uuid.uuid4().hex[:12]}"
        created_at = record.get("created_at") or utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO observations (
                  id, tenant_id, dataset_id, source_type, source_name, source_record_id,
                  original_url, canonical_url, content, normalized_content, content_hash,
                  language, author_reference, published_at, collected_at, imported_at,
                  product_category, brand_reference, product_reference, geography, rating,
                  metadata_json, provenance_json, record_status, ingestion_status, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs_id,
                    record["tenant_id"],
                    record.get("dataset_id"),
                    record["source_type"],
                    record["source_name"],
                    record.get("source_record_id"),
                    record.get("original_url"),
                    record.get("canonical_url"),
                    record["content"],
                    record["normalized_content"],
                    record["content_hash"],
                    record.get("language", "en"),
                    record.get("author_reference"),
                    record.get("published_at"),
                    record["collected_at"],
                    record.get("imported_at"),
                    record.get("product_category"),
                    record.get("brand_reference"),
                    record.get("product_reference"),
                    record.get("geography"),
                    record.get("rating"),
                    json.dumps(record.get("metadata", {})),
                    json.dumps(record.get("provenance", {})),
                    record.get("record_status", "IMPORTED"),
                    record.get("ingestion_status", "stored"),
                    1 if record.get("is_demo") else 0,
                    created_at,
                ),
            )
        return self.get_observation(record["tenant_id"], obs_id)  # type: ignore[return-value]

    def _hydrate_observation(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "tenant_id": row["tenant_id"],
            "dataset_id": row["dataset_id"],
            "source_type": row["source_type"],
            "source_name": row["source_name"],
            "source_record_id": row["source_record_id"],
            "original_url": row["original_url"],
            "canonical_url": row["canonical_url"],
            "content": row["content"],
            "normalized_content": row["normalized_content"],
            "content_hash": row["content_hash"],
            "language": row["language"],
            "author_reference": row["author_reference"],
            "published_at": row["published_at"],
            "collected_at": row["collected_at"],
            "imported_at": row["imported_at"],
            "product_category": row["product_category"],
            "brand_reference": row["brand_reference"],
            "product_reference": row["product_reference"],
            "geography": row["geography"],
            "rating": row["rating"],
            "metadata": json.loads(row["metadata_json"]),
            "provenance": json.loads(row["provenance_json"]),
            "record_status": row["record_status"],
            "ingestion_status": row["ingestion_status"],
            "cluster_id": row["cluster_id"] if "cluster_id" in row.keys() else None,
            "cluster_title": row["cluster_title"] if "cluster_title" in row.keys() else None,
            "duplicate_candidate_count": (
                row["duplicate_candidate_count"] if "duplicate_candidate_count" in row.keys() else 0
            ),
            "is_demo": bool(row["is_demo"]),
            "created_at": row["created_at"],
        }

    def get_observation(self, tenant_id: str, obs_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT o.*,
                  (SELECT cm.cluster_id FROM cluster_memberships cm WHERE cm.observation_id = o.id LIMIT 1) AS cluster_id,
                  (SELECT c.title FROM cluster_memberships cm JOIN clusters c ON c.id = cm.cluster_id WHERE cm.observation_id = o.id LIMIT 1) AS cluster_title,
                  (SELECT COUNT(*) FROM observation_duplicates d WHERE d.tenant_id = o.tenant_id AND (d.source_observation_id = o.id OR d.candidate_observation_id = o.id)) AS duplicate_candidate_count
                FROM observations o
                WHERE o.tenant_id = ? AND o.id = ?
                """,
                (tenant_id, obs_id),
            ).fetchone()
        return self._hydrate_observation(row) if row else None

    def list_observations(
        self,
        tenant_id: str,
        *,
        search: str | None = None,
        source_type: str | None = None,
        category: str | None = None,
        brand: str | None = None,
        dataset_id: str | None = None,
        record_status: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        clauses = ["o.tenant_id = ?"]
        params: list[Any] = [tenant_id]

        if source_type and source_type != "all":
            clauses.append("o.source_type = ?")
            params.append(source_type)
        if category and category != "all":
            clauses.append("LOWER(COALESCE(o.product_category, '')) LIKE ?")
            params.append(f"%{category.lower()}%")
        if brand and brand != "all":
            clauses.append("LOWER(COALESCE(o.brand_reference, '')) LIKE ?")
            params.append(f"%{brand.lower()}%")
        if dataset_id and dataset_id != "all":
            clauses.append("o.dataset_id = ?")
            params.append(dataset_id)
        if record_status and record_status != "all":
            clauses.append("o.record_status = ?")
            params.append(record_status)
        if date_from:
            clauses.append("COALESCE(o.published_at, o.collected_at) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("COALESCE(o.published_at, o.collected_at) <= ?")
            params.append(date_to)
        if search and search.strip():
            q = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(o.content) LIKE ? OR LOWER(o.normalized_content) LIKE ? OR LOWER(COALESCE(o.brand_reference, '')) LIKE ? OR LOWER(COALESCE(o.product_category, '')) LIKE ?)"
            )
            params.extend([q, q, q, q])

        params.append(min(500, max(1, limit)))
        sql = f"""
            SELECT o.*,
              (SELECT cm.cluster_id FROM cluster_memberships cm WHERE cm.observation_id = o.id LIMIT 1) AS cluster_id,
              (SELECT c.title FROM cluster_memberships cm JOIN clusters c ON c.id = cm.cluster_id WHERE cm.observation_id = o.id LIMIT 1) AS cluster_title,
              (SELECT COUNT(*) FROM observation_duplicates d WHERE d.tenant_id = o.tenant_id AND (d.source_observation_id = o.id OR d.candidate_observation_id = o.id)) AS duplicate_candidate_count
            FROM observations o
            WHERE {' AND '.join(clauses)}
            ORDER BY o.created_at DESC
            LIMIT ?
        """
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._hydrate_observation(r) for r in rows]

    def update_observation_status(
        self,
        tenant_id: str,
        obs_id: str,
        *,
        ingestion_status: str | None = None,
        record_status: str | None = None,
    ) -> None:
        sets: list[str] = []
        params: list[Any] = []
        if ingestion_status:
            sets.append("ingestion_status = ?")
            params.append(ingestion_status)
        if record_status:
            sets.append("record_status = ?")
            params.append(record_status)
        if not sets:
            return
        params.extend([tenant_id, obs_id])
        with self.transaction() as conn:
            conn.execute(
                f"UPDATE observations SET {', '.join(sets)} WHERE tenant_id = ? AND id = ?",
                params,
            )

    # ------------------------------------------------------------------
    # Duplicate Relationships
    # ------------------------------------------------------------------
    def record_duplicate_candidate(
        self,
        *,
        tenant_id: str,
        source_observation_id: str,
        candidate_observation_id: str,
        match_type: str,
        similarity_score: float,
        threshold_used: float,
    ) -> str:
        dup_id = f"dup-{uuid.uuid4().hex[:12]}"
        created_at = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO observation_duplicates (
                  id, tenant_id, source_observation_id, candidate_observation_id,
                  match_type, similarity_score, threshold_used, review_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    dup_id,
                    tenant_id,
                    source_observation_id,
                    candidate_observation_id,
                    match_type,
                    similarity_score,
                    threshold_used,
                    created_at,
                ),
            )
        return dup_id

    def list_duplicates(self, tenant_id: str, review_status: str | None = None) -> list[dict[str, Any]]:
        clauses = ["d.tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if review_status and review_status != "all":
            clauses.append("d.review_status = ?")
            params.append(review_status)
        sql = f"""
            SELECT d.*,
                   s.normalized_content AS source_excerpt,
                   c.normalized_content AS candidate_excerpt
            FROM observation_duplicates d
            JOIN observations s ON s.id = d.source_observation_id
            JOIN observations c ON c.id = d.candidate_observation_id
            WHERE {' AND '.join(clauses)}
            ORDER BY d.similarity_score DESC, d.created_at DESC
        """
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "source_observation_id": r["source_observation_id"],
                "candidate_observation_id": r["candidate_observation_id"],
                "source_excerpt": r["source_excerpt"],
                "candidate_excerpt": r["candidate_excerpt"],
                "match_type": r["match_type"],
                "similarity_score": r["similarity_score"],
                "threshold_used": r["threshold_used"],
                "review_status": r["review_status"],
                "reviewed_at": r["reviewed_at"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def review_duplicate(
        self, tenant_id: str, duplicate_id: str, review_status: str, reviewed_by: str
    ) -> dict[str, Any] | None:
        reviewed_at = utc_now_iso()
        with self.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE observation_duplicates
                SET review_status = ?, reviewed_by = ?, reviewed_at = ?
                WHERE tenant_id = ? AND id = ?
                """,
                (review_status, reviewed_by, reviewed_at, tenant_id, duplicate_id),
            )
            if cur.rowcount == 0:
                return None
        matches = [d for d in self.list_duplicates(tenant_id) if d["id"] == duplicate_id]
        return matches[0] if matches else None

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------
    def upsert_embedding(
        self,
        *,
        tenant_id: str,
        observation_id: str,
        provider: str,
        model_name: str,
        model_version: str,
        vector: list[float],
    ) -> str:
        emb_id = f"emb-{uuid.uuid4().hex[:12]}"
        created_at = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO observation_embeddings (
                  id, tenant_id, observation_id, provider, model_name,
                  model_version, dimensions, vector_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(observation_id, model_name, model_version) DO UPDATE SET
                  vector_json = excluded.vector_json,
                  dimensions = excluded.dimensions,
                  provider = excluded.provider,
                  created_at = excluded.created_at
                """,
                (
                    emb_id,
                    tenant_id,
                    observation_id,
                    provider,
                    model_name,
                    model_version,
                    len(vector),
                    json.dumps(vector),
                    created_at,
                ),
            )
            conn.execute(
                "UPDATE observations SET ingestion_status = 'embedded' WHERE tenant_id = ? AND id = ? AND ingestion_status IN ('stored', 'normalized')",
                (tenant_id, observation_id),
            )
        return emb_id

    def list_embeddings(
        self, tenant_id: str, model_name: str | None = None
    ) -> list[dict[str, Any]]:
        clauses = ["tenant_id = ?"]
        params: list[Any] = [tenant_id]
        if model_name:
            clauses.append("model_name = ?")
            params.append(model_name)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM observation_embeddings WHERE {' AND '.join(clauses)} ORDER BY created_at DESC",
                params,
            ).fetchall()
        return [
            {
                "id": r["id"],
                "tenant_id": r["tenant_id"],
                "observation_id": r["observation_id"],
                "provider": r["provider"],
                "model_name": r["model_name"],
                "model_version": r["model_version"],
                "dimensions": r["dimensions"],
                "vector": json.loads(r["vector_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Clusters & Memberships
    # ------------------------------------------------------------------
    def replace_clusters(
        self,
        tenant_id: str,
        clusters: list[dict[str, Any]],
        memberships: list[dict[str, Any]],
    ) -> None:
        with self.transaction() as conn:
            conn.execute("DELETE FROM cluster_memberships WHERE tenant_id = ?", (tenant_id,))
            conn.execute("DELETE FROM clusters WHERE tenant_id = ?", (tenant_id,))
            for c in clusters:
                conn.execute(
                    """
                    INSERT INTO clusters (
                      id, tenant_id, title, description, product_category,
                      observation_count, distinct_source_count, first_observed_at,
                      last_observed_at, confidence, processing_version, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c["id"],
                        tenant_id,
                        c["title"],
                        c["description"],
                        c.get("product_category"),
                        c["observation_count"],
                        c["distinct_source_count"],
                        c.get("first_observed_at"),
                        c.get("last_observed_at"),
                        c["confidence"],
                        c["processing_version"],
                        c["created_at"],
                    ),
                )
            for m in memberships:
                conn.execute(
                    """
                    INSERT INTO cluster_memberships (
                      id, tenant_id, cluster_id, observation_id,
                      similarity_to_centroid, is_representative, processing_version, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"cm-{uuid.uuid4().hex[:12]}",
                        tenant_id,
                        m["cluster_id"],
                        m["observation_id"],
                        m["similarity_to_centroid"],
                        1 if m.get("is_representative") else 0,
                        m["processing_version"],
                        m["created_at"],
                    ),
                )
                conn.execute(
                    """
                    UPDATE observations
                    SET ingestion_status = 'clustered',
                        record_status = CASE WHEN record_status IN ('IMPORTED', 'OBSERVED') THEN 'ANALYZED' ELSE record_status END
                    WHERE tenant_id = ? AND id = ?
                    """,
                    (tenant_id, m["observation_id"]),
                )

    def list_clusters(self, tenant_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM clusters WHERE tenant_id = ? ORDER BY observation_count DESC, created_at DESC",
                (tenant_id,),
            ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            with self._lock:
                member_rows = self._conn.execute(
                    """
                    SELECT o.*, cm.cluster_id AS cluster_id, c.title AS cluster_title, 0 AS duplicate_candidate_count
                    FROM cluster_memberships cm
                    JOIN observations o ON o.id = cm.observation_id
                    JOIN clusters c ON c.id = cm.cluster_id
                    WHERE cm.tenant_id = ? AND cm.cluster_id = ?
                    ORDER BY cm.is_representative DESC, cm.similarity_to_centroid DESC
                    LIMIT 5
                    """,
                    (tenant_id, r["id"]),
                ).fetchall()
            results.append(
                {
                    "id": r["id"],
                    "tenant_id": r["tenant_id"],
                    "title": r["title"],
                    "description": r["description"],
                    "product_category": r["product_category"],
                    "observation_count": r["observation_count"],
                    "distinct_source_count": r["distinct_source_count"],
                    "first_observed_at": r["first_observed_at"],
                    "last_observed_at": r["last_observed_at"],
                    "confidence": r["confidence"],
                    "processing_version": r["processing_version"],
                    "is_generated_summary": True,
                    "representative_observations": [self._hydrate_observation(m) for m in member_rows],
                    "created_at": r["created_at"],
                }
            )
        return results

    def get_cluster_detail(self, tenant_id: str, cluster_id: str) -> dict[str, Any] | None:
        matches = [c for c in self.list_clusters(tenant_id) if c["id"] == cluster_id]
        if not matches:
            return None
        cluster = matches[0]
        with self._lock:
            member_rows = self._conn.execute(
                """
                SELECT o.*, cm.cluster_id AS cluster_id, c.title AS cluster_title,
                       cm.similarity_to_centroid, cm.is_representative,
                       0 AS duplicate_candidate_count
                FROM cluster_memberships cm
                JOIN observations o ON o.id = cm.observation_id
                JOIN clusters c ON c.id = cm.cluster_id
                WHERE cm.tenant_id = ? AND cm.cluster_id = ?
                ORDER BY cm.similarity_to_centroid DESC
                """,
                (tenant_id, cluster_id),
            ).fetchall()
        cluster["members"] = [
            {
                **self._hydrate_observation(m),
                "similarity_to_centroid": m["similarity_to_centroid"],
                "is_representative": bool(m["is_representative"]),
            }
            for m in member_rows
        ]
        return cluster

    # ------------------------------------------------------------------
    # Connectors & Ingestion Jobs
    # ------------------------------------------------------------------
    def upsert_connector_state(
        self,
        *,
        tenant_id: str,
        connector_type: str,
        status: str,
        last_tested_at: str | None = None,
        last_synced_at: str | None = None,
        last_attempted_at: str | None = None,
        last_error: str | None = None,
        quota_info: dict[str, Any] | None = None,
    ) -> None:
        with self.transaction() as conn:
            existing = conn.execute(
                "SELECT * FROM connector_states WHERE tenant_id = ? AND connector_type = ?",
                (tenant_id, connector_type),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO connector_states (
                  tenant_id, connector_type, status, last_tested_at, last_synced_at,
                  last_attempted_at, last_error, quota_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(tenant_id, connector_type) DO UPDATE SET
                  status = excluded.status,
                  last_tested_at = COALESCE(excluded.last_tested_at, connector_states.last_tested_at),
                  last_synced_at = COALESCE(excluded.last_synced_at, connector_states.last_synced_at),
                  last_attempted_at = COALESCE(excluded.last_attempted_at, connector_states.last_attempted_at),
                  last_error = excluded.last_error,
                  quota_json = COALESCE(excluded.quota_json, connector_states.quota_json)
                """,
                (
                    tenant_id,
                    connector_type,
                    status,
                    last_tested_at or (existing["last_tested_at"] if existing else None),
                    last_synced_at or (existing["last_synced_at"] if existing else None),
                    last_attempted_at or (existing["last_attempted_at"] if existing else None),
                    last_error,
                    json.dumps(quota_info if quota_info is not None else (json.loads(existing["quota_json"]) if existing else {})),
                ),
            )

    def get_connector_states(self, tenant_id: str) -> dict[str, dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM connector_states WHERE tenant_id = ?",
                (tenant_id,),
            ).fetchall()
        return {
            r["connector_type"]: {
                "status": r["status"],
                "last_tested_at": r["last_tested_at"],
                "last_synced_at": r["last_synced_at"],
                "last_attempted_at": r["last_attempted_at"],
                "last_error": r["last_error"],
                "quota_info": json.loads(r["quota_json"]),
            }
            for r in rows
        }

    def create_job(
        self,
        *,
        tenant_id: str,
        job_type: str,
        source_type: str,
        status: str = "running",
        dataset_id: str | None = None,
        idempotency_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self.transaction() as conn:
            if idempotency_key:
                existing = conn.execute(
                    "SELECT * FROM ingestion_jobs WHERE tenant_id = ? AND idempotency_key = ?",
                    (tenant_id, idempotency_key),
                ).fetchone()
                if existing:
                    hydrated = self._hydrate_job(existing)
                    hydrated["deduplicated"] = True
                    return hydrated

            conn.execute(
                """
                INSERT INTO ingestion_jobs (
                  id, tenant_id, dataset_id, job_type, source_type, idempotency_key,
                  status, metadata_json, started_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    tenant_id,
                    dataset_id,
                    job_type,
                    source_type,
                    idempotency_key,
                    status,
                    json.dumps(metadata or {}),
                    now,
                    now,
                ),
            )
        job = self.get_job(tenant_id, job_id)  # type: ignore[return-value]
        job["deduplicated"] = False
        return job

    def fail_stale_jobs(self, tenant_id: str, timeout_seconds: int | None = None) -> list[dict[str, Any]]:
        """Detect running jobs older than timeout_seconds and mark them failed cleanly."""
        limit = timeout_seconds if timeout_seconds is not None else get_settings().job_stale_timeout_seconds
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        timed_out_ids: list[str] = []
        with self.transaction() as conn:
            running = conn.execute(
                "SELECT id, started_at FROM ingestion_jobs WHERE tenant_id = ? AND status = 'running'",
                (tenant_id,),
            ).fetchall()
            for r in running:
                started_raw = r["started_at"]
                if not started_raw:
                    continue
                try:
                    started_dt = datetime.fromisoformat(started_raw.replace("Z", "+00:00"))
                    if started_dt.tzinfo is None:
                        started_dt = started_dt.replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
                if (now_dt - started_dt).total_seconds() >= limit:
                    msg = f"Job exceeded execution timeout ({limit}s) and was transitioned to failed."
                    conn.execute(
                        "UPDATE ingestion_jobs SET status = 'failed', error_message = ?, finished_at = ? WHERE tenant_id = ? AND id = ?",
                        (msg, now_iso, tenant_id, r["id"]),
                    )
                    conn.execute(
                        """
                        INSERT INTO ingestion_job_errors (
                          id, tenant_id, job_id, row_number, error_code, error_message, raw_payload_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            f"jerr-{uuid.uuid4().hex[:12]}",
                            tenant_id,
                            r["id"],
                            None,
                            "job_timeout",
                            msg,
                            json.dumps({"timeout_seconds": limit}),
                            now_iso,
                        ),
                    )
                    timed_out_ids.append(r["id"])
        return [j for jid in timed_out_ids if (j := self.get_job(tenant_id, jid))]

    def finish_job(
        self,
        *,
        tenant_id: str,
        job_id: str,
        status: str,
        dataset_id: str | None = None,
        retrieved_count: int = 0,
        imported_count: int = 0,
        duplicate_count: int = 0,
        rejected_count: int = 0,
        error_message: str | None = None,
        errors: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self.transaction() as conn:
            conn.execute(
                """
                UPDATE ingestion_jobs
                SET status = ?,
                    dataset_id = COALESCE(?, dataset_id),
                    retrieved_count = ?,
                    imported_count = ?,
                    duplicate_count = ?,
                    rejected_count = ?,
                    error_message = ?,
                    finished_at = ?
                WHERE tenant_id = ? AND id = ?
                """,
                (
                    status,
                    dataset_id,
                    retrieved_count,
                    imported_count,
                    duplicate_count,
                    rejected_count,
                    error_message,
                    now,
                    tenant_id,
                    job_id,
                ),
            )
            for err in errors or []:
                conn.execute(
                    """
                    INSERT INTO ingestion_job_errors (
                      id, tenant_id, job_id, row_number, error_code, error_message, raw_payload_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"jerr-{uuid.uuid4().hex[:12]}",
                        tenant_id,
                        job_id,
                        err.get("row_number"),
                        err.get("error_code", "validation_error"),
                        err.get("error_message", ""),
                        json.dumps(err.get("raw_row", {})),
                        now,
                    ),
                )
        return self.get_job(tenant_id, job_id)

    def increment_job_retry(self, tenant_id: str, job_id: str) -> dict[str, Any] | None:
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM ingestion_jobs WHERE tenant_id = ? AND id = ?",
                (tenant_id, job_id),
            ).fetchone()
            if not row:
                return None
            if row["retry_count"] >= row["max_retries"]:
                return self._hydrate_job(row)
            conn.execute(
                """
                UPDATE ingestion_jobs
                SET retry_count = retry_count + 1, status = 'queued', error_message = NULL
                WHERE tenant_id = ? AND id = ?
                """,
                (tenant_id, job_id),
            )
        return self.get_job(tenant_id, job_id)

    def _hydrate_job(self, r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "tenant_id": r["tenant_id"],
            "dataset_id": r["dataset_id"],
            "job_type": r["job_type"],
            "source_type": r["source_type"],
            "idempotency_key": r["idempotency_key"],
            "status": r["status"],
            "retrieved_count": r["retrieved_count"],
            "imported_count": r["imported_count"],
            "duplicate_count": r["duplicate_count"],
            "rejected_count": r["rejected_count"],
            "retry_count": r["retry_count"],
            "max_retries": r["max_retries"],
            "error_message": r["error_message"],
            "metadata": json.loads(r["metadata_json"]),
            "started_at": r["started_at"],
            "finished_at": r["finished_at"],
            "created_at": r["created_at"],
        }

    def get_job(self, tenant_id: str, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM ingestion_jobs WHERE tenant_id = ? AND id = ?",
                (tenant_id, job_id),
            ).fetchone()
        return self._hydrate_job(row) if row else None

    def list_jobs(self, tenant_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ingestion_jobs WHERE tenant_id = ? ORDER BY created_at DESC LIMIT ?",
                (tenant_id, limit),
            ).fetchall()
        return [self._hydrate_job(r) for r in rows]

    def list_job_errors(self, tenant_id: str, job_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM ingestion_job_errors WHERE tenant_id = ? AND job_id = ? ORDER BY row_number ASC",
                (tenant_id, job_id),
            ).fetchall()
        return [
            {
                "row_number": r["row_number"],
                "error_code": r["error_code"],
                "error_message": r["error_message"],
                "raw_row": json.loads(r["raw_payload_json"]),
            }
            for r in rows
        ]

    def get_operations_metrics(self, tenant_id: str) -> dict[str, Any]:
        timed_out = self.fail_stale_jobs(tenant_id)
        with self._lock:
            obs_total = self._conn.execute(
                "SELECT COUNT(*) FROM observations WHERE tenant_id = ?", (tenant_id,)
            ).fetchone()[0]
            backlog = self._conn.execute(
                "SELECT COUNT(*) FROM observations WHERE tenant_id = ? AND ingestion_status IN ('stored', 'normalized')",
                (tenant_id,),
            ).fetchone()[0]
            pending_dups = self._conn.execute(
                "SELECT COUNT(*) FROM observation_duplicates WHERE tenant_id = ? AND review_status = 'pending'",
                (tenant_id,),
            ).fetchone()[0]
            cluster_count = self._conn.execute(
                "SELECT COUNT(*) FROM clusters WHERE tenant_id = ?", (tenant_id,)
            ).fetchone()[0]
            job_totals = self._conn.execute(
                """
                SELECT COALESCE(SUM(retrieved_count), 0) AS retrieved,
                       COALESCE(SUM(imported_count), 0) AS imported,
                       COALESCE(SUM(duplicate_count), 0) AS duplicates,
                       COALESCE(SUM(rejected_count), 0) AS rejected,
                       SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS failed_jobs
                FROM ingestion_jobs WHERE tenant_id = ?
                """,
                (tenant_id,),
            ).fetchone()
        return {
            "total_observations": obs_total,
            "processing_backlog": backlog,
            "pending_duplicate_reviews": pending_dups,
            "active_clusters": cluster_count,
            "retrieved_records": job_totals["retrieved"],
            "imported_records": job_totals["imported"],
            "duplicate_records": job_totals["duplicates"],
            "rejected_records": job_totals["rejected"],
            "failed_jobs": job_totals["failed_jobs"] or 0,
            "recovered_stale_jobs": len(timed_out),
        }


_DEFAULT_STORE: SignalStore | None = None


def get_signal_store() -> SignalStore:
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = SignalStore()
    return _DEFAULT_STORE
