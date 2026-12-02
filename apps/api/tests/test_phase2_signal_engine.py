"""Comprehensive Phase 2 Signal Intelligence Engine test suite.

Covers: CSV parsing, column auto/manual mapping, row validation & error reporting,
exact + near-duplicate detection & review, normalization, SSRF-protected RSS/Atom parsing,
mocked Reddit & YouTube connectors, honest NOT_CONFIGURED Trends adapter,
API authentication, tenant isolation, embeddings metadata, clustering & traceable membership,
job retries, and Phase 2 SQL migration RLS verification.
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import SSRFError, validate_external_url
from app.main import app
from app.services.connectors.reddit import RedditConnector
from app.services.connectors.registry import run_connector_sync
from app.services.connectors.rss import RssFeedConnector, parse_feed_xml
from app.services.connectors.trends import GoogleTrendsAdapter
from app.services.connectors.youtube import YouTubeConnector
from app.services.normalization import (
    canonicalize_url,
    detect_language,
    lexical_similarity,
    normalize_content,
    standardize_timestamp,
)
from app.services.storage import SignalStore, get_signal_store


@pytest.fixture()
def isolated_client(tmp_path: Path):
    """Provide a FastAPI TestClient backed by a fresh per-test SQLite database."""
    db_file = tmp_path / "cuepoint_test.db"
    store = SignalStore(db_path=db_file)
    app.dependency_overrides[get_signal_store] = lambda: store
    try:
        yield TestClient(app), store
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# 1. Normalization & URL Canonicalization
# ---------------------------------------------------------------------------
def test_normalization_unicode_html_url_timestamp_language() -> None:
    raw = "  <p>My moisturizer &amp; SPF feels <b>greasy</b>   in   humidity!</p>  "
    assert normalize_content(raw) == "My moisturizer & SPF feels greasy in humidity!"

    clean_url = canonicalize_url(
        "HTTPS://Example.COM:443/products/spf/?utm_source=ig&b=2&a=1&fbclid=xyz#reviews"
    )
    assert clean_url == "https://example.com/products/spf?a=1&b=2"

    iso_ts, err = standardize_timestamp("2026-11-24")
    assert err is None and iso_ts is not None and iso_ts.startswith("2026-11-24T00:00:00")

    rss_ts, rss_err = standardize_timestamp("Tue, 24 Nov 2026 10:30:00 GMT")
    assert rss_err is None and rss_ts is not None and "2026-11-24T10:30:00" in rss_ts

    bad_ts, bad_err = standardize_timestamp("not-a-date")
    assert bad_ts is None and bad_err is not None

    assert detect_language("The moisturizer feels very greasy after applying sunscreen") == "en"
    assert detect_language("यह क्रीम बहुत चिपचिपी लगती है") == "hi"
    assert lexical_similarity("My cream feels greasy after an hour", "My cream feels greasy after one hour") > 0.75


# ---------------------------------------------------------------------------
# 2. CSV Parsing, Mapping, Validation, Deduplication & Persistence
# ---------------------------------------------------------------------------
def test_csv_preview_validation_import_dedup_and_history(isolated_client) -> None:
    client, _store = isolated_client
    csv_body = (
        "review_text,source_platform,review_date,url,brand,category,rating,geography\n"
        '"My moisturizer makes my skin feel greasy and leaves a sticky layer in humidity.",Reddit,2026-11-20,https://example.com/r/1?utm_source=share,BrandA,Barrier Moisturizers,2,India\n'
        '"My moisturizer makes my skin feel greasy and leaves a sticky layer in humidity.",Reddit,2026-11-20,https://example.com/r/1,BrandA,Barrier Moisturizers,2,India\n'
        '"My moisturizer makes my skin feel greasy and leaves a sticky layer in humid weather.",Survey,2026-11-21,https://example.com/r/2,BrandA,Barrier Moisturizers,2,India\n'
        '"Heavyweight 240 GSM tee collar rippled badly after three cold washes.",Reviews,2026-11-22,https://example.com/r/3,BrandB,Heavyweight Tees,1,United States\n'
        '"",Reviews,2026-11-22,https://example.com/r/4,BrandB,Heavyweight Tees,1,India\n'
        '"Bad timestamp row here",Reviews,not-a-valid-date,https://example.com/r/5,BrandB,Heavyweight Tees,3,India\n'
        '"Bad rating row here",Reviews,2026-11-22,https://example.com/r/6,BrandB,Heavyweight Tees,99,India\n'
    ).encode("utf-8")

    headers = {"X-Tenant-Id": "org-alpha", "X-User-Id": "analyst-1"}

    # Step A: Preview
    prev = client.post(
        "/api/v1/ingest/csv/preview",
        headers=headers,
        files={"file": ("feedback.csv", csv_body, "text/csv")},
    )
    assert prev.status_code == 200, prev.text
    p_data = prev.json()
    assert p_data["detected_mapping"]["content"] == "review_text"
    assert p_data["detected_mapping"]["brand"] == "brand"
    assert p_data["valid_row_count"] == 3
    assert p_data["exact_duplicate_count"] == 1
    assert p_data["invalid_row_count"] == 3
    error_codes = {e["error_code"] for e in p_data["errors"]}
    assert error_codes == {"missing_content", "invalid_timestamp", "invalid_rating"}

    # Step B: Import with manual mapping override
    imp = client.post(
        "/api/v1/ingest/csv/import",
        headers=headers,
        files={"file": ("feedback.csv", csv_body, "text/csv")},
        data={
            "column_mapping": json.dumps({"content": "review_text", "category": "category"}),
            "near_duplicate_threshold": "0.75",
        },
    )
    assert imp.status_code == 200, imp.text
    summary = imp.json()
    assert summary["imported_count"] == 3
    assert summary["exact_duplicate_count"] == 1
    assert summary["rejected_count"] == 3
    assert summary["near_duplicate_candidates"] >= 1
    assert summary["status"] == "completed_with_errors"

    # Step C: Verify import history & Evidence Explorer
    ds_res = client.get("/api/v1/datasets", headers=headers)
    assert ds_res.status_code == 200
    assert len(ds_res.json()) == 1
    assert ds_res.json()[0]["filename"] == "feedback.csv"

    obs_res = client.get("/api/v1/observations", headers=headers, params={"brand": "BrandA"})
    assert obs_res.status_code == 200
    obs_list = obs_res.json()
    assert len(obs_list) == 2
    assert all(o["record_status"] == "IMPORTED" for o in obs_list)
    assert all(o["is_demo"] is False for o in obs_list)
    assert obs_list[0]["canonical_url"] in ("https://example.com/r/1", "https://example.com/r/2")

    # Step D: Near-duplicate candidate review workflow
    dups_res = client.get("/api/v1/duplicates", headers=headers)
    assert dups_res.status_code == 200
    dups = dups_res.json()
    assert len(dups) >= 1
    dup_id = dups[0]["id"]
    rev_res = client.patch(
        f"/api/v1/duplicates/{dup_id}",
        headers=headers,
        json={"review_status": "distinct_experience"},
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["review_status"] == "distinct_experience"


# ---------------------------------------------------------------------------
# 3. Tenant Isolation & API Authentication
# ---------------------------------------------------------------------------
def test_tenant_isolation_and_bearer_auth(isolated_client, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _store = isolated_client
    csv_a = b"feedback_text,brand\n\"Tenant A confidential skincare return comment\",BrandSecretA\n"
    res = client.post(
        "/api/v1/ingest/csv/import",
        headers={"X-Tenant-Id": "tenant-a"},
        files={"file": ("a.csv", csv_a, "text/csv")},
    )
    assert res.status_code == 200

    # Tenant B MUST see zero observations and zero datasets from Tenant A
    obs_b = client.get("/api/v1/observations", headers={"X-Tenant-Id": "tenant-b"})
    assert obs_b.status_code == 200
    assert obs_b.json() == []
    assert client.get("/api/v1/datasets", headers={"X-Tenant-Id": "tenant-b"}).json() == []

    # When API_AUTH_TOKEN is configured, missing/wrong Bearer token returns 401
    monkeypatch.setenv("API_AUTH_TOKEN", "super-secret-test-token")
    get_settings.cache_clear()
    try:
        unauth = client.get("/api/v1/observations", headers={"X-Tenant-Id": "tenant-a"})
        assert unauth.status_code == 401
        authed = client.get(
            "/api/v1/observations",
            headers={"X-Tenant-Id": "tenant-a", "Authorization": "Bearer super-secret-test-token"},
        )
        assert authed.status_code == 200
        assert len(authed.json()) == 1
    finally:
        monkeypatch.delenv("API_AUTH_TOKEN", raising=False)
        get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 4. SSRF Protection & RSS/Atom Connector
# ---------------------------------------------------------------------------
def test_ssrf_blocks_private_and_localhost_targets() -> None:
    for blocked in [
        "http://127.0.0.1/feed.xml",
        "http://localhost:8000/internal",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.12/rss",
        "file:///etc/passwd",
        "http://metadata.google.internal/computeMetadata/v1/",
    ]:
        with pytest.raises(SSRFError):
            validate_external_url(blocked, resolve_dns=False)


def test_rss_parsing_and_connector_sync_with_mocked_transport(isolated_client) -> None:
    _client, store = isolated_client
    sample_rss = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Apparel Engineering Feed</title>
        <item>
          <title>Heavyweight Cotton Collar Durability Report</title>
          <description>Tests show 320 GSM elastane neck ribs resist warping after 20 washes.</description>
          <link>https://editorial.example.com/collar-report?utm_medium=rss</link>
          <guid>post-101</guid>
          <pubDate>Tue, 24 Nov 2026 09:00:00 GMT</pubDate>
        </item>
      </channel>
    </rss>"""

    parsed = parse_feed_xml(sample_rss, "https://editorial.example.com/rss.xml")
    assert len(parsed) == 1
    assert "Collar Durability Report" in parsed[0].content

    # Reject XML XXE/DOCTYPE payloads
    with pytest.raises(ValueError):
        parse_feed_xml("<!DOCTYPE foo [<!ENTITY xxe SYSTEM 'file:///etc/passwd'>]><rss/>", "https://example.com/rss")

    # Mocked HTTP transport test including redirect check
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == "https://editorial.example.com/redirect-private":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/secret"})
        return httpx.Response(200, text=sample_rss)

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    rss_conn = RssFeedConnector(http_client=mock_client, resolve_dns=False)

    # Redirect to localhost MUST be blocked
    bad_test = rss_conn.test_connection(feed_url="https://editorial.example.com/redirect-private")
    assert bad_test.ok is False
    assert "blocked" in bad_test.message.lower()

    # Valid sync persists OBSERVED record and deduplicates on re-sync
    sync1 = run_connector_sync(
        store=store,
        tenant_id="org-rss",
        connector_type="rss_feed",
        params={"feed_url": "https://editorial.example.com/rss.xml", "product_category": "Heavyweight Tees"},
        connector_override=rss_conn,
    )
    assert sync1["imported_count"] == 1
    obs = store.list_observations("org-rss")
    assert obs[0]["record_status"] == "OBSERVED"
    assert obs[0]["canonical_url"] == "https://editorial.example.com/collar-report"

    sync2 = run_connector_sync(
        store=store,
        tenant_id="org-rss",
        connector_type="rss_feed",
        params={"feed_url": "https://editorial.example.com/rss.xml"},
        connector_override=rss_conn,
    )
    assert sync2["imported_count"] == 0
    assert sync2["duplicate_count"] == 1


