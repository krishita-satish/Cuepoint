"""Pydantic v2 domain schemas with strict data provenance & demo integrity checks."""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, model_validator

DataOrigin = Literal["demo_seed", "csv_upload", "api_connector", "rss_feed", "manual_validation"]
VerificationStatus = Literal["demonstration", "unverified_signal", "corroborated", "validated_commercial"]
Sentiment = Literal["very_negative", "negative", "mixed", "neutral", "positive"]
Severity = Literal["low", "moderate", "high", "critical"]
Confidence = Literal["low", "medium", "high"]
TrendStage = Literal[
    "newly_appearing",
    "accelerating",
    "consistent",
    "declining",
    "seasonal",
    "potentially_oversaturated",
]
DemandTier = Literal["attention", "interest", "purchase_intention", "verified_purchase"]
OpportunityStatus = Literal["detected", "under_review", "validating", "validated", "deprioritized"]


class ProvenanceMixin(BaseModel):
    is_demo: bool = True
    data_origin: DataOrigin = "demo_seed"
    verification_status: VerificationStatus = "demonstration"

    @model_validator(mode="after")
    def enforce_demo_honesty(self) -> "ProvenanceMixin":
        """Demo records must NEVER be presented as live verified commercial or corroborated data."""
        if self.is_demo and self.verification_status in ("corroborated", "validated_commercial"):
            raise ValueError(
                "Integrity violation: demonstration records cannot be marked as corroborated or validated_commercial."
            )
        if self.data_origin == "demo_seed" and not self.is_demo:
            raise ValueError("Integrity violation: records with data_origin='demo_seed' must have is_demo=True.")
        return self


class EvidenceReference(ProvenanceMixin):
    id: str
    source_channel: str
    source_label: str
    source_url: str | None = None
    excerpt: str
    geography: str
    observed_at: str
    sentiment: Sentiment
    demand_tier: DemandTier
    is_deduplicated_canonical: bool = True


class ActivityPoint(BaseModel):
    period: str
    independent_observations: int
    raw_mentions: int


class ConsumerProblem(ProvenanceMixin):
    id: str
    slug: str
    title: str
    explanation: str
    industry_slug: str
    industry_name: str
    category_slug: str
    category_name: str
    independent_observation_count: int = Field(ge=0)
    raw_mention_count: int = Field(ge=0)
    source_channels: list[str]
    geographic_context: list[str]
    consumer_segments: list[str]
    first_observed_at: str
    last_observed_at: str
    recent_activity_30d: int = Field(ge=0)
    sentiment: Sentiment
    recurrence: str
    severity: Severity
    confidence: Confidence
    activity_series: list[ActivityPoint]
    supporting_observations: list[EvidenceReference]
    linked_opportunity_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_dedup_counts(self) -> "ConsumerProblem":
        if self.raw_mention_count < self.independent_observation_count:
            raise ValueError("raw_mention_count cannot be smaller than independent_observation_count.")
        return self


class OpportunityScoreDimensions(BaseModel):
    problem_recurrence: float = Field(ge=0, le=100)
    evidence_quality: float = Field(ge=0, le=100)
    demand_momentum: float = Field(ge=0, le=100)
    competitive_whitespace: float = Field(ge=0, le=100)
    commercial_relevance: float = Field(ge=0, le=100)
    feasibility: float = Field(ge=0, le=100)
    data_coverage: float = Field(ge=0, le=100)


class OpportunityScoreResult(BaseModel):
    dimensions: OpportunityScoreDimensions
    weights: dict[str, float]
    total_score: float = Field(ge=0, le=100)
    dimension_rationales: dict[str, str] = Field(default_factory=dict)


class ProductOpportunity(ProvenanceMixin):
    id: str
    slug: str
    title: str
    industry_slug: str
    industry_name: str
    category_slug: str
    category_name: str
    primary_problem_id: str
    consumer_problem_solved: str
    target_customer: str
    evidence_of_demand: str
    supporting_complaints: list[EvidenceReference]
    existing_competing_solutions: str
    identified_market_gap: str
    proposed_product_concept: str
    potential_differentiators: list[str]
    possible_price_positioning: str
    commercial_risks: list[str]
    recommended_validation_experiment: str
    explicit_assumptions: list[str]
    source_references: list[str]
    geography: str
    consumer_segment: str
    status: OpportunityStatus
    score: OpportunityScoreResult


class TrendSignal(ProvenanceMixin):
    id: str
    title: str
    summary: str
    industry_slug: str
    industry_name: str
    category_name: str
    signal_category: str
    stage: TrendStage
    highest_evidence_tier: DemandTier
    geography: str
    momentum_pct: float
    confidence: Confidence
    historical_series: list[dict[str, str | int]]


class CompetitorProfile(ProvenanceMixin):
    id: str
    name: str
    industry_slug: str
    industry_name: str
    category_name: str
    target_geography: str
    price_positioning: str
    common_features: list[str]
    repeated_negative_feedback: list[str]
    product_limitations: list[str]
    missing_features: list[str]
    differentiation_opportunities: list[str]
    source_references: list[EvidenceReference]


class ProvenanceStatus(BaseModel):
    mode: Literal["demo", "live"]
    is_demo_active: bool
    banner_label: str
    disclaimer: str
    configured_connectors: list[str]
