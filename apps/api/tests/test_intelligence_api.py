"""Backend test suite verifying scoring transparency, demo-honesty invariants, deduplication, and API endpoints."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.schemas.intelligence import EvidenceReference, OpportunityScoreDimensions
from app.services.deduplication import deduplicate_observations
from app.services.demo_repository import DEMO_COMPETITORS, DEMO_OPPORTUNITIES, DEMO_PROBLEMS, DEMO_TRENDS
from app.services.scoring import DEFAULT_WEIGHTS, compute_opportunity_score

client = TestClient(app)


def test_health_endpoint_reports_demo_mode_without_credentials() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["data_mode"] == "demo"
    assert body["supabase_configured"] is False


def test_demo_records_cannot_masquerade_as_live_verified_data() -> None:
    """Critical product quality rule: demo data must NEVER be presented as corroborated or validated_commercial."""
    with pytest.raises(ValidationError):
        EvidenceReference(
            id="bad-ev",
            source_channel="Reddit API",
            source_label="Sample",
            excerpt="Fake verified claim",
            geography="India",
            observed_at="2026-11-01",
            sentiment="negative",
            demand_tier="interest",
            is_demo=True,
            data_origin="demo_seed",
            verification_status="corroborated",
        )

    with pytest.raises(ValidationError):
        EvidenceReference(
            id="bad-ev-2",
            source_channel="Reddit API",
            source_label="Sample",
            excerpt="Demo origin without demo flag",
            geography="India",
            observed_at="2026-11-01",
            sentiment="negative",
            demand_tier="interest",
            is_demo=False,
            data_origin="demo_seed",
            verification_status="demonstration",
        )


def test_all_seeded_demo_entities_are_strictly_labeled_demo() -> None:
    for problem in DEMO_PROBLEMS:
        assert problem.is_demo is True
        assert problem.verification_status == "demonstration"
        assert problem.raw_mention_count >= problem.independent_observation_count
        for obs in problem.supporting_observations:
            assert obs.is_demo is True
            assert obs.verification_status == "demonstration"

    for opp in DEMO_OPPORTUNITIES:
        assert opp.is_demo is True
        assert opp.verification_status == "demonstration"
        assert len(opp.explicit_assumptions) >= 1

    for trend in DEMO_TRENDS:
        assert trend.is_demo is True
        assert trend.verification_status == "demonstration"

    for comp in DEMO_COMPETITORS:
        assert comp.is_demo is True
        assert comp.verification_status == "demonstration"


def test_opportunity_scoring_transparency_and_math() -> None:
    dims = OpportunityScoreDimensions(
        problem_recurrence=80,
        evidence_quality=90,
        demand_momentum=70,
        competitive_whitespace=85,
        commercial_relevance=75,
        feasibility=60,
        data_coverage=50,
    )
    result = compute_opportunity_score(dims)
    expected = round(
        80 * DEFAULT_WEIGHTS["problem_recurrence"]
        + 90 * DEFAULT_WEIGHTS["evidence_quality"]
        + 70 * DEFAULT_WEIGHTS["demand_momentum"]
        + 85 * DEFAULT_WEIGHTS["competitive_whitespace"]
        + 75 * DEFAULT_WEIGHTS["commercial_relevance"]
        + 60 * DEFAULT_WEIGHTS["feasibility"]
        + 50 * DEFAULT_WEIGHTS["data_coverage"],
        1,
    )
    assert result.total_score == expected
    assert abs(sum(result.weights.values()) - 1.0) < 0.001


def test_deduplication_filters_exact_and_near_duplicates() -> None:
    samples = [
        "My moisturizer makes my skin feel greasy after an hour!",
        "my moisturizer makes my skin feel greasy after an hour",
        "My moisturizer makes my skin feel greasy after an hour.",
        "This sunscreen stings my eyes when I sweat in humid weather.",
    ]
    res = deduplicate_observations(samples)
    assert res.raw_count == 4
    assert res.independent_count == 2
    assert res.duplicates_removed == 2


def test_problems_and_opportunities_endpoints_and_filtering() -> None:
    res = client.get("/api/v1/problems", params={"industry": "beauty-skincare"})
    assert res.status_code == 200
    items = res.json()
    assert len(items) >= 2
    assert all(p["industry_slug"] == "beauty-skincare" for p in items)
    assert all(p["is_demo"] is True for p in items)

    opp_res = client.get("/api/v1/opportunities", params={"industry": "fashion-streetwear"})
    assert opp_res.status_code == 200
    opps = opp_res.json()
    assert len(opps) >= 2
    scores = [o["score"]["total_score"] for o in opps]
    assert scores == sorted(scores, reverse=True)


def test_dashboard_endpoint_exposes_provenance_and_dedup_metrics() -> None:
    res = client.get("/api/v1/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["provenance"]["is_demo_active"] is True
    assert data["summary"]["is_demo"] is True
    assert data["summary"]["duplicates_filtered"] > 0


def test_score_api_endpoint_validates_bounds() -> None:
    res = client.post(
        "/api/v1/opportunities/score",
        json={
            "dimensions": {
                "problem_recurrence": 90,
                "evidence_quality": 80,
                "demand_momentum": 85,
                "competitive_whitespace": 75,
                "commercial_relevance": 80,
                "feasibility": 70,
                "data_coverage": 65,
            }
        },
    )
    assert res.status_code == 200
    assert 0 <= res.json()["total_score"] <= 100

    bad = client.post(
        "/api/v1/opportunities/score",
        json={
            "dimensions": {
                "problem_recurrence": 140,
                "evidence_quality": 80,
                "demand_momentum": 85,
                "competitive_whitespace": 75,
                "commercial_relevance": 80,
                "feasibility": 70,
                "data_coverage": 65,
            }
        },
    )
    assert bad.status_code == 422
