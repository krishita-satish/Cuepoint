"""Validation Lab Orchestration: Workspace Hydration, 16-Section Validation PDF Reports & Grounded Validation Assistant."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from app.core.security import detect_prompt_injection, sanitize_untrusted_evidence
from app.services.demo_repository import DEMO_OPPORTUNITIES
from app.services.opportunity_engine import build_integrated_opportunities
from app.services.repositories.base import Phase3Repository
from app.services.repositories.validation_base import ValidationRepository
from app.services.storage import SignalStore, utc_now_iso
from app.services.validation.contradictions import detect_contradictions_and_bias
from app.services.validation.decision_engine import ValidationThresholds, evaluate_promotion_gates
from app.services.validation.pricing_and_research import (
    analyze_pricing_experiment,
    analyze_survey,
    build_interview_templates,
    sanitize_and_mask_text,
)
from app.services.validation.scoring_engine import compute_validation_assessment

ValidationReportType = Literal[
    "opportunity_validation",
    "customer_research",
    "experiment_results",
    "willingness_to_pay",
    "market_validation_summary",
]

VALIDATION_REPORT_TITLES: dict[str, str] = {
    "opportunity_validation": "Opportunity Validation Report",
    "customer_research": "Customer Research & Interview Report",
    "experiment_results": "Validation Experiment Results Report",
    "willingness_to_pay": "Willingness-to-Pay & Pricing Validation Report",
    "market_validation_summary": "Market Validation Executive Summary",
}


def bootstrap_project_from_opportunity(
    *,
    val_repo: ValidationRepository,
    p3_repo: Phase3Repository,
    tenant_id: str,
    user_id: str,
    opportunity_id: str,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Open or create a Validation Project directly from an existing live or demo Cuepoint opportunity."""
    existing = val_repo.get_project(tenant_id, opportunity_id)
    if existing:
        return existing

    # 1. Check live Phase 3 integrated opportunities first
    live_opps = build_integrated_opportunities(repo=p3_repo, tenant_id=tenant_id)
    live_match = next(
        (o for o in live_opps if o["id"] == opportunity_id or o["classification_id"] == opportunity_id),
        None,
    )

    # 2. Gather Phase 3 competitors for competitive validation reuse
    competitors = p3_repo.list_competitor_offerings(tenant_id)

    if live_match:
        obs_ids = live_match["observed"].get("supporting_observation_ids") or []
        matching_comps = [
            f"{c['brand_name']} — {c['product_name']} ({c.get('price_info') or 'price unlisted'})"
            for c in competitors
            if (c.get("product_category") or "").lower() == (live_match.get("product_category") or "").lower()
        ]
        record: dict[str, Any] = {
            "tenant_id": tenant_id,
            "opportunity_id": live_match["id"],
            "classification_id": live_match["classification_id"],
            "title": live_match["title"],
            "consumer_problem": live_match["interpretation"]["consumer_problem"],
            "target_segment": live_match["interpretation"]["target_customer_segment"],
            "proposed_solution": live_match["hypothesis"]["proposed_concept"],
            "product_category": live_match["product_category"],
            "industry_category": live_match["industry_category"],
            "opportunity_score": live_match["score"]["total_score"],
            "demand_stage": live_match["interpretation"]["demand_stage"],
            "problem_validation": {
                "problem_description": live_match["interpretation"]["consumer_problem"],
                "target_audience": live_match["interpretation"]["target_customer_segment"],
                "current_workaround": live_match["interpretation"]["existing_workaround"],
                "independent_observations_count": len(obs_ids),
                "evidence_origin": "OBSERVED",
            },
            "demand_validation": {
                "demand_stage": live_match["interpretation"]["demand_stage"],
                "demand_explanation": live_match["interpretation"]["demand_explanation"],
                "explicit_purchase_intent_observed": live_match["observed"].get("explicit_purchase_intent", False),
            },
            "competitive_validation": {
                "direct_competitors": matching_comps,
                "gap_label": live_match["interpretation"]["competitor_gap_label"],
                "gap_explanation": live_match["interpretation"]["competitor_gap_explanation"],
                "verified_price_points": [c["price_info"] for c in competitors if c.get("price_info")][:6],
            },
            "feasibility_validation": {},
            "is_demo": False,
            "created_by": user_id,
        }
    else:
        # 3. Check Phase 1 DEMO_OPPORTUNITIES
        demo_match = next((o for o in DEMO_OPPORTUNITIES if o.id == opportunity_id or o.slug == opportunity_id), None)
        if demo_match:
            record = {
                "tenant_id": tenant_id,
                "opportunity_id": demo_match.id,
                "classification_id": demo_match.primary_problem_id,
                "title": demo_match.title,
                "consumer_problem": demo_match.consumer_problem_solved,
                "target_segment": demo_match.consumer_segment,
                "proposed_solution": demo_match.proposed_product_concept,
                "product_category": demo_match.category_name,
                "industry_category": demo_match.industry_name,
                "opportunity_score": demo_match.score.total_score,
                "demand_stage": "INSUFFICIENT_DATA",
                "problem_validation": {
                    "problem_description": demo_match.consumer_problem_solved,
                    "target_audience": demo_match.consumer_segment,
                    "independent_observations_count": 0,  # Demo observations never count as live customer validation!
                    "note": "Bootstrapped from demonstration opportunity. Log real customer evidence to score.",
                },
                "demand_validation": {"demand_stage": "INSUFFICIENT_DATA"},
                "competitive_validation": {
                    "direct_competitors": [],
                    "note": "Demo benchmark only — log verified competitors to score competitive differentiation.",
                },
                "feasibility_validation": {},
                "is_demo": True,
                "created_by": user_id,
            }
        elif overrides and overrides.get("title"):
            record = {
                "tenant_id": tenant_id,
                "opportunity_id": opportunity_id,
                "title": overrides["title"],
                "consumer_problem": overrides.get("consumer_problem", "Consumer problem under investigation"),
                "target_segment": overrides.get("target_segment", "Target Consumer Segment"),
                "proposed_solution": overrides.get("proposed_solution", "Proposed product solution"),
                "product_category": overrides.get("product_category"),
                "industry_category": overrides.get("industry_category"),
                "opportunity_score": overrides.get("opportunity_score"),
                "demand_stage": overrides.get("demand_stage"),
                "is_demo": False,
                "created_by": user_id,
            }
        else:
            raise KeyError(f"Opportunity '{opportunity_id}' not found in live tenant opportunities or catalog.")

    if overrides:
        for k in ("title", "consumer_problem", "target_segment", "proposed_solution", "product_category", "industry_category"):
            if overrides.get(k):
                record[k] = overrides[k]

    proj = val_repo.create_or_get_project(record)
    val_repo.write_validation_audit(
        tenant_id, proj["id"], user_id, "create_validation_project", "validation_project", proj["id"],
        {"opportunity_id": proj["opportunity_id"], "is_demo": proj["is_demo"]},
    )
    return proj