# ---------------------------------------------------------------------------
# 5. Reddit, YouTube (Mocked) & Honest NOT_CONFIGURED Trends Connector
# ---------------------------------------------------------------------------
def test_connectors_not_configured_without_credentials_and_work_when_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    trends = GoogleTrendsAdapter()
    assert trends.is_configured() is False
    t_res = trends.test_connection()
    assert t_res.status == "NOT_CONFIGURED" and t_res.ok is False

    # Unconfigured Reddit & YouTube must report NOT_CONFIGURED honestly
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.delenv("REDDIT_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    get_settings.cache_clear()
    assert RedditConnector().test_connection().status == "NOT_CONFIGURED"
    assert YouTubeConnector().test_connection().status == "NOT_CONFIGURED"

    # Mocked Reddit OAuth + Fetch
    monkeypatch.setenv("REDDIT_CLIENT_ID", "test-id")
    monkeypatch.setenv("REDDIT_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("YOUTUBE_API_KEY", "test-yt-key")
    get_settings.cache_clear()

    def reddit_handler(req: httpx.Request) -> httpx.Response:
        if "access_token" in str(req.url):
            return httpx.Response(200, json={"access_token": "tok-123"})
        return httpx.Response(
            200,
            headers={"x-ratelimit-remaining": "58"},
            json={
                "data": {
                    "after": "t3_next",
                    "children": [
                        {
                            "data": {
                                "id": "abc1",
                                "title": "Sunscreen pills over serum",
                                "selftext": "Stings my eyes in humid weather",
                                "author": "skin_user",
                                "created_utc": 1764000000,
                                "permalink": "/r/SkincareAddiction/comments/abc1/test/",
                                "score": 42,
                                "num_comments": 12,
                            }
                        }
                    ],
                }
            },
        )

    r_conn = RedditConnector(http_client=httpx.Client(transport=httpx.MockTransport(reddit_handler)))
    assert r_conn.test_connection().status == "CONNECTED"
    r_fetch = r_conn.fetch(subreddit="SkincareAddiction", query="sunscreen")
    assert len(r_fetch.items) == 1
    assert r_fetch.next_cursor == "t3_next"
    assert r_fetch.rate_limit_remaining == 58
    assert r_fetch.items[0].author_reference and r_fetch.items[0].author_reference.startswith("reddit:")

    # Mocked YouTube Search + Disabled Comments Graceful Handling
    def yt_handler(req: httpx.Request) -> httpx.Response:
        if "commentThreads" in str(req.url):
            return httpx.Response(403, json={"error": {"message": "commentsDisabled"}})
        if "videoCategories" in str(req.url):
            return httpx.Response(200, json={"items": []})
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": {"videoId": "vid99"},
                        "snippet": {
                            "title": "SPF 50 Sweat Test",
                            "description": "No white cast fluid sunscreen comparison",
                            "channelTitle": "DermLab",
                            "channelId": "ch1",
                            "publishedAt": "2026-11-20T12:00:00Z",
                        },
                    }
                ]
            },
        )

    y_conn = YouTubeConnector(http_client=httpx.Client(transport=httpx.MockTransport(yt_handler)))
    assert y_conn.test_connection().status == "CONNECTED"
    y_fetch = y_conn.fetch(query="spf sweat test")
    assert len(y_fetch.items) == 1
    assert y_fetch.quota_units_used == 101
    assert any("disabled" in w.lower() for w in y_fetch.warnings)

    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.delenv("REDDIT_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    get_settings.cache_clear()


# ---------------------------------------------------------------------------
# 6. Embeddings, Traceable Clustering & Job Retries
# ---------------------------------------------------------------------------
def test_embedding_metadata_clustering_and_job_retry(isolated_client) -> None:
    client, store = isolated_client
    headers = {"X-Tenant-Id": "org-cluster"}
    csv_data = (
        "feedback_text,source_platform,category,published_at\n"
        '"My moisturizer makes my skin feel greasy and heavy in humid summer weather",Reddit,Barrier Moisturizers,2026-11-10\n'
        '"This ceramide cream leaves a greasy heavy sticky layer on my skin in humid weather",Reviews,Barrier Moisturizers,2026-11-15\n'
        '"Too greasy and heavy moisturizer cream causes sticky skin feeling in humidity",Survey,Barrier Moisturizers,2026-11-18\n'
        '"Heavyweight cotton tee collar warped and shrank vertically after four cold washes",Reddit,Heavyweight Tees,2026-11-12\n'
        '"Heavyweight 240 GSM tee neck collar warped and shrank after three cold washes",Reviews,Heavyweight Tees,2026-11-19\n'
    ).encode("utf-8")

    imp = client.post(
        "/api/v1/ingest/csv/import",
        headers=headers,
        files={"file": ("cluster_input.csv", csv_data, "text/csv")},
        data={"near_duplicate_threshold": "0.95"},
    )
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 5

    # Run embeddings (incremental)
    emb1 = client.post("/api/v1/pipeline/embed", headers=headers)
    assert emb1.status_code == 200
    assert emb1.json()["newly_embedded"] == 5
    assert emb1.json()["model_name"] == "cuepoint-local-ngram-v1"

    emb2 = client.post("/api/v1/pipeline/embed", headers=headers)
    assert emb2.status_code == 200
    assert emb2.json()["newly_embedded"] == 0
    assert emb2.json()["already_embedded"] == 5

    # Run clustering
    clu_run = client.post(
        "/api/v1/pipeline/cluster",
        headers=headers,
        json={"similarity_threshold": 0.25, "min_cluster_size": 2},
    )
    assert clu_run.status_code == 200
    assert clu_run.json()["clusters_created"] >= 2

    clusters = client.get("/api/v1/clusters", headers=headers).json()
    assert len(clusters) >= 2
    first_cluster = clusters[0]
    assert first_cluster["is_generated_summary"] is True
    assert first_cluster["distinct_source_count"] >= 2
    assert len(first_cluster["representative_observations"]) >= 2

    # Inspect full cluster membership
    detail = client.get(f"/api/v1/clusters/{first_cluster['id']}", headers=headers).json()
    assert len(detail["members"]) == first_cluster["observation_count"]

    # Operations Center & Job Retry
    failed_job = store.create_job(
        tenant_id="org-cluster",
        job_type="connector_sync",
        source_type="rss_feed",
        status="failed",
    )
    retry_res = client.post(f"/api/v1/jobs/{failed_job['id']}/retry", headers=headers)
    assert retry_res.status_code == 200
    assert retry_res.json()["retry_count"] == 1
    assert retry_res.json()["status"] == "queued"

    ops = client.get("/api/v1/operations/overview", headers=headers)
    assert ops.status_code == 200
    assert ops.json()["metrics"]["total_observations"] == 5
    assert ops.json()["metrics"]["active_clusters"] >= 2


def test_phase2_migration_has_rls_and_canonical_tables() -> None:
    sql_path = Path(__file__).resolve().parents[3] / "supabase" / "migrations" / "0004_phase2_signal_engine.sql"
    sql = sql_path.read_text(encoding="utf-8")
    for tbl in [
        "observations",
        "observation_duplicates",
        "observation_embeddings",
        "cluster_memberships",
        "ingestion_jobs",
        "ingestion_job_errors",
    ]:
        assert f"CREATE TABLE IF NOT EXISTS public.{tbl}" in sql
        assert f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;" in sql
