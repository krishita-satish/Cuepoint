"""Connector Registry & Sync Orchestration."""
from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.core.security import redact_secrets
from app.schemas.signals import ConnectorDescriptor, ConnectorTestResult, SourceType
from app.services.connectors.base import BaseConnector
from app.services.connectors.reddit import RedditConnector
from app.services.connectors.rss import RssFeedConnector
from app.services.connectors.trends import GoogleTrendsAdapter
from app.services.connectors.youtube import YouTubeConnector
from app.services.normalization import (
    canonicalize_url,
    compute_content_hash,
    detect_language,
    lexical_similarity,
    normalize_content,
)
from app.services.storage import SignalStore, utc_now_iso


def get_connector_registry() -> dict[str, BaseConnector]:
    return {
        "rss_feed": RssFeedConnector(),
        "reddit_api": RedditConnector(),
        "youtube_api": YouTubeConnector(),
        "google_trends": GoogleTrendsAdapter(),
    }


def list_connector_descriptors(store: SignalStore, tenant_id: str) -> list[ConnectorDescriptor]:
    registry = get_connector_registry()
    states = store.get_connector_states(tenant_id)
    return [connector.describe(states.get(key)) for key, connector in registry.items()]


def run_connector_test(
    store: SignalStore,
    tenant_id: str,
    connector_type: SourceType,
    params: dict[str, Any] | None = None,
) -> ConnectorTestResult:
    registry = get_connector_registry()
    if connector_type not in registry:
        raise KeyError(f"Unknown connector '{connector_type}'.")
    connector = registry[connector_type]
    result = connector.test_connection(**(params or {}))
    store.upsert_connector_state(
        tenant_id=tenant_id,
        connector_type=connector_type,
        status=result.status,
        last_tested_at=result.checked_at,
        last_error=None if result.ok else redact_secrets(result.message),
        quota_info=result.details if "quota_units_used" in result.details else None,
    )
    return result


def run_connector_sync(
    *,
    store: SignalStore,
    tenant_id: str,
    connector_type: SourceType,
    params: dict[str, Any] | None = None,
    connector_override: BaseConnector | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    registry = get_connector_registry()
    if connector_override is None and connector_type not in registry:
        raise KeyError(f"Unknown connector '{connector_type}'.")
    connector = connector_override or registry[connector_type]
    settings = get_settings()
    now = utc_now_iso()

    job = store.create_job(
        tenant_id=tenant_id,
        job_type="connector_sync",
        source_type=connector_type,
        status="running",
        idempotency_key=idempotency_key,
        metadata={"params": {k: v for k, v in (params or {}).items() if "key" not in k.lower() and "secret" not in k.lower()}},
    )

    try:
        fetch_result = connector.fetch(**(params or {}))
    except Exception as exc:
        safe_err = redact_secrets(str(exc))
        status_label = "NOT_CONFIGURED" if "NOT CONFIGURED" in safe_err else ("RATE_LIMITED" if "429" in safe_err else "ERROR")
        store.upsert_connector_state(
            tenant_id=tenant_id,
            connector_type=connector_type,
            status=status_label,
            last_attempted_at=now,
            last_error=safe_err,
        )
        store.finish_job(
            tenant_id=tenant_id,
            job_id=job["id"],
            status="failed",
            error_message=safe_err,
        )
        raise

    existing_hashes = store.get_existing_hashes(tenant_id)
    existing_obs = store.list_observations(tenant_id, limit=250)
    recent_pool = [(o["id"], o["normalized_content"]) for o in existing_obs]

    imported = 0
    exact_dups = 0
    near_dups = 0

    for item in fetch_result.items:
        norm = normalize_content(item.content)
        if len(norm) < 3:
            continue
        c_hash = compute_content_hash(norm)
        if c_hash in existing_hashes:
            exact_dups += 1
            continue

        obs = store.insert_observation(
            {
                "tenant_id": tenant_id,
                "source_type": item.source_type,
                "source_name": item.source_name,
                "source_record_id": item.source_record_id,
                "original_url": item.original_url,
                "canonical_url": canonicalize_url(item.original_url),
                "content": item.content,
                "normalized_content": norm,
                "content_hash": c_hash,
                "language": detect_language(norm),
                "author_reference": item.author_reference,
                "published_at": item.published_at,
                "collected_at": now,
                "product_category": item.product_category,
                "brand_reference": item.brand_reference,
                "geography": item.geography,
                "metadata": item.metadata,
                "provenance": {
                    "origin": "connector_sync",
                    "connector_type": connector_type,
                    "job_id": job["id"],
                    "collected_at": now,
                },
                "record_status": "OBSERVED",
                "ingestion_status": "normalized",
                "is_demo": False,
            }
        )
        existing_hashes[c_hash] = obs["id"]
        imported += 1

        for existing_id, existing_text in recent_pool:
            sim = lexical_similarity(norm, existing_text)
            if sim >= settings.near_duplicate_threshold:
                store.record_duplicate_candidate(
                    tenant_id=tenant_id,
                    source_observation_id=existing_id,
                    candidate_observation_id=obs["id"],
                    match_type="near_lexical",
                    similarity_score=sim,
                    threshold_used=settings.near_duplicate_threshold,
                )
                near_dups += 1
                break
        recent_pool.append((obs["id"], norm))

    store.upsert_connector_state(
        tenant_id=tenant_id,
        connector_type=connector_type,
        status="CONNECTED",
        last_synced_at=now,
        last_attempted_at=now,
        last_error=None,
        quota_info={"last_quota_units": fetch_result.quota_units_used, "rate_limit_remaining": fetch_result.rate_limit_remaining},
    )
    store.finish_job(
        tenant_id=tenant_id,
        job_id=job["id"],
        status="completed",
        retrieved_count=len(fetch_result.items),
        imported_count=imported,
        duplicate_count=exact_dups,
    )

    return {
        "job_id": job["id"],
        "connector_type": connector_type,
        "status": "completed",
        "retrieved_count": len(fetch_result.items),
        "imported_count": imported,
        "duplicate_count": exact_dups,
        "near_duplicate_candidates": near_dups,
        "next_cursor": fetch_result.next_cursor,
        "warnings": fetch_result.warnings,
    }
