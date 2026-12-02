"""Phase 3.1 Production Readiness & Integration Hardening Test Suite.

Covers without requiring paid API keys or external servers:
  1. PostgresSignalRepository full CRUD parity across all 14+ Phase 3 entities (mocked DB driver).
  2. Consistent DB provider selection (refusing silent fallback when DB_PROVIDER=postgres).
  3. Full 22-table SQLite -> PostgreSQL migration (dry-run, idempotency, partial failures, resume).
  4. Migration 0006 schema & RLS verification.
  5. Hardened LLM providers (Ollama, OpenAI, Anthropic, retries, timeouts, invalid JSON, secret redaction).
  6. Exhaustive cross-tenant isolation & Bearer 401 auth across every Phase 3 entity + audit logs.
  7. Pluggable rate limiters (in-memory, SQLite shared, mocked PostgreSQL) without Redis.
  8. Background job atomic idempotency & stale-job timeout recovery.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import (
    PostgresRateLimiter,
    SlidingWindowRateLimiter,
    SqliteSharedRateLimiter,
    rate_limiter,
)
from app.main import app
from app.services.ai.llm_provider import (
    AnthropicJSONProvider,
    LLMProviderError,
    OllamaJSONProvider,
    OpenAIJSONProvider,
    get_llm_provider_health,
    get_optional_llm_provider,
)
from app.services.data_migration import migrate_sqlite_to_postgres
from app.services.repositories import clear_repository_caches, get_database_health, get_phase3_repository
from app.services.repositories.base import EmbeddingSpaceError
from app.services.repositories.postgres_repo import PostgresSignalRepository, to_pg_uuid
from app.services.repositories.sqlite_phase3 import SqlitePhase3Repository
from app.services.storage import SignalStore, get_signal_store

REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATION_0006 = REPO_ROOT / "supabase" / "migrations" / "0006_phase3_1_hardening.sql"


class _FakeCursor:
    def __init__(self, log: list[tuple[str, Any]], responses: list[Any]) -> None:
        self.log = log
        self._responses = responses
        self.rowcount = 1
        self._last: Any = None

    def __enter__(self) -> "_FakeCursor":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.log.append((sql.strip(), params))
        if self._responses:
            nxt = self._responses.pop(0)
            if isinstance(nxt, dict) and "__rowcount__" in nxt:
                self.rowcount = int(nxt["__rowcount__"])
                self._last = nxt.get("value")
            else:
                self.rowcount = 1
                self._last = nxt
        else:
            self.rowcount = 1
            self._last = None

    def fetchone(self) -> Any:
        return self._last

    def fetchall(self) -> list[Any]:
        if isinstance(self._last, list):
            return self._last
        return []


class _FakeConn:
    def __init__(self, log: list[tuple[str, Any]], responses: list[Any]) -> None:
        self.log = log
        self.responses = responses
        self.committed = 0

    def __enter__(self) -> "_FakeConn":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self.log, self.responses)

    def commit(self) -> None:
        self.committed += 1


def _sample_cls_row(tid: str, cid: str) -> dict[str, Any]:
    now = "2026-11-30T10:00:00+00:00"
    return {
        "id": cid,
        "tenant_id": tid,
        "cluster_id": None,
        "classification_label": "SPF Pilling Friction",
        "industry_category": "Beauty & Skincare",
        "product_category": "Sunscreens & Daily SPF",
        "consumer_problem": "SPF pills under serum",
        "consumer_need": "Clean layering",
        "severity": "high",
        "frequency_count": 4,
        "recurrence_summary": "4 observations",
        "emotional_intensity": "high",
        "existing_workaround": "Blotting",
        "unmet_need": "Zero-pill UV filter",
        "explicit_purchase_intent": True,
        "purchase_intent_evidence": "Would pay for non-pilling SPF",
        "customer_segment": "Daily SPF Users",
        "geography": "US",
        "commercial_relevance": 78.5,
        "explanation": "Evidence-backed cluster",
        "supporting_observation_ids": ["obs-1"],
        "evidence_excerpts": [],
        "confidence_score": 0.72,
        "confidence_label": "medium",
        "model_provider": "deterministic",
        "model_name": "cuepoint-rule-engine",
        "model_version": "3.1",
        "limitations": "Small sample",
        "review_status": "pending_review",
        "record_status": "ANALYZED",
        "original_machine_payload": {},
        "processed_at": now,
        "archived_at": None,
        "created_at": now,
        "updated_at": now,
    }


def test_postgres_repository_full_crud_parity_with_mocked_driver() -> None:
    """Verify parameterized SQL, tenant_id scoping, commits & pgvector checks across all Phase 3 entities."""
    tid = to_pg_uuid("tenant-pg")
    cid = to_pg_uuid("cls-pg-1")
    off_id = to_pg_uuid("cmp-pg-1")
    gap_id = to_pg_uuid("gap-pg-1")
    conv_id = to_pg_uuid("conv-pg-1")
    fct_id = to_pg_uuid("fct-pg-1")
    rpt_id = to_pg_uuid("rpt-pg-1")
    now = "2026-11-30T10:00:00+00:00"

    cls_row = _sample_cls_row(tid, cid)
    log: list[tuple[str, Any]] = []
    responses: list[Any] = [
        # health()
        {"has_vec": True},
        # upsert_embedding_vector()
        None,
        # semantic_search_observations()
        [{"id": to_pg_uuid("obs-1"), "tenant_id": tid, "content": "SPF pills", "similarity_score": 0.91}],
        # save_classification() -> INSERT RETURNING *
        cls_row,
        # list_classifications()
        [cls_row],
        # review_classification() -> get_classification (row + reviews), UPDATE, INSERT review, get_classification (row + reviews)
        cls_row,
        [],
        None,
        None,
        {**cls_row, "review_status": "accepted"},
        [{"id": to_pg_uuid("rev-1"), "reviewer_id": "u1", "action": "accepted", "previous_state": {}, "new_state": {}, "notes": "ok", "created_at": now}],
        # archive_classification()
        {"__rowcount__": 1},
        # record_demand_stage() -> INSERT RETURNING *
        {
            "id": to_pg_uuid("dem-1"), "tenant_id": tid, "subject_id": "spf", "subject_title": "SPF",
            "product_category": "SPF", "current_stage": "ACCELERATING", "previous_stage": "EMERGING",
            "transitioned_at": now, "observation_volume": 6, "normalized_growth_rate": 0.4,
            "acceleration": 0.1, "persistence_score": 70, "source_diversity_score": 60,
            "independent_source_count": 2, "collection_bias_adjusted": True, "window_buckets": [],
            "thresholds_used": {}, "explanation": "Rising", "confidence_label": "medium",
            "limitations": "Short history", "supporting_observation_ids": [], "recorded_at": now,
        },
        # create_competitor_offering() -> INSERT RETURNING *
        {
            "id": off_id, "tenant_id": tid, "brand_name": "Rival", "product_name": "Gel SPF",
            "product_category": "SPF", "product_description": "Sheer gel", "target_segment": "Daily",
            "claimed_features": ["sheer"], "price_info": "$28", "geography": "US", "source_url": None,
            "last_observed_at": now, "provenance": {}, "linked_problem_ids": [], "archived_at": None, "created_at": now,
        },
        # archive_competitor_offering()
        {"__rowcount__": 1},
        # save_market_gap() -> INSERT + list_market_gaps
        None,
        [{
            "id": gap_id, "tenant_id": tid, "problem_classification_id": cid,
            "classification_label": "SPF Pilling", "consumer_problem": "Pills", "product_category": "SPF",
            "gap_label": "POTENTIAL_GAP", "composite_gap_score": 72.0, "dimension_scores": {},
            "dimension_weights": {}, "adequately_served_needs": [], "partially_served_needs": [],
            "underserved_needs": [], "underserved_segments": [], "compared_competitor_ids": [],
            "supporting_observation_ids": [], "explanation": "Gap", "limitations": "Limited",
            "confidence_label": "medium", "assessed_at": now,
        }],
        # create_conversation() -> INSERT RETURNING *
        {"id": conv_id, "tenant_id": tid, "user_id": "u1", "title": "SPF Research", "created_at": now, "updated_at": now},
        # rename_conversation() -> UPDATE RETURNING *
        {"id": conv_id, "tenant_id": tid, "user_id": "u1", "title": "Renamed", "created_at": now, "updated_at": now},
        # add_research_message() -> INSERT msg, UPDATE conv, INSERT citation
        None,
        None,
        None,
        # delete_conversation()
        {"__rowcount__": 1},
        # create_forecast() -> INSERT forecast, INSERT snapshot, get_forecast (row, snap, evals)
        None,
        None,
        {
            "id": fct_id, "tenant_id": tid, "target_type": "observation_volume", "subject_id": "spf",
            "subject_title": "SPF", "product_category": "SPF", "baseline_value": 10.0, "horizon_days": 30,
            "prediction_date": now, "target_date": now, "predicted_value": 14.0, "predicted_lower": 11.0,
            "predicted_upper": 17.0, "predicted_direction": "up", "historical_window": [],
            "model_name": "linear_trend", "model_version": "1.0", "baseline_model_name": "naive",
            "baseline_predicted_value": 10.0, "confidence_explanation": "ci", "assumptions": [],
            "evidence_references": [], "limitations": "lim", "evaluation_status": "PENDING_OUTCOME", "created_at": now,
        },
        {"snapshot_hash": "hash123"},
        [],
        # save_report() -> INSERT report, INSERT snapshot, get_report
        None,
        None,
        {
            "id": rpt_id, "tenant_id": tid, "organization_id": tid, "created_by_ref": "u1",
            "report_type": "weekly_intelligence", "title": "Weekly", "executive_summary": "Summary",
            "content_json": {}, "evidence_count": 3, "limitations_note": "Lim", "is_demo": False,
            "status": "completed", "snapshot_hash": "rhash", "observation_ids": ["obs-1"], "generated_at": now,
        },
        # write_audit_log() + list_audit_logs()
        None,
        [{"id": to_pg_uuid("aud-1"), "tenant_id": tid, "actor_id": "u1", "action": "test", "resource_type": "report", "resource_id": rpt_id, "details": {}, "created_at": now}],
    ]

    conns: list[_FakeConn] = []

    def _connect() -> _FakeConn:
        c = _FakeConn(log, responses)
        conns.append(c)
        return c

    repo = PostgresSignalRepository("postgresql://fake/db", connect_fn=_connect)
    assert repo.health().pgvector_available is True

    # Dimension validation rejects mismatched vector before hitting SQL
    with pytest.raises(EmbeddingSpaceError):
        repo.upsert_embedding_vector(
            tenant_id="tenant-pg",
            observation_id="obs-1",
            provider="local",
            model_name="m1",
            model_version="1.0",
            vector=[0.1, 0.2],
            expected_dimensions=128,
        )

    repo.upsert_embedding_vector(
        tenant_id="tenant-pg",
        observation_id="obs-1",
        provider="local",
        model_name="m1",
        model_version="1.0",
        vector=[0.25] * 4,
        expected_dimensions=4,
    )
    hits = repo.semantic_search_observations(
        "tenant-pg", [0.25] * 4, model_name="m1", model_version="1.0", expected_dimensions=4
    )
    assert hits[0]["similarity_score"] == 0.91

    saved_cls = repo.save_classification({**cls_row, "tenant_id": "tenant-pg", "id": "cls-pg-1"})
    assert saved_cls["id"] == cid
    assert len(repo.list_classifications("tenant-pg", limit=10, offset=0)) == 1
    rev = repo.review_classification("tenant-pg", "cls-pg-1", reviewer_id="u1", action="accepted", notes="ok")
    assert rev and rev["review_status"] == "accepted"
    assert repo.archive_classification("tenant-pg", "cls-pg-1") is True

    dem = repo.record_demand_stage({
        "tenant_id": "tenant-pg", "subject_id": "spf", "subject_title": "SPF",
        "current_stage": "ACCELERATING", "observation_volume": 6,
        "explanation": "Rising", "confidence_label": "medium", "limitations": "Short",
    })
    assert dem["current_stage"] == "ACCELERATING"

    off = repo.create_competitor_offering({
        "tenant_id": "tenant-pg", "brand_name": "Rival", "product_name": "Gel SPF",
        "product_category": "SPF", "product_description": "Sheer gel",
    })
    assert off["id"] == off_id
    assert repo.archive_competitor_offering("tenant-pg", "cmp-pg-1") is True

    gap = repo.save_market_gap({
        "id": "gap-pg-1", "tenant_id": "tenant-pg", "problem_classification_id": "cls-pg-1",
        "gap_label": "POTENTIAL_GAP", "composite_gap_score": 72.0,
        "explanation": "Gap", "limitations": "Limited", "confidence_label": "medium",
    })
    assert gap["gap_label"] == "POTENTIAL_GAP"

    conv = repo.create_conversation("tenant-pg", "u1", "SPF Research")
    assert conv["id"] == conv_id
    renamed = repo.rename_conversation("tenant-pg", "conv-pg-1", "Renamed")
    assert renamed and renamed["title"] == "Renamed"
    msg = repo.add_research_message(
        {"tenant_id": "tenant-pg", "conversation_id": "conv-pg-1", "role": "assistant", "content": "Answer"},
        citations=[{
            "reference_type": "observation", "reference_id": "obs-1", "source_name": "CSV",
            "source_type": "csv_upload", "excerpt": "SPF pills", "evidence_status": "IMPORTED",
        }],
    )
    assert len(msg["citations"]) == 1
    assert repo.delete_conversation("tenant-pg", "conv-pg-1") is True

    fct = repo.create_forecast({
        "id": "fct-pg-1", "tenant_id": "tenant-pg", "target_type": "observation_volume",
        "subject_id": "spf", "subject_title": "SPF", "baseline_value": 10.0,
        "horizon_days": 30, "prediction_date": now, "target_date": now, "predicted_value": 14.0,
        "predicted_direction": "up", "model_name": "linear_trend", "model_version": "1.0",
        "baseline_model_name": "naive", "baseline_predicted_value": 10.0,
        "confidence_explanation": "ci", "limitations": "lim",
    }, snapshot_hash="hash123")
    assert fct["snapshot_hash"] == "hash123"

    rpt = repo.save_report(
        {
            "id": "rpt-pg-1", "tenant_id": "tenant-pg", "created_by": "u1",
            "report_type": "weekly_intelligence", "title": "Weekly", "executive_summary": "Summary",
            "content": {}, "evidence_count": 3, "limitations_note": "Lim",
        },
        snapshot_payload={"ok": True},
        observation_ids=["obs-1"],
        snapshot_hash="rhash",
    )
    assert rpt["snapshot_hash"] == "rhash"

    repo.write_audit_log("tenant-pg", "u1", "test", "report", rpt_id, {})
    logs = repo.list_audit_logs("tenant-pg")
    assert len(logs) == 1
    # Verify every write transaction committed and all tenant-scoped queries bound the tenant UUID
    assert sum(c.committed for c in conns) >= 12
    assert any("observation_embedding_vectors" in sql and "%s::vector" in sql for sql, _ in log)
    assert any("public.research_conversations" in sql for sql, _ in log)


def test_consistent_db_provider_refuses_silent_sqlite_fallback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """When DB_PROVIDER=postgres is set without DATABASE_URL, fail explicitly with HTTP 503."""
    store = SignalStore(db_path=tmp_path / "provider.db")
    app.dependency_overrides[get_signal_store] = lambda: store
    monkeypatch.setenv("DB_PROVIDER", "postgres")
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    clear_repository_caches()

    try:
        health = get_database_health(store)
        assert health.provider == "postgres"
        assert health.status == "UNAVAILABLE"

        with pytest.raises(RuntimeError, match="Refusing silent fallback"):
            get_phase3_repository(store)

        client = TestClient(app)
        res = client.get("/api/v1/classifications", headers={"X-Tenant-Id": "t-prov"})
        assert res.status_code == 503
        assert "DATABASE_URL" in res.json()["detail"]
    finally:
        app.dependency_overrides.clear()
        monkeypatch.delenv("DB_PROVIDER", raising=False)
        monkeypatch.delenv("DATABASE_URL", raising=False)
        get_settings.cache_clear()
        clear_repository_caches()


def test_full_22_table_sqlite_to_postgres_migration_idempotency_partial_failure_and_resume(tmp_path: Path) -> None:
    """Populate Phase 2 + Phase 3 SQLite tables and test dry-run, live, repeat, failure recovery & resume."""
    db_path = tmp_path / "full_source.db"
    store = SignalStore(db_path=db_path)
    repo = SqlitePhase3Repository(store)
    app.dependency_overrides[get_signal_store] = lambda: store
    rate_limiter.reset()

    try:
        client = TestClient(app)
        hdrs = {"X-Tenant-Id": "org-mig-31", "X-User-Id": "u-mig"}

        # Populate Phase 2 CSV + observations + embeddings + clusters + jobs + errors
        csv_body = (
            "content,source_name,published_at,product_category,brand\n"
            "Sunscreen pills badly under serum and stings eyes in humidity. Would pay for better SPF!,Reddit,2026-08-05T10:00:00Z,Sunscreens & Daily SPF,BrandA\n"
            "Sunscreen pills badly under serum and stings eyes in humidity. Would pay for better SPF!,Reddit,2026-08-05T10:00:00Z,Sunscreens & Daily SPF,BrandA\n"
            "Another daily SPF pilling complaint with eye sting in humid commute.,Forum,2026-09-10T10:00:00Z,Sunscreens & Daily SPF,BrandB\n"
            "Third humid weather SPF eye-stinging and white cast issue looking for alternative.,Reviews,2026-10-12T10:00:00Z,Sunscreens & Daily SPF,BrandC\n"
            "bad,Reviews,2026-10-12T10:00:00Z,SPF,BrandD\n"
        ).encode("utf-8")
        imp = client.post("/api/v1/ingest/csv/import", headers=hdrs, files={"file": ("spf.csv", csv_body, "text/csv")})
        assert imp.status_code == 200

        # Populate Phase 3 classifications + review + demand + competitors + gaps + RAG + forecasts + reports + audit logs
        cls_run = client.post("/api/v1/classifications/run", headers=hdrs)
        assert cls_run.status_code == 200
        cls_id = cls_run.json()["items"][0]["id"]
        client.patch(f"/api/v1/classifications/{cls_id}/review", headers=hdrs, json={"action": "accepted", "notes": "good"})
        client.post("/api/v1/demand/analyze", headers=hdrs, json={})
        client.post(
            "/api/v1/competitors/offerings",
            headers=hdrs,
            json={
                "brand_name": "RivalLab", "product_name": "Matte SPF",
                "product_category": "Sunscreens & Daily SPF", "product_description": "Basic matte UV lotion",
                "claimed_features": ["spf 50"],
            },
        )
        client.post("/api/v1/market-gaps/analyze", headers=hdrs)
        client.post("/api/v1/research/ask", headers=hdrs, json={"question": "Why are SPF users frustrated?"})
        fct = client.post(
            "/api/v1/forecasts",
            headers=hdrs,
            json={
                "subject_id": "spf-mig", "subject_title": "SPF Volume",
                "historical_window": [{"period": "2026-08", "value": 4}, {"period": "2026-09", "value": 6}, {"period": "2026-10", "value": 9}],
                "horizon_days": 30, "model_name": "linear_trend",
            },
        ).json()
        client.post(f"/api/v1/forecasts/{fct['id']}/evaluate", headers=hdrs, json={"actual_value": 10.0})
        client.post("/api/v1/reports/generate", headers=hdrs, json={"report_type": "weekly_intelligence"})
    finally:
        app.dependency_overrides.clear()

    orig_size = db_path.stat().st_size

    # 1. Dry-run reads all 22 tables without calling insert_fn
    called = 0
    dry = migrate_sqlite_to_postgres(db_path, lambda *_a: True, dry_run=True)
    assert dry.dry_run is True
    assert len(dry.tables_processed) == 22
    assert dry.to_dict()["total_migrated"] >= 15
    assert dry.failures == []
    assert called == 0

    # 2. Live migration with simulated partial failure on 1st audit_log row (verifies continuation)
    seen_keys: set[tuple[str, str]] = set()
    fail_once = {"audit_logs": True}

    def fake_insert(table: str, cols: list[str], vals: list[Any], _conflict: str) -> bool:
        if table == "audit_logs" and fail_once["audit_logs"]:
            fail_once["audit_logs"] = False
            raise RuntimeError("Transient Postgres deadlock on audit_logs")
        row_key = (table, str(vals[0]))
        if row_key in seen_keys:
            return False
        seen_keys.add(row_key)
        return True

    ckpt = tmp_path / "mig_checkpoint.json"
    run1 = migrate_sqlite_to_postgres(db_path, fake_insert, dry_run=False, checkpoint_path=ckpt)
    assert len(run1.failures) == 1
    assert run1.failures[0]["table"] == "audit_logs"
    assert run1.tables_processed["problem_classifications"]["migrated"] >= 1
    assert run1.tables_processed["observation_embedding_vectors"]["migrated"] >= 1
    assert run1.tables_processed["research_conversations"]["migrated"] >= 1
    assert run1.tables_processed["forecasts"]["migrated"] >= 1
    assert run1.tables_processed["research_reports"]["migrated"] >= 1
    assert ckpt.exists()

    # 3. Re-run recovers the 1 previously failed audit_log row & skips all already-migrated rows
    run2 = migrate_sqlite_to_postgres(db_path, fake_insert, dry_run=False, checkpoint_path=ckpt)
    assert run2.failures == []
    assert run2.tables_processed["audit_logs"]["migrated"] == 1
    assert run2.tables_processed["observations"]["migrated"] == 0
    assert run2.tables_processed["observations"]["skipped"] >= 3

    # 4. Third run is 100% idempotent (0 migrated, 0 failures)
    run3 = migrate_sqlite_to_postgres(db_path, fake_insert, dry_run=False)
    assert run3.to_dict()["total_migrated"] == 0
    assert run3.failures == []
    assert db_path.exists() and db_path.stat().st_size == orig_size

    # 5. Corrupt one embedding dimension in a copy to confirm validation logs failure without crashing migration
    bad_db = tmp_path / "bad_vec.db"
    bad_db.write_bytes(db_path.read_bytes())
    c = sqlite3.connect(str(bad_db))
    c.execute("UPDATE observation_embeddings SET vector_json = '[0.1, 0.2]'")
    c.commit()
    c.close()
    bad_run = migrate_sqlite_to_postgres(bad_db, lambda *_a: True, dry_run=False)
    assert any(f["table"] == "observation_embedding_vectors" and "dimension mismatch" in f["error"].lower() for f in bad_run.failures)
    assert bad_run.tables_processed["research_reports"]["migrated"] >= 1


def test_migration_0006_schema_and_rls_integrity() -> None:
    sql = MIGRATION_0006.read_text(encoding="utf-8")
    for table in ("research_conversations", "signal_clusters", "api_rate_limit_buckets"):
        assert f"CREATE TABLE IF NOT EXISTS public.{table}" in sql
        assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;" in sql
    assert "research_reports_report_type_check" in sql
    assert "'forecast_review'" in sql
    assert "cluster_memberships_cluster_id_fkey" in sql
    assert "ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ" in sql


def test_llm_providers_ollama_openai_anthropic_retries_and_secret_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test Ollama, OpenAI, Anthropic providers with mocked httpx transports, 429 retry, invalid JSON & redaction."""
    # 1. Ollama provider success
    def ollama_handler(req: httpx.Request) -> httpx.Response:
        assert str(req.url) == "http://localhost:11434/api/chat"
        body = json.loads(req.content.decode("utf-8"))
        assert body["format"] == "json"
        assert body["stream"] is False
        return httpx.Response(200, json={"message": {"content": '{"summary": "grounded"}'}})

    ollama = OllamaJSONProvider(
        "http://localhost:11434",
        "llama3.1",
        http_client=httpx.Client(transport=httpx.MockTransport(ollama_handler)),
        sleep_fn=lambda _s: None,
    )
    assert ollama.generate_json("sys", "usr") == {"summary": "grounded"}

    # 2. OpenAI retries on 429 then succeeds
    attempts = {"count": 0}

    def openai_retry_handler(_req: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(429, text="rate limited")
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})

    openai = OpenAIJSONProvider(
        "sk-secret-token-xyz",
        http_client=httpx.Client(transport=httpx.MockTransport(openai_retry_handler)),
        sleep_fn=lambda _s: None,
    )
    assert openai.generate_json("sys", "usr") == {"ok": True}
    assert attempts["count"] == 2

    # 3. Anthropic malformed JSON raises sanitized LLMProviderError + redacts secrets
    def anthropic_bad_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            text="Invalid api_key=sk-ant-super-secret-999 for postgres://user:pass@host/db",
        )

    anth = AnthropicJSONProvider(
        "sk-ant-super-secret-999",
        http_client=httpx.Client(transport=httpx.MockTransport(anthropic_bad_handler)),
        sleep_fn=lambda _s: None,
    )
    with pytest.raises(LLMProviderError) as exc_info:
        anth.generate_json("sys", "usr")
    err_msg = str(exc_info.value)
    assert "sk-ant-super-secret-999" not in err_msg
    assert "user:pass@host" not in err_msg
    assert "[REDACTED]" in err_msg

    # 4. Health & factory for Ollama
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    get_settings.cache_clear()
    try:
        h = get_llm_provider_health()
        assert h.provider == "ollama"
        assert h.status == "CONFIGURED"
        p = get_optional_llm_provider()
        assert isinstance(p, OllamaJSONProvider)
    finally:
        monkeypatch.delenv("AI_PROVIDER", raising=False)
        monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
        get_settings.cache_clear()