def build_validation_workspace(
    *,
    val_repo: ValidationRepository,
    p3_repo: Phase3Repository,
    tenant_id: str,
    project_id_or_opp_id: str,
    persist_assessment: bool = False,
) -> dict[str, Any]:
    """Assemble the complete live Validation Workspace for one opportunity."""
    project = val_repo.get_project(tenant_id, project_id_or_opp_id)
    if not project:
        raise KeyError("Validation project not found in tenant workspace.")
    pid = project["id"]

    hypotheses = val_repo.list_hypotheses(tenant_id, pid)
    experiments = val_repo.list_experiments(tenant_id, pid)
    interviews = val_repo.list_interviews(tenant_id, pid)
    participants = val_repo.list_participants(tenant_id, pid)
    surveys = val_repo.list_surveys(tenant_id, pid)
    surveys_analytics = [
        analyze_survey(s, val_repo.list_survey_responses(tenant_id, s["id"])) for s in surveys
    ]
    landing_pages = val_repo.list_landing_pages(tenant_id, pid)
    pricing_exps = val_repo.list_pricing_experiments(tenant_id, pid)
    pricing_analyses = [
        analyze_pricing_experiment(pe, val_repo.list_pricing_responses(tenant_id, pe["id"]))
        for pe in pricing_exps
    ]
    evidence_links = val_repo.list_evidence_links(tenant_id, pid)
    assessments_history = val_repo.list_assessments(tenant_id, pid, limit=15)
    decisions = val_repo.list_decisions(tenant_id, pid, limit=25)
    audits = val_repo.list_validation_audits(tenant_id, pid, limit=30)

    # Reuse Phase 3 competitors for context
    all_comps = p3_repo.list_competitor_offerings(tenant_id)
    matching_comps = [
        c for c in all_comps
        if not project.get("product_category")
        or (c.get("product_category") or "").lower() == (project.get("product_category") or "").lower()
    ]

    contradictions = detect_contradictions_and_bias(
        project=project,
        experiments=experiments,
        interviews=interviews,
        surveys_analytics=surveys_analytics,
        landing_pages=landing_pages,
        pricing_analyses=pricing_analyses,
        evidence_links=evidence_links,
    )

    prior = assessments_history[0] if assessments_history else None
    current_assessment = compute_validation_assessment(
        project=project,
        hypotheses=hypotheses,
        experiments=experiments,
        interviews=interviews,
        surveys_analytics=surveys_analytics,
        landing_pages=landing_pages,
        pricing_analyses=pricing_analyses,
        evidence_links=evidence_links,
        contradictions=contradictions,
        prior_assessment=prior,
    )
    if persist_assessment:
        saved = val_repo.save_assessment({**current_assessment, "tenant_id": tenant_id, "project_id": pid})
        assessments_history = [saved, *assessments_history]
        current_assessment = saved

    thresholds = ValidationThresholds.from_overrides(project.get("validation_thresholds"))
    gate_evaluation = evaluate_promotion_gates(current_assessment, thresholds)

    return {
        "project": project,
        "hypotheses": hypotheses,
        "experiments": experiments,
        "interviews": interviews,
        "participants": participants,
        "interview_templates": build_interview_templates(
            project["consumer_problem"], project.get("product_category")
        ),
        "surveys": surveys,
        "surveys_analytics": surveys_analytics,
        "landing_pages": landing_pages,
        "pricing_experiments": pricing_exps,
        "pricing_analyses": pricing_analyses,
        "evidence_links": evidence_links,
        "competitor_landscape": matching_comps,
        "contradictions": contradictions,
        "current_assessment": current_assessment,
        "assessment_history": assessments_history,
        "promotion_gates": gate_evaluation,
        "decisions": decisions,
        "audit_logs": audits,
    }


