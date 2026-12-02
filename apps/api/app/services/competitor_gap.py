"""Competitor Intelligence & Explainable Market-Gap Engine (Section 7)."""
from __future__ import annotations

import csv
import io
import re
from typing import Any, Literal

from app.services.csv_ingestion import decode_csv_bytes
from app.services.normalization import canonicalize_url
from app.services.repositories.base import Phase3Repository

MarketGapLabel = Literal[
    "POTENTIAL_GAP",
    "PARTIALLY_ADDRESSED",
    "APPARENTLY_ADDRESSED",
    "INSUFFICIENT_COMPETITOR_EVIDENCE",
]

GAP_WEIGHTS: dict[str, float] = {
    "consumer_pain_strength": 0.20,
    "evidence_quality": 0.16,
    "recurrence": 0.14,
    "unmet_need": 0.18,
    "competitor_coverage_gap": 0.14,
    "differentiation_potential": 0.10,
    "commercial_relevance": 0.08,
}

_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "under",
    "without", "more", "most", "across", "around", "about", "products", "product",
    "consumers", "consumer", "report", "struggle", "needs", "need", "available",
}


def _extract_meaningful_terms(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{4,}", (text or "").lower()) if t not in _STOP}


def import_competitors_csv(
    *,
    repo: Phase3Repository,
    tenant_id: str,
    user_id: str,
    filename: str,
    raw_bytes: bytes,
) -> dict[str, Any]:
    """Import structured competitor products from a customer-provided CSV."""
    text, encoding = decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Competitor CSV has no header row.")

    imported: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for row_num, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
        brand = row.get("brand_name") or row.get("brand") or ""
        product = row.get("product_name") or row.get("product") or ""
        category = row.get("product_category") or row.get("category") or ""
        desc = row.get("product_description") or row.get("description") or ""
        if not brand or not product or not category:
            errors.append(
                {
                    "row_number": row_num,
                    "error": "Missing required column(s): brand_name, product_name, and product_category are required.",
                }
            )
            continue

        raw_features = row.get("claimed_features") or row.get("features") or ""
        features = [f.strip() for f in re.split(r"[;|]", raw_features) if f.strip()]
        raw_url = row.get("source_url") or row.get("url") or None
        clean_url = canonicalize_url(raw_url) if raw_url else None

        saved = repo.create_competitor_offering(
            {
                "tenant_id": tenant_id,
                "brand_name": brand,
                "product_name": product,
                "product_category": category,
                "product_description": desc or f"{brand} {product}",
                "target_segment": row.get("target_segment") or row.get("segment") or None,
                "claimed_features": features,
                "price_info": row.get("price_info") or row.get("price") or None,
                "geography": row.get("geography") or "Global",
                "source_url": clean_url or raw_url,
                "provenance": {
                    "origin": "competitor_csv_import",
                    "filename": filename,
                    "encoding": encoding,
                    "row_number": row_num,
                    "imported_by": user_id,
                },
            }
        )
        imported.append(saved)

    return {
        "filename": filename,
        "imported_count": len(imported),
        "rejected_count": len(errors),
        "errors": errors,
        "items": imported,
    }


def assess_market_gap_for_problem(
    *,
    problem: dict[str, Any],
    competitors: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare a classified consumer problem against tracked competitor offerings honestly."""
    cat_lower = (problem.get("product_category") or "").lower()
    prob_id = problem["id"]

    # Match competitors explicitly linked OR in the same product category
    relevant_comps = [
        c
        for c in competitors
        if prob_id in (c.get("linked_problem_ids") or [])
        or (cat_lower and (cat_lower in c["product_category"].lower() or c["product_category"].lower() in cat_lower))
    ]

    need_terms = _extract_meaningful_terms(
        f"{problem.get('consumer_need', '')} {problem.get('unmet_need', '')}"
    )

    sev_map = {"critical": 92.0, "high": 78.0, "moderate": 60.0, "low": 40.0}
    pain_strength = sev_map.get(problem.get("severity", "moderate"), 60.0)
    evidence_quality = round(float(problem.get("confidence_score", 0.5)) * 100.0, 1)
    recurrence = round(min(100.0, 25.0 + int(problem.get("frequency_count", 1)) * 12.0), 1)
    commercial_rel = round(float(problem.get("commercial_relevance", 55.0)), 1)

    if not relevant_comps:
        # CRITICAL HONESTY RULE: Never claim a market is uncontested just because no competitors are tracked!
        dim_scores = {
            "consumer_pain_strength": pain_strength,
            "evidence_quality": evidence_quality,
            "recurrence": recurrence,
            "unmet_need": 50.0,
            "competitor_coverage_gap": 0.0,
            "differentiation_potential": 35.0,
            "commercial_relevance": commercial_rel,
        }
        composite = round(sum(dim_scores[k] * GAP_WEIGHTS[k] for k in GAP_WEIGHTS), 1)
        return {
            "problem_classification_id": prob_id,
            "gap_label": "INSUFFICIENT_COMPETITOR_EVIDENCE",
            "composite_gap_score": composite,
            "dimension_scores": dim_scores,
            "dimension_weights": GAP_WEIGHTS,
            "adequately_served_needs": [],
            "partially_served_needs": [],
            "underserved_needs": [problem["unmet_need"]],
            "underserved_segments": [problem["customer_segment"]],
            "compared_competitor_ids": [],
            "supporting_observation_ids": problem.get("supporting_observation_ids", []),
            "explanation": (
                f"No tracked competitor offerings exist in category '{problem['product_category']}'. "
                "Cuepoint will NOT claim this market is uncontested without competitor evidence."
            ),
            "limitations": (
                "Add or import at least 2–3 competing products in this category to assess actual "
                "competitive coverage and differentiation whitespace."
            ),
            "confidence_label": "low",
        }

    # Compare need terms against competitor claimed features & descriptions
    comp_feature_text = " ".join(
        f"{c.get('product_description', '')} {' '.join(c.get('claimed_features', []))}"
        for c in relevant_comps
    ).lower()
    comp_terms = _extract_meaningful_terms(comp_feature_text)
    overlap = need_terms & comp_terms
    coverage_ratio = (len(overlap) / len(need_terms)) if need_terms else 0.0

    adequately_served: list[str] = []
    partially_served: list[str] = []
    underserved: list[str] = []

    if coverage_ratio >= 0.55:
        gap_label: MarketGapLabel = "APPARENTLY_ADDRESSED"
        adequately_served.append(problem["consumer_need"])
        competitor_gap_score = 32.0
        unmet_score = 35.0
        diff_potential = 38.0
    elif coverage_ratio >= 0.25:
        gap_label = "PARTIALLY_ADDRESSED"
        partially_served.append(problem["consumer_need"])
        underserved.append(problem["unmet_need"])
        competitor_gap_score = 66.0
        unmet_score = 70.0
        diff_potential = 68.0
    else:
        gap_label = "POTENTIAL_GAP"
        underserved.append(problem["unmet_need"])
        competitor_gap_score = 86.0
        unmet_score = 85.0
        diff_potential = 82.0

    dim_scores = {
        "consumer_pain_strength": pain_strength,
        "evidence_quality": evidence_quality,
        "recurrence": recurrence,
        "unmet_need": unmet_score,
        "competitor_coverage_gap": competitor_gap_score,
        "differentiation_potential": diff_potential,
        "commercial_relevance": commercial_rel,
    }
    composite = round(sum(dim_scores[k] * GAP_WEIGHTS[k] for k in GAP_WEIGHTS), 1)
    confidence: Literal["low", "medium", "high"] = (
        "high"
        if (len(relevant_comps) >= 3 and problem.get("frequency_count", 0) >= 4)
        else ("medium" if len(relevant_comps) >= 2 else "low")
    )

    comp_names = ", ".join(f"{c['brand_name']} {c['product_name']}" for c in relevant_comps[:4])
    return {
        "problem_classification_id": prob_id,
        "gap_label": gap_label,
        "composite_gap_score": composite,
        "dimension_scores": dim_scores,
        "dimension_weights": GAP_WEIGHTS,
        "adequately_served_needs": adequately_served,
        "partially_served_needs": partially_served,
        "underserved_needs": underserved,
        "underserved_segments": [problem["customer_segment"]],
        "compared_competitor_ids": [c["id"] for c in relevant_comps],
        "supporting_observation_ids": problem.get("supporting_observation_ids", []),
        "explanation": (
            f"Assessed as {gap_label} (score {composite}/100) comparing consumer need against "
            f"{len(relevant_comps)} tracked competitor offering(s): {comp_names}. "
            f"Feature-to-need lexical overlap was {coverage_ratio * 100:.0f}%."
        ),
        "limitations": (
            f"Analytical assessment (not proven market fact) based on {len(relevant_comps)} tracked "
            "competitor record(s) and their stated feature claims. Unlisted competitors may address this need."
        ),
        "confidence_label": confidence,
    }


def run_market_gap_analysis(
    *,
    repo: Phase3Repository,
    tenant_id: str,
) -> list[dict[str, Any]]:
    problems = repo.list_classifications(tenant_id)
    competitors = repo.list_competitor_offerings(tenant_id)
    results: list[dict[str, Any]] = []
    for prob in problems:
        if prob.get("review_status") == "rejected":
            continue
        assessed = assess_market_gap_for_problem(problem=prob, competitors=competitors)
        saved = repo.save_market_gap({**assessed, "tenant_id": tenant_id})
        results.append(saved)
    return results