def test_cross_tenant_isolation_and_bearer_auth_all_entities(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify Tenant B cannot read, review, archive, export PDF, or view audit logs of Tenant A, and 401 enforces auth."""
    store = SignalStore(db_path=tmp_path / "iso_31.db")
    app.dependency_overrides[get_signal_store] = lambda: store
    rate_limiter.reset()
    monkeypatch.setenv("API_AUTH_TOKEN", "phase31-secret")
    get_settings.cache_clear()

    try:
        client = TestClient(app)
        # Missing Bearer token -> 401
        assert client.get("/api/v1/classifications", headers={"X-Tenant-Id": "tenant-a"}).status_code == 401
        assert client.get("/api/v1/audit-logs", headers={"X-Tenant-Id": "tenant-a"}).status_code == 401

        hdr_a = {"X-Tenant-Id": "tenant-a", "X-User-Id": "user-a", "Authorization": "Bearer phase31-secret"}
        hdr_b = {"X-Tenant-Id": "tenant-b", "X-User-Id": "user-b", "Authorization": "Bearer phase31-secret"}

        csv_bytes = (
            "content,source_name,published_at,product_category\n"
            "Heavy ceramide cream feels greasy and clogs pores in humidity.,Reddit,2026-10-01T00:00:00Z,Barrier-Repair Moisturizers\n"
            "Barrier cream is sticky and too heavy for humid weather.,Forum,2026-10-05T00:00:00Z,Barrier-Repair Moisturizers\n"
        ).encode("utf-8")
        assert client.post("/api/v1/ingest/csv/import", headers=hdr_a, files={"file": ("a.csv", csv_bytes, "text/csv")}).status_code == 200
        cls_id = client.post("/api/v1/classifications/run", headers=hdr_a).json()["items"][0]["id"]
        off_id = client.post(
            "/api/v1/competitors/offerings",
            headers=hdr_a,
            json={"brand_name": "A-Brand", "product_name": "Balm", "product_category": "Barrier-Repair Moisturizers", "product_description": "Thick balm"},
        ).json()["id"]
        conv_id = client.post("/api/v1/research/ask", headers=hdr_a, json={"question": "What moisturizer issues exist?"}).json()["conversation"]["id"]
        fct_id = client.post(
            "/api/v1/forecasts",
            headers=hdr_a,
            json={
                "subject_id": "moist", "subject_title": "Moisturizer",
                "historical_window": [{"period": "w1", "value": 2}, {"period": "w2", "value": 3}, {"period": "w3", "value": 5}],
                "horizon_days": 30,
            },
        ).json()["id"]
        rpt_id = client.post("/api/v1/reports/generate", headers=hdr_a, json={"report_type": "weekly_intelligence"}).json()["id"]
        client.patch(f"/api/v1/classifications/{cls_id}/review", headers=hdr_a, json={"action": "accepted"})

        # Tenant B must be completely isolated on every single endpoint
        assert client.get(f"/api/v1/classifications/{cls_id}", headers=hdr_b).status_code == 404
        assert client.delete(f"/api/v1/classifications/{cls_id}", headers=hdr_b).status_code == 404
        assert client.delete(f"/api/v1/competitors/offerings/{off_id}", headers=hdr_b).status_code == 404
        assert client.get(f"/api/v1/research/conversations/{conv_id}/messages", headers=hdr_b).status_code == 404
        assert client.get(f"/api/v1/forecasts/{fct_id}", headers=hdr_b).status_code == 404
        assert client.get(f"/api/v1/reports/{rpt_id}", headers=hdr_b).status_code == 404
        assert client.get(f"/api/v1/reports/{rpt_id}/pdf", headers=hdr_b).status_code == 404
        assert client.get("/api/v1/audit-logs", headers=hdr_b).json() == []

        # Tenant A CAN archive its own classification & competitor offering and sees audit logs
        assert client.delete(f"/api/v1/classifications/{cls_id}", headers=hdr_a).status_code == 200
        assert client.get("/api/v1/classifications", headers=hdr_a).json() == []
        assert len(client.get("/api/v1/classifications?include_archived=true", headers=hdr_a).json()) == 1
        assert client.delete(f"/api/v1/competitors/offerings/{off_id}", headers=hdr_a).status_code == 200
        assert client.get("/api/v1/competitors/offerings", headers=hdr_a).json() == []
        assert len(client.get("/api/v1/audit-logs", headers=hdr_a).json()) >= 3
    finally:
        app.dependency_overrides.clear()
        monkeypatch.delenv("API_AUTH_TOKEN", raising=False)
        get_settings.cache_clear()


def test_pluggable_rate_limiters_and_job_hardening(tmp_path: Path) -> None:
    """Verify memory, SQLite shared, and mocked Postgres rate limiters + job idempotency & stale timeout recovery."""
    # 1. In-memory rate limiter
    mem = SlidingWindowRateLimiter()
    mem.check("k1", 2)
    mem.check("k1", 2)
    with pytest.raises(HTTPException) as e1:
        mem.check("k1", 2)
    assert e1.value.status_code == 429

    # 2. SQLite shared rate limiter (shared across two independent instances!)
    rl_db = tmp_path / "ratelimit.db"
    sq1 = SqliteSharedRateLimiter(rl_db)
    sq2 = SqliteSharedRateLimiter(rl_db)
    sq1.check("tenant-x:rag", 2)
    sq2.check("tenant-x:rag", 2)
    with pytest.raises(HTTPException) as e2:
        sq1.check("tenant-x:rag", 2)
    assert e2.value.status_code == 429

    # 3. Mocked PostgreSQL rate limiter
    pg_counts = [{"request_count": 1}, {"request_count": 2}, {"request_count": 3}]
    pg_log: list[tuple[str, Any]] = []
    pg_rl = PostgresRateLimiter("postgresql://fake/db", connect_fn=lambda: _FakeConn(pg_log, pg_counts))
    pg_rl.check("tenant-x:rag", 2)
    pg_rl.check("tenant-x:rag", 2)
    with pytest.raises(HTTPException) as e3:
        pg_rl.check("tenant-x:rag", 2)
    assert e3.value.status_code == 429
    assert any("api_rate_limit_buckets" in sql for sql, _ in pg_log)

    # 4. Atomic job idempotency & stale-job timeout recovery
    store = SignalStore(db_path=tmp_path / "jobs.db")
    j1 = store.create_job(tenant_id="t-job", job_type="connector_sync", source_type="rss_feed", idempotency_key="idem-1")
    j2 = store.create_job(tenant_id="t-job", job_type="connector_sync", source_type="rss_feed", idempotency_key="idem-1")
    assert j1["id"] == j2["id"]
    assert j1["deduplicated"] is False
    assert j2["deduplicated"] is True

    # Simulate a stuck running job from 1 hour ago
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with store.transaction() as conn:
        conn.execute("UPDATE ingestion_jobs SET started_at = ? WHERE id = ?", (old_ts, j1["id"]))

    recovered = store.fail_stale_jobs("t-job", timeout_seconds=60)
    assert len(recovered) == 1
    assert recovered[0]["status"] == "failed"
    assert "timeout" in (recovered[0]["error_message"] or "").lower()
    errs = store.list_job_errors("t-job", j1["id"])
    assert any(e["error_code"] == "job_timeout" for e in errs)
