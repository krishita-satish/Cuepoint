r"""Staging PostgreSQL & pgvector Integration Test Suite (Phase 3.1).

This suite runs automatically whenever TEST_DATABASE_URL is configured and skips
explicitly when no external staging PostgreSQL database is available locally.

To run against a staging PostgreSQL / Supabase database in PowerShell:
  $env:TEST_DATABASE_URL = "postgresql://user:pass@host:5432/cuepoint_staging"
  .\.venv\Scripts\pytest.exe tests\test_postgres_integration.py -v
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

from app.services.repositories.base import EmbeddingSpaceError
from app.services.repositories.postgres_repo import PostgresSignalRepository, to_pg_uuid

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"

pytestmark = pytest.mark.skipif(
    not TEST_DB_URL.startswith(("postgres://", "postgresql://")),
    reason="TEST_DATABASE_URL not configured — skipping live PostgreSQL/pgvector integration tests.",
)


@pytest.fixture(scope="module")
def pg_repo() -> PostgresSignalRepository:
    import psycopg

    with psycopg.connect(TEST_DB_URL, autocommit=True) as conn:
        for mig in sorted(MIGRATIONS_DIR.glob("000*.sql")):
            conn.execute(mig.read_text(encoding="utf-8"))
    return PostgresSignalRepository(TEST_DB_URL)


def test_postgres_health_and_pgvector_extension(pg_repo: PostgresSignalRepository) -> None:
    health = pg_repo.health()
    assert health.provider == "postgres"
    assert health.status == "CONNECTED"
    assert health.pgvector_available is True


def test_postgres_pgvector_multi_dimension_isolation_and_similarity(pg_repo: PostgresSignalRepository) -> None:
    import psycopg

    tenant_a = str(uuid.uuid4())
    tenant_b = str(uuid.uuid4())
    obs_a1 = str(uuid.uuid4())
    obs_a2 = str(uuid.uuid4())
    obs_b1 = str(uuid.uuid4())

    with psycopg.connect(TEST_DB_URL, autocommit=True) as conn:
        for tid, slug in [(tenant_a, f"t-a-{tenant_a[:8]}"), (tenant_b, f"t-b-{tenant_b[:8]}")]:
            conn.execute(
                "INSERT INTO public.organizations (id, name, slug) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (tid, slug, slug),
            )
        for oid, tid, txt in [
            (obs_a1, tenant_a, "Sunscreen pills badly under serum in humidity"),
            (obs_a2, tenant_a, "Denim waistband gap after one wash"),
            (obs_b1, tenant_b, "Tenant B private observation"),
        ]:
            conn.execute(
                """
                INSERT INTO public.observations (
                  id, tenant_id, source_type, source_name, content, normalized_content, content_hash
                ) VALUES (%s, %s, 'csv_upload', 'Staging', %s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (oid, tid, txt, txt.lower(), f"hash-{oid}"),
            )

    # Insert 128-dim local embeddings & separate 1536-dim model embeddings cleanly
    v128_a1 = [1.0] + [0.0] * 127
    v128_a2 = [0.0, 1.0] + [0.0] * 126
    v1536_a1 = [1.0] + [0.0] * 1535

    pg_repo.upsert_embedding_vector(
        tenant_id=tenant_a, observation_id=obs_a1, provider="local_tfidf",
        model_name="cuepoint-local-ngram", model_version="1.0", vector=v128_a1, expected_dimensions=128,
    )
    pg_repo.upsert_embedding_vector(
        tenant_id=tenant_a, observation_id=obs_a2, provider="local_tfidf",
        model_name="cuepoint-local-ngram", model_version="1.0", vector=v128_a2, expected_dimensions=128,
    )
    pg_repo.upsert_embedding_vector(
        tenant_id=tenant_b, observation_id=obs_b1, provider="local_tfidf",
        model_name="cuepoint-local-ngram", model_version="1.0", vector=v128_a1, expected_dimensions=128,
    )
    pg_repo.upsert_embedding_vector(
        tenant_id=tenant_a, observation_id=obs_a1, provider="openai",
        model_name="text-embedding-3-small", model_version="1.0", vector=v1536_a1, expected_dimensions=1536,
    )

    # Incompatible dimension is rejected before DB query
    with pytest.raises(EmbeddingSpaceError):
        pg_repo.semantic_search_observations(
            tenant_a, v1536_a1, model_name="cuepoint-local-ngram", model_version="1.0", expected_dimensions=128
        )

    # Cosine similarity ranks obs_a1 first and NEVER leaks tenant_b's obs_b1
    results = pg_repo.semantic_search_observations(
        tenant_a, v128_a1, model_name="cuepoint-local-ngram", model_version="1.0", expected_dimensions=128, limit=5
    )
    assert len(results) == 2
    assert results[0]["id"] == obs_a1
    assert all(r["tenant_id"] == to_pg_uuid(tenant_a) for r in results)
    assert obs_b1 not in {r["id"] for r in results}