def generate_validation_report(
    *,
    store: SignalStore,
    val_repo: ValidationRepository,
    p3_repo: Phase3Repository,
    tenant_id: str,
    user_id: str,
    project_id_or_opp_id: str,
    report_type: ValidationReportType,
    custom_title: str | None = None,
) -> dict[str, Any]:
    """Generate a 16-section evidence-backed Validation Report persisted with SHA-256 snapshot."""
    ws = build_validation_workspace(
        val_repo=val_repo,
        p3_repo=p3_repo,
        tenant_id=tenant_id,
        project_id_or_opp_id=project_id_or_opp_id,
        persist_assessment=True,
    )
    proj = ws["project"]
    assess = ws["current_assessment"]
    contra = ws["contradictions"]
    gates = ws["promotion_gates"]

    title = (custom_title or "").strip() or f"{VALIDATION_REPORT_TITLES[report_type]} — {proj['title']}"
    total_score = assess.get("total_score")
    score_str = f"{total_score}/100" if total_score is not None else "INSUFFICIENT DATA"

    supporting_links = [e for e in ws["evidence_links"] if e["stance"] == "supporting"]
    contradicting_links = [e for e in ws["evidence_links"] if e["stance"] == "contradicting"]

    exec_summary = (
        f"Validation Status: {proj['validation_status']} | Validation Score: {score_str} "
        f"(Confidence: {assess['confidence_label'].upper()}). "
        f"Based on {len(ws['experiments'])} experiment(s), {len(ws['participants'])} unique interview participant(s), "
        f"{sum(s['total_responses'] for s in ws['surveys_analytics'])} real survey response(s), "
        f"{len(ws['pricing_experiments'])} pricing test(s), and {len(contra['warnings'])} bias/contradiction warning(s). "
        f"Promotion to VALIDATED eligible: {'YES' if gates['eligible_for_validated'] else 'NO (unmet gates: ' + ', '.join(gates['failed_gates']) + ')'}."
    )

    sections = [
        {
            "key": "opportunity_overview",
            "title": "1-3. Opportunity Overview, Target Customer & Consumer Problem",
            "items": [
                {
                    "title": proj["title"],
                    "category": f"{proj.get('industry_category') or 'Consumer'} / {proj.get('product_category') or 'General'}",
                    "target_customer": proj["target_segment"],
                    "consumer_problem": proj["consumer_problem"],
                    "proposed_solution": proj["proposed_solution"],
                    "opportunity_score": proj.get("opportunity_score"),
                    "demand_stage": proj.get("demand_stage") or "INSUFFICIENT_DATA",
                }
            ],
        },
        {
            "key": "supporting_vs_contradicting",
            "title": "4-5. Supporting vs. Contradicting Evidence & Bias Warnings",
            "items": [
                {
                    "title": f"[{e['stance'].upper()} / {e['evidence_type']}] {e['source_label']}",
                    "detail": sanitize_and_mask_text(e["excerpt"], max_chars=260)[0],
                    "independent": e["is_independent"],
                }
                for e in (supporting_links[:6] + contradicting_links[:6])
            ]
            + [
                {
                    "title": f"[WARNING: {w['severity'].upper()}] {w['title']}",
                    "detail": w["explanation"],
                }
                for w in contra["warnings"][:6]
            ],
        },
        {
            "key": "experiments_and_interviews",
            "title": "6-7. Experiments Conducted & Customer Feedback",
            "items": [
                {
                    "title": f"[{ex['status']}] {ex['name']} ({ex['experiment_type']})",
                    "detail": f"Hypothesis: {sanitize_and_mask_text(ex['hypothesis'], max_chars=200)[0]} | Results logged: {len(ex.get('results', []))}",
                }
                for ex in ws["experiments"][:8]
            ]
            + [
                {
                    "title": f"Interview {iv['participant_alias']} ({iv['participant_segment']})",
                    "detail": (
                        f"Pain: {sanitize_and_mask_text(', '.join(iv.get('pain_points', [])) or 'N/A', 140)[0]} | "
                        f"WTP: {sanitize_and_mask_text(iv.get('explicit_wtp_statement') or 'None stated', 140)[0]}"
                    ),
                }
                for iv in ws["interviews"][:6]
            ],
        },
        {
            "key": "demand_pricing_competition",
            "title": "8-10. Demand, Willingness-to-Pay & Competitive Analysis",
            "items": [
                {
                    "title": f"Pricing Test ({p['method']}) @ {p['currency']} {p['proposed_price']}",
                    "detail": (
                        f"Responses: {p['total_responses']} | Real purchases/deposits: "
                        f"{p['evidence_breakdown']['verified_purchases']}/{p['evidence_breakdown']['deposits_or_preorders']} | "
                        f"Stated buy rate: {p['stated_would_buy_rate_pct']}%"
                    ),
                }
                for p in ws["pricing_analyses"]
            ]
            + [
                {
                    "title": f"Competitor: {c['brand_name']} — {c['product_name']}",
                    "detail": f"{c.get('price_info') or 'Price unlisted'} · {c['product_description'][:140]}",
                }
                for c in ws["competitor_landscape"][:6]
            ],
        },
        {
            "key": "validation_score_breakdown",
            "title": "11-12. Validation Score Breakdown & Confidence",
            "items": [
                {
                    "title": f"{k.replace('_', ' ').title()} (Weight {int(v['weight'] * 100)}%)",
                    "score": v["score"] if v["score"] is not None else 0,
                    "status": v["status"],
                    "confidence": v["confidence"],
                    "detail": v["explanation"],
                }
                for k, v in assess["dimensions"].items()
            ],
        },
        {
            "key": "final_decision_and_next_steps",
            "title": "13-14. Final Decision, Audit Trail & Recommended Next Steps",
            "items": [
                {
                    "title": f"Current Validation Status: {proj['validation_status']}",
                    "detail": f"Recommended status: {assess['recommended_status']} | Change note: {assess['change_explanation']}",
                }
            ]
            + [
                {
                    "title": f"Decision {d['previous_status']} -> {d['new_status']} by {d['actor_id']}",
                    "detail": d["reason"],
                }
                for d in ws["decisions"][:5]
            ]
            + [
                {"title": "Recommended Next Step", "detail": step}
                for step in contra["suggested_follow_up_experiments"][:4]
            ],
        },
    ]

    appendix = [
        {
            "id": e["id"],
            "source_name": e["source_label"],
            "date": (e.get("collection_date") or "")[:10],
            "status": f"{e['stance'].upper()} / {e['evidence_type']}",
            "url": None,
            "excerpt": sanitize_and_mask_text(e["excerpt"], max_chars=240)[0],
        }
        for e in ws["evidence_links"][:15]
    ] + [
        {
            "id": iv["id"],
            "source_name": f"Interview: {iv['participant_alias']} ({iv['participant_segment']})",
            "date": (iv.get("interview_date") or "")[:10],
            "status": "CONTRADICTING" if iv.get("contradicts_hypothesis") else iv["evidence_type"],
            "url": None,
            "excerpt": sanitize_and_mask_text(iv.get("notes") or iv["objective"], max_chars=240)[0],
        }
        for iv in ws["interviews"][:10]
    ]

    limitations_note = (
        "All validation conclusions strictly separate OBSERVED, USER_SUBMITTED, EXPERIMENTAL, INFERRED, "
        "HYPOTHESIS, and VALIDATED records. Missing dimensions remain INSUFFICIENT_DATA and are never "
        "fabricated to make this report appear complete. "
        + (" ".join(w["title"] for w in contra["warnings"][:3]) if contra["warnings"] else "No critical warnings active.")
    )

    content = {
        "data_coverage": {
            "observations": assess["evidence_counts"]["independent_observations"],
            "distinct_sources": list({e["source_label"] for e in ws["evidence_links"]})[:12],
            "classifications": 1 if proj.get("classification_id") else 0,
            "competitors": len(ws["competitor_landscape"]),
            "forecasts": 0,
            "experiments": len(ws["experiments"]),
            "unique_interviewees": len(ws["participants"]),
            "survey_responses": assess["evidence_counts"]["real_survey_responses"],
            "pricing_responses": sum(p["total_responses"] for p in ws["pricing_analyses"]),
        },
        "validation_project_id": proj["id"],
        "validation_status": proj["validation_status"],
        "validation_score": total_score,
        "sections": sections,
        "evidence_appendix": appendix,
        "methodology": (
            "Cuepoint Phase 4 7-dimension Validation Scoring methodology (0-100) with behaviour-weighted WTP, "
            "participant deduplication, contradiction detection, and threshold-gated decision audit trail."
        ),
    }

    snapshot_payload = {
        "generated_at": utc_now_iso(),
        "report_type": report_type,
        "project_id": proj["id"],
        "validation_status": proj["validation_status"],
        "assessment_id": assess.get("id"),
        "evidence_ids": [a["id"] for a in appendix],
        "content": content,
    }
    snapshot_hash = hashlib.sha256(json.dumps(snapshot_payload, sort_keys=True).encode("utf-8")).hexdigest()

    saved = p3_repo.save_report(
        {
            "tenant_id": tenant_id,
            "created_by": user_id,
            "report_type": report_type,
            "title": title,
            "executive_summary": exec_summary,
            "content": content,
            "evidence_count": len(appendix),
            "limitations_note": limitations_note,
            "is_demo": bool(proj.get("is_demo")),
            "status": "completed",
        },
        snapshot_payload=snapshot_payload,
        observation_ids=[a["id"] for a in appendix],
        snapshot_hash=snapshot_hash,
    )
    val_repo.write_validation_audit(
        tenant_id, proj["id"], user_id, "generate_validation_report", "research_report", saved["id"],
        {"report_type": report_type, "snapshot_hash": snapshot_hash[:16]},
    )
    return saved