def test_postgres_full_phase3_crud_roundtrip_and_isolation(pg_repo: PostgresSignalRepository) -> None:
    import psycopg

    tenant_a = str(uuid.uuid4())
    tenant_b = str(uuid.uuid4())
    with psycopg.connect(TEST_DB_URL, autocommit=True) as conn:
        for tid in (tenant_a, tenant_b):
            conn.execute(
                "INSERT INTO public.organizations (id, name, slug) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (tid, f"Org {tid[:6]}", f"org-{tid[:8]}"),
            )

    saved = pg_repo.save_classification({
        "tenant_id": tenant_a,
        "classification_label": "Staging SPF Friction",
        "industry_category": "Beauty & Skincare",
        "product_category": "Sunscreens & Daily SPF",
        "consumer_problem": "Pilling in humid weather",
        "consumer_need": "Lightweight layering SPF",
        "severity": "high",
        "frequency_count": 3,
        "recurrence_summary": "3 observations",
        "emotional_intensity": "moderate",
        "existing_workaround": "Blotting",
        "unmet_need": "Zero-pill UV filter",
        "customer_segment": "Daily SPF Users",
        "commercial_relevance": 75.0,
        "explanation": "Grounded",
        "confidence_score": 0.7,
        "confidence_label": "medium",
        "model_provider": "deterministic",
        "model_name": "cuepoint-rule-engine",
        "model_version": "3.1",
        "limitations": "Staging test sample",
    })
    assert pg_repo.get_classification(tenant_b, saved["id"]) is None
    reviewed = pg_repo.review_classification(
        tenant_a, saved["id"], reviewer_id="staging-user", action="accepted", notes="verified"
    )
    assert reviewed and reviewed["review_status"] == "accepted"
    assert len(reviewed["review_history"]) == 1
    assert pg_repo.archive_classification(tenant_a, saved["id"]) is True
    assert pg_repo.list_classifications(tenant_a) == []
    assert len(pg_repo.list_classifications(tenant_a, include_archived=True)) == 1


def test_postgres_phase4_validation_lab_roundtrip() -> None:
    import psycopg
    from app.services.repositories.postgres_validation import PostgresValidationRepository

    tenant_a = str(uuid.uuid4())
    tenant_b = str(uuid.uuid4())
    with psycopg.connect(TEST_DB_URL, autocommit=True) as conn:
        for tid in (tenant_a, tenant_b):
            conn.execute(
                "INSERT INTO public.organizations (id, name, slug) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (tid, f"ValOrg {tid[:6]}", f"valorg-{tid[:8]}"),
            )

    val_repo = PostgresValidationRepository(TEST_DB_URL)
    proj = val_repo.create_or_get_project({
        "tenant_id": tenant_a,
        "opportunity_id": f"opp-stg-{tenant_a[:6]}",
        "title": "Staging Validation Opp",
        "consumer_problem": "Staging problem",
        "target_segment": "Staging users",
        "proposed_solution": "Staging concept",
        "created_by": "staging-user",
    })
    assert val_repo.get_project(tenant_b, proj["id"]) is None
    dec = val_repo.record_decision({
        "tenant_id": tenant_a,
        "project_id": proj["id"],
        "previous_status": "UNVALIDATED",
        "new_status": "VALIDATING",
        "actor_id": "staging-user",
        "reason": "Staging live Postgres validation test.",
    })
    assert dec["new_status"] == "VALIDATING"
    assert len(val_repo.list_decisions(tenant_a, proj["id"])) == 1