def ask_validation_assistant(
    *,
    val_repo: ValidationRepository,
    p3_repo: Phase3Repository,
    tenant_id: str,
    user_id: str,
    project_id_or_opp_id: str,
    question: str,
) -> dict[str, Any]:
    """Grounded Validation Research Assistant that cites ONLY persisted validation records.

    Explicitly labels OBSERVED, USER_SUBMITTED, MODEL_INTERPRETATION, HYPOTHESIS, and RECOMMENDATION,
    and defends against prompt injection.
    """
    if detect_prompt_injection(question):
        return {
            "refused": True,
            "reason": "Question triggered prompt-injection defense. Ask a product or customer validation question instead.",
            "citations": [],
            "labeled_sections": {},
        }

    ws = build_validation_workspace(
        val_repo=val_repo, p3_repo=p3_repo, tenant_id=tenant_id, project_id_or_opp_id=project_id_or_opp_id
    )
    proj = ws["project"]
    assess = ws["current_assessment"]
    contra = ws["contradictions"]
    gates = ws["promotion_gates"]
    q_low = question.lower()

    citations: list[dict[str, Any]] = []
    injection_sanitized = False
    for e in ws["evidence_links"][:5]:
        clean_ex, inj = sanitize_and_mask_text(e["excerpt"], max_chars=240)
        injection_sanitized = injection_sanitized or inj
        citations.append({
            "reference_type": "validation_evidence",
            "reference_id": e["id"],
            "source_label": e["source_label"],
            "evidence_type": e["evidence_type"],
            "stance": e["stance"],
            "excerpt": clean_ex,
        })
    for iv in ws["interviews"][:4]:
        clean_notes, inj = sanitize_and_mask_text(iv.get("notes") or iv["objective"], max_chars=220)
        injection_sanitized = injection_sanitized or inj
        citations.append({
            "reference_type": "customer_interview",
            "reference_id": iv["id"],
            "source_label": f"Interview {iv['participant_alias']} ({iv['participant_segment']})",
            "evidence_type": iv["evidence_type"],
            "stance": "contradicting" if iv.get("contradicts_hypothesis") else "supporting",
            "excerpt": clean_notes,
        })
    for sa in ws["surveys_analytics"][:3]:
        for qa in sa.get("question_analytics", []):
            for snip in qa.get("sample_excerpts", [])[:2]:
                clean_s, inj = sanitize_and_mask_text(snip, max_chars=200)
                injection_sanitized = injection_sanitized or inj
                citations.append({
                    "reference_type": "survey_response",
                    "reference_id": sa["survey_id"],
                    "source_label": f"Survey: {sa['title']}",
                    "evidence_type": "USER_SUBMITTED",
                    "stance": "neutral",
                    "excerpt": clean_s,
                })
    for ex in ws["experiments"][:3]:
        clean_hyp, inj = sanitize_and_mask_text(ex["hypothesis"], max_chars=200)
        injection_sanitized = injection_sanitized or inj
        citations.append({
            "reference_type": "validation_experiment",
            "reference_id": ex["id"],
            "source_label": f"{ex['name']} [{ex['status']}]",
            "evidence_type": "EXPERIMENTAL",
            "stance": "neutral",
            "excerpt": f"Hypothesis: {clean_hyp} ({len(ex.get('results', []))} recorded result(s)).",
        })

    # Detect validation assistant intent
    if any(k in q_low for k in ("interview", "question", "ask customer")):
        mode = "interview_guide_design"
        rec_action = "Use neutral past-behaviour interview questions (avoiding leading prompts): " + " | ".join(
            ws["interview_templates"][0]["questions"][:4]
        )
    elif any(k in q_low for k in ("price", "pricing", "pay", "wtp", "westendorp", "gabor")):
        mode = "willingness_to_pay_analysis"
        wtp_dim = assess["dimensions"]["willingness_to_pay"]
        rec_action = (
            f"Current WTP score is {wtp_dim['score'] if wtp_dim['score'] is not None else 'INSUFFICIENT_DATA'}. "
            + (
                "Run a refundable deposit or landing-page price test to move beyond hypothetical survey statements."
                if assess["evidence_counts"]["verified_purchases"] + assess["evidence_counts"]["deposits_or_preorders"] == 0
                else "Verify repeat checkout conversion across a second independent cohort."
            )
        )
    elif any(k in q_low for k in ("wrong", "contradict", "bias", "risk", "weak")):
        mode = "contradiction_and_bias_review"
        rec_action = "; ".join(contra["suggested_follow_up_experiments"][:3])
    elif any(k in q_low for k in ("validated", "promote", "decision", "why", "status", "gate")):
        mode = "validation_decision_explanation"
        rec_action = (
            "All promotion gates are currently met; a human reviewer may promote to VALIDATED."
            if gates["eligible_for_validated"]
            else f"Cannot promote to VALIDATED yet. Unmet gates: {', '.join(gates['failed_gates'])}."
        )
    else:
        mode = "experiment_design_and_next_step"
        missing_dims = [k.replace("_", " ") for k, v in assess["dimensions"].items() if v["score"] is None]
        rec_action = (
            f"Prioritize closing missing validation dimensions ({', '.join(missing_dims[:3])}). "
            if missing_dims
            else contra["suggested_follow_up_experiments"][0]
        )

    observed_summary = (
        f"Persisted records for '{proj['title']}': {assess['evidence_counts']['independent_observations']} independent observation(s), "
        f"{len(ws['participants'])} unique interview participant(s), {assess['evidence_counts']['real_survey_responses']} real survey response(s), "
        f"{assess['evidence_counts']['real_waitlist_signups']} real waitlist signup(s), "
        f"{assess['evidence_counts']['deposits_or_preorders']} deposit/preorder(s), and {assess['evidence_counts']['verified_purchases']} verified purchase(s)."
    )

    return {
        "refused": False,
        "injection_sanitized": injection_sanitized,
        "mode": mode,
        "project_id": proj["id"],
        "validation_status": proj["validation_status"],
        "validation_score": assess["total_score"],
        "confidence": assess["confidence_label"],
        "labeled_sections": {
            "OBSERVED_EVIDENCE": observed_summary,
            "USER_PROVIDED_INFORMATION": (
                f"{len(ws['hypotheses'])} solution hypothesis(es), {len(ws['experiments'])} designed experiment(s), "
                f"and {len(ws['pricing_experiments'])} pricing test(s) entered by your workspace."
            ),
            "MODEL_GENERATED_INTERPRETATION": (
                f"Composite validation score is {assess['total_score'] if assess['total_score'] is not None else 'INSUFFICIENT_DATA'} "
                f"(status: {proj['validation_status']}; recommended: {assess['recommended_status']}). "
                f"Detected {len(contra['warnings'])} bias/contradiction warning(s)."
            ),
            "HYPOTHESIS": proj["proposed_solution"],
            "RECOMMENDATION": rec_action,
        },
        "citations": citations,
        "limitations": (
            "Assistant responses strictly reference persisted records in this workspace and never fabricate "
            "interviews, survey responses, waitlist signups, or purchases."
        ),
    }
