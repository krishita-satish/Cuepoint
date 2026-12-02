"""Explainable 7-Dimension Validation Scoring Engine (Phase 4 — Separate from Opportunity Score).

Dimensions & Default Weights (Sum = 1.00):
  1. problem_evidence            (0.20) — Independent problem observations & unique interviewed customers
  2. demand_evidence             (0.15) — Recurring demand separating discussion vs active seeking vs intent
  3. solution_interest           (0.15) — Concept tests, survey interest & real waitlist registrations
  4. competitive_differentiation (0.10) — Verified competitor limitations & differentiation vs hypotheses
  5. willingness_to_pay          (0.20) — Behaviour-weighted WTP (purchases > preorders > clicks > surveys)
  6. feasibility                 (0.10) — Technical, supply-chain, regulatory, cost & distribution checks
  7. evidence_quality            (0.10) — Sample size, uniqueness, source diversity & contradiction penalty

Core Integrity Rules:
  - Missing evidence is NEVER scored as a neutral 50; it remains None ('INSUFFICIENT_DATA').
  - Hypothetical survey WTP alone is capped at <= 45/100 (never proves willingness to pay).
  - Duplicate participants and non-independent observations do NOT inflate scores.
  - Demo landing-page / survey events are excluded from validation score calculations.
"""
from __future__ import annotations

from typing import Any

VALIDATION_WEIGHTS: dict[str, float] = {
    "problem_evidence": 0.20,
    "demand_evidence": 0.15,
    "solution_interest": 0.15,
    "competitive_differentiation": 0.10,
    "willingness_to_pay": 0.20,
    "feasibility": 0.10,
    "evidence_quality": 0.10,
}


def _dim(
    *,
    score: float | None,
    weight: float,
    evidence_used: list[str],
    missing_information: list[str],
    confidence: str,
    explanation: str,
) -> dict[str, Any]:
    return {
        "score": None if score is None else round(max(0.0, min(100.0, score)), 1),
        "status": "INSUFFICIENT_DATA" if score is None else "SCORED",
        "weight": weight,
        "evidence_used": evidence_used,
        "missing_information": missing_information,
        "confidence": confidence,
        "explanation": explanation,
    }


def compute_validation_assessment(
    *,
    project: dict[str, Any],
    hypotheses: list[dict[str, Any]],
    experiments: list[dict[str, Any]],
    interviews: list[dict[str, Any]],
    surveys_analytics: list[dict[str, Any]],
    landing_pages: list[dict[str, Any]],
    pricing_analyses: list[dict[str, Any]],
    evidence_links: list[dict[str, Any]],
    contradictions: dict[str, Any],
    prior_assessment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a transparent, auditable 7-dimension Validation Score and delta explanation."""
    prob_doc = project.get("problem_validation") or {}
    dem_doc = project.get("demand_validation") or {}
    comp_doc = project.get("competitive_validation") or {}
    feas_doc = project.get("feasibility_validation") or {}

    independent_supporting = [
        e for e in evidence_links if e["stance"] == "supporting" and e.get("is_independent", True)
    ]
    unique_participants = {iv["participant_id"] for iv in interviews}
    confirming_interviews = [iv for iv in interviews if not iv.get("contradicts_hypothesis")]
    unique_confirming = {iv["participant_id"] for iv in confirming_interviews}
    independent_obs_count = int(prob_doc.get("independent_observations_count") or 0) + sum(
        1 for e in independent_supporting if e["source_kind"] in ("observation", "classification")
    )

    # ------------------------------------------------------------------
    # 1. Problem Evidence (0.20)
    # ------------------------------------------------------------------
    prob_evidence_used: list[str] = []
    prob_missing: list[str] = []
    if independent_obs_count > 0:
        prob_evidence_used.append(f"{independent_obs_count} independent supporting observation(s)")
    else:
        prob_missing.append("No independent supporting consumer observations linked.")
    if unique_participants:
        prob_evidence_used.append(f"{len(unique_participants)} unique interviewed participant(s) ({len(unique_confirming)} confirming)")
    else:
        prob_missing.append("No customer interviews conducted yet.")
    if prob_doc.get("current_workaround"):
        prob_evidence_used.append("Documented customer workaround")
    else:
        prob_missing.append("Current customer workaround not documented.")

    if independent_obs_count == 0 and len(unique_participants) == 0:
        d_problem = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["problem_evidence"],
            evidence_used=prob_evidence_used,
            missing_information=prob_missing,
            confidence="insufficient_data",
            explanation="Insufficient evidence: neither independent observations nor unique customer interviews confirm the problem yet.",
        )
    else:
        obs_pts = min(40.0, independent_obs_count * 6.0)
        intv_pts = min(45.0, len(unique_confirming) * 7.5)
        detail_pts = (
            (5.0 if prob_doc.get("current_workaround") else 0.0)
            + (5.0 if prob_doc.get("existing_alternatives") else 0.0)
            + (5.0 if prob_doc.get("dissatisfaction_summary") else 0.0)
        )
        contradicting_ev_links = sum(1 for e in evidence_links if e["stance"] == "contradicting")
        contradiction_penalty = min(35.0, (len(interviews) - len(confirming_interviews)) * 8.0 + contradicting_ev_links * 5.0)
        p_score = max(0.0, obs_pts + intv_pts + detail_pts - contradiction_penalty)
        if contradicting_ev_links >= 2 or (len(interviews) - len(confirming_interviews)) >= 2:
            p_conf = "low"
        else:
            p_conf = "high" if len(unique_confirming) >= 8 and independent_obs_count >= 5 else ("medium" if len(unique_confirming) >= 3 or independent_obs_count >= 3 else "low")
        d_problem = _dim(
            score=p_score,
            weight=VALIDATION_WEIGHTS["problem_evidence"],
            evidence_used=prob_evidence_used,
            missing_information=prob_missing,
            confidence=p_conf,
            explanation=f"Scored from {independent_obs_count} independent observation(s) and {len(unique_confirming)} unique confirming interviewee(s) (repeat participants deduplicated).",
        )

    # ------------------------------------------------------------------
    # 2. Demand Evidence (0.15)
    # ------------------------------------------------------------------
    dem_used: list[str] = []
    dem_missing: list[str] = []
    raw_proj_stage = (project.get("demand_stage") or "").upper()
    raw_doc_stage = (dem_doc.get("demand_stage") or "").upper()
    stage = raw_doc_stage if (raw_doc_stage and raw_doc_stage != "INSUFFICIENT_DATA") else raw_proj_stage
    active_seeking = int(dem_doc.get("active_solution_seeking_count") or 0)
    switching_ev = int(dem_doc.get("switching_evidence_count") or 0)
    explicit_req = int(dem_doc.get("explicit_solution_requests_count") or 0)
    source_div = len({e["source_label"] for e in independent_supporting}) + int(dem_doc.get("source_diversity_count") or 0)

    if stage and stage != "INSUFFICIENT_DATA":
        dem_used.append(f"Demand stage: {stage}")
    else:
        dem_missing.append("Longitudinal demand stage is INSUFFICIENT_DATA or uncomputed.")
    if active_seeking > 0:
        dem_used.append(f"{active_seeking} active solution-seeking signal(s)")
    else:
        dem_missing.append("No documented active solution-seeking behaviour.")
    if switching_ev > 0:
        dem_used.append(f"{switching_ev} switching-from-alternative record(s)")
    else:
        dem_missing.append("No verified evidence of customers switching from alternatives.")
    if source_div >= 2:
        dem_used.append(f"{source_div} independent evidence source(s)")
    else:
        dem_missing.append("Evidence spans fewer than 2 independent sources.")

    if not dem_used:
        d_demand = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["demand_evidence"],
            evidence_used=[],
            missing_information=dem_missing,
            confidence="insufficient_data",
            explanation="Insufficient demand evidence: no longitudinal trajectory, active solution seeking, or multi-source recurrence recorded.",
        )
    else:
        stage_bonus = {"ACCELERATING": 30.0, "EMERGING": 22.0, "MAINSTREAM": 20.0, "SATURATING": 10.0, "DECLINING": 4.0}.get(stage, 0.0)
        seek_pts = min(25.0, active_seeking * 5.0)
        switch_pts = min(25.0, switching_ev * 8.0)
        req_pts = min(10.0, explicit_req * 3.0)
        div_pts = min(10.0, source_div * 3.5)
        dem_score = stage_bonus + seek_pts + switch_pts + req_pts + div_pts
        dem_conf = "high" if source_div >= 3 and (active_seeking + switching_ev) >= 4 else ("medium" if source_div >= 2 else "low")
        d_demand = _dim(
            score=dem_score,
            weight=VALIDATION_WEIGHTS["demand_evidence"],
            evidence_used=dem_used,
            missing_information=dem_missing,
            confidence=dem_conf,
            explanation="Separates general mentions from active solution seeking, explicit requests, and switching behaviour.",
        )

    # ------------------------------------------------------------------
    # 3. Solution Interest (0.15)
    # ------------------------------------------------------------------
    sol_used: list[str] = []
    sol_missing: list[str] = []
    total_real_visits = sum(int((lp.get("stats") or {}).get("unique_visitors", 0)) for lp in landing_pages)
    total_real_clicks = sum(int((lp.get("stats") or {}).get("cta_clicks", 0)) for lp in landing_pages)
    total_real_waitlist = sum(int((lp.get("stats") or {}).get("waitlist_registrations", 0)) for lp in landing_pages)
    total_survey_resps = sum(int(sa.get("total_responses", 0)) for sa in surveys_analytics)
    completed_exps = [ex for ex in experiments if ex["status"] == "COMPLETED"]
    passed_results = [
        r for ex in experiments for r in ex.get("results", []) if r.get("passed_success_criteria") is True
    ]
    failed_results = [
        r for ex in experiments for r in ex.get("results", []) if r.get("passed_success_criteria") is False
    ]

    if total_real_waitlist > 0:
        sol_used.append(f"{total_real_waitlist} real waitlist signup(s) ({total_real_visits} unique visitors, {total_real_clicks} CTA clicks)")
    elif total_real_visits > 0:
        sol_used.append(f"{total_real_visits} unique landing-page visitors (0 waitlist signups)")
        sol_missing.append("Page visits exist without waitlist conversions.")
    else:
        sol_missing.append("No real landing-page or waitlist registrations recorded.")

    if total_survey_resps > 0:
        sol_used.append(f"{total_survey_resps} real survey response(s)")
    else:
        sol_missing.append("No real consumer survey responses collected.")

    if passed_results:
        sol_used.append(f"{len(passed_results)} experiment result(s) met success criteria")
    if failed_results:
        sol_used.append(f"{len(failed_results)} experiment result(s) FAILED success criteria")
    if not hypotheses:
        sol_missing.append("No formal solution hypothesis documented yet.")

    if total_real_visits == 0 and total_real_waitlist == 0 and total_survey_resps == 0 and not passed_results and not failed_results:
        d_solution = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["solution_interest"],
            evidence_used=sol_used,
            missing_information=sol_missing,
            confidence="insufficient_data",
            explanation="Insufficient solution-interest evidence: no completed experiment results, survey responses, or real waitlist registrations exist yet.",
        )
    else:
        wl_pts = min(45.0, total_real_waitlist * 3.0)  # waitlist signups weighted far above raw visits
        visit_pts = min(10.0, total_real_visits * 0.25)
        survey_pts = min(20.0, total_survey_resps * 0.8)
        exp_pts = min(25.0, len(passed_results) * 12.5) - min(30.0, len(failed_results) * 15.0)
        # Explicit penalty for high landing-page traffic with poor waitlist conversion (< 3% over >= 20 visitors)
        low_conv_penalty = 0.0
        if total_real_visits >= 20 and ((total_real_waitlist / total_real_visits) * 100.0) < 3.0:
            low_conv_penalty = 18.0
            sol_missing.append(
                f"Low landing-page conversion ({round((total_real_waitlist / total_real_visits) * 100.0, 2)}% across {total_real_visits} unique visitors) penalizes Solution Interest."
            )
        sol_score = max(0.0, wl_pts + visit_pts + survey_pts + exp_pts - low_conv_penalty)
        sol_conf = (
            "low"
            if low_conv_penalty > 0
            else ("high" if total_real_waitlist >= 15 and len(passed_results) >= 1 else ("medium" if total_real_waitlist >= 5 or total_survey_resps >= 15 else "low"))
        )
        d_solution = _dim(
            score=sol_score,
            weight=VALIDATION_WEIGHTS["solution_interest"],
            evidence_used=sol_used,
            missing_information=sol_missing,
            confidence=sol_conf,
            explanation="Weights actual waitlist signups and passed experiments substantially higher than raw page visits or survey counts.",
        )

    # ------------------------------------------------------------------
    # 4. Competitive Differentiation (0.10)
    # ------------------------------------------------------------------
    comp_used: list[str] = []
    comp_missing: list[str] = []
    direct_comps = comp_doc.get("direct_competitors") or []
    indirect_alts = comp_doc.get("indirect_alternatives") or []
    verified_prices = comp_doc.get("verified_price_points") or []
    comp_limitations = comp_doc.get("competitor_limitations") or []
    diff_ops = comp_doc.get("differentiation_opportunities") or []

    if direct_comps:
        comp_used.append(f"{len(direct_comps)} direct competitor(s) analysed")
    else:
        comp_missing.append("No direct competitors verified (do not assume market is uncontested).")
    if indirect_alts:
        comp_used.append(f"{len(indirect_alts)} indirect alternative(s)/workaround(s)")
    if verified_prices:
        comp_used.append(f"{len(verified_prices)} verified competitor price point(s)")
    else:
        comp_missing.append("Competitor pricing has not been verified.")
    if comp_limitations:
        comp_used.append(f"{len(comp_limitations)} documented competitor limitation(s)")

    if not direct_comps and not indirect_alts:
        d_comp = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["competitive_differentiation"],
            evidence_used=[],
            missing_information=comp_missing,
            confidence="insufficient_data",
            explanation="Insufficient competitive evidence: no direct competitors or workarounds have been verified yet.",
        )
    else:
        c_score = (
            min(30.0, len(direct_comps) * 10.0)
            + min(20.0, len(indirect_alts) * 10.0)
            + min(20.0, len(verified_prices) * 10.0)
            + min(15.0, len(comp_limitations) * 5.0)
            + min(15.0, len(diff_ops) * 5.0)
        )
        c_conf = "high" if len(direct_comps) >= 2 and len(verified_prices) >= 2 else ("medium" if len(direct_comps) >= 1 else "low")
        d_comp = _dim(
            score=c_score,
            weight=VALIDATION_WEIGHTS["competitive_differentiation"],
            evidence_used=comp_used,
            missing_information=comp_missing,
            confidence=c_conf,
            explanation="Distinguishes verified competitor products and observed price points from untested differentiation hypotheses.",
        )

    # ------------------------------------------------------------------
    # 5. Willingness to Pay (0.20) — Behaviour strictly outweighs surveys
    # ------------------------------------------------------------------
    wtp_used: list[str] = []
    wtp_missing: list[str] = []
    hyp_count = sum(p["evidence_breakdown"]["hypothetical_stated_count"] for p in pricing_analyses)
    click_count = sum(p["evidence_breakdown"]["landing_page_price_clicks"] for p in pricing_analyses)
    deposit_count = sum(p["evidence_breakdown"]["deposits_or_preorders"] for p in pricing_analyses)
    purchase_count = sum(p["evidence_breakdown"]["verified_purchases"] for p in pricing_analyses)
    interview_wtp = sum(1 for iv in interviews if iv.get("explicit_wtp_statement") or iv.get("wtp_amount") is not None)

    if purchase_count > 0:
        wtp_used.append(f"{purchase_count} verified completed purchase(s)")
    if deposit_count > 0:
        wtp_used.append(f"{deposit_count} preorder/deposit commitment(s)")
    if click_count > 0:
        wtp_used.append(f"{click_count} landing-page price-CTA click(s)")
    if hyp_count > 0 or interview_wtp > 0:
        wtp_used.append(f"{hyp_count} pricing-survey & {interview_wtp} stated interview WTP response(s) (hypothetical)")

    if purchase_count == 0 and deposit_count == 0:
        wtp_missing.append("No actual deposits, preorders, or verified purchases recorded yet.")
    if hyp_count == 0 and interview_wtp == 0 and click_count == 0 and deposit_count == 0 and purchase_count == 0:
        wtp_missing.append("No willingness-to-pay research conducted.")
        d_wtp = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["willingness_to_pay"],
            evidence_used=[],
            missing_information=wtp_missing,
            confidence="insufficient_data",
            explanation="Insufficient WTP evidence: no price sensitivity surveys, deposit tests, or verified purchases recorded.",
        )
    else:
        # Strict behavioural hierarchy:
        # Verified purchases (up to 60 pts) > Deposits/preorders (up to 45 pts) > Price clicks (up to 25) > Hypothetical (capped at 45 total if no real behaviour!)
        real_pts = min(60.0, purchase_count * 12.0) + min(40.0, deposit_count * 8.0)
        click_pts = min(20.0, click_count * 2.0)
        hyp_pts = min(35.0, (hyp_count + interview_wtp) * 3.0)
        raw_wtp = real_pts + click_pts + hyp_pts
        # Hard honesty cap: hypothetical survey/interview interest ALONE can NEVER exceed 45/100
        if purchase_count == 0 and deposit_count == 0:
            raw_wtp = min(45.0, raw_wtp)
        # Penalize if stated buy rate at proposed price was explicitly < 35%
        low_buy = any(
            p.get("stated_would_buy_rate_pct") is not None and p["stated_would_buy_rate_pct"] < 35.0
            for p in pricing_analyses
        )
        if low_buy and purchase_count == 0:
            raw_wtp = min(raw_wtp, 25.0)
        wtp_conf = "high" if purchase_count >= 5 or deposit_count >= 8 else ("medium" if deposit_count >= 2 or purchase_count >= 1 else "low")
        d_wtp = _dim(
            score=raw_wtp,
            weight=VALIDATION_WEIGHTS["willingness_to_pay"],
            evidence_used=wtp_used,
            missing_information=wtp_missing,
            confidence=wtp_conf,
            explanation=(
                "Behaviour-weighted WTP: verified purchases and preorders carry primary weight; "
                "purely hypothetical survey/interview statements are strictly capped at 45/100."
            ),
        )

    # ------------------------------------------------------------------
    # 6. Feasibility (0.10)
    # ------------------------------------------------------------------
    feas_used: list[str] = []
    feas_missing: list[str] = []
    feas_fields = [
        ("technical_feasibility", "Technical feasibility"),
        ("operational_complexity", "Operational complexity"),
        ("supply_chain_requirements", "Supply-chain requirements"),
        ("regulatory_considerations", "Regulatory considerations"),
        ("estimated_development_cost", "Development cost estimate"),
        ("estimated_launch_timeline", "Launch timeline estimate"),
        ("distribution_requirements", "Distribution requirements"),
    ]
    filled_feas = 0
    verified_feas_facts = len(feas_doc.get("verified_facts") or [])
    for key, label in feas_fields:
        if feas_doc.get(key):
            filled_feas += 1
            feas_used.append(label)
        else:
            feas_missing.append(f"{label} not assessed.")
    if verified_feas_facts > 0:
        feas_used.append(f"{verified_feas_facts} verified feasibility fact(s)")
    else:
        feas_missing.append("Feasibility currently relies on user estimates without verified supplier/regulatory facts.")

    if filled_feas == 0 and verified_feas_facts == 0:
        d_feas = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["feasibility"],
            evidence_used=[],
            missing_information=feas_missing,
            confidence="insufficient_data",
            explanation="Insufficient feasibility data: technical, supply-chain, regulatory, and cost checks have not been entered.",
        )
    else:
        # Estimates alone cap at 65; verified facts unlock up to 100
        est_pts = min(65.0, (filled_feas / len(feas_fields)) * 65.0)
        fact_pts = min(35.0, verified_feas_facts * 12.0)
        f_conf = "high" if verified_feas_facts >= 3 and filled_feas >= 5 else ("medium" if filled_feas >= 4 else "low")
        d_feas = _dim(
            score=est_pts + fact_pts,
            weight=VALIDATION_WEIGHTS["feasibility"],
            evidence_used=feas_used,
            missing_information=feas_missing,
            confidence=f_conf,
            explanation="Separates user-entered planning estimates (capped at 65) from externally verified supplier/regulatory facts.",
        )

    # ------------------------------------------------------------------
    # 7. Evidence Quality (0.10)
    # ------------------------------------------------------------------
    total_real_items = (
        independent_obs_count
        + len(unique_participants)
        + total_survey_resps
        + total_real_waitlist
        + deposit_count
        + purchase_count
    )
    eq_used: list[str] = []
    eq_missing: list[str] = []
    if total_real_items == 0:
        d_quality = _dim(
            score=None,
            weight=VALIDATION_WEIGHTS["evidence_quality"],
            evidence_used=[],
            missing_information=["No independent customer or experimental evidence recorded yet."],
            confidence="insufficient_data",
            explanation="Insufficient evidence to assess sample quality, source independence, or behavioural rigour.",
        )
    else:
        eq_used.append(f"{total_real_items} independent evidence unit(s) across {max(1, source_div)} source(s)")
        uniqueness_ratio = (len(unique_participants) / len(interviews)) if interviews else 1.0
        vol_pts = min(35.0, total_real_items * 1.4)
        behaviour_pts = min(35.0, (purchase_count * 10.0) + (deposit_count * 7.0) + (total_real_waitlist * 2.0))
        indep_pts = min(30.0, (source_div * 6.0) + (uniqueness_ratio * 12.0))
        penalty = min(
            55.0,
            contradictions["critical_contradiction_count"] * 20.0
            + contradictions["contradicting_evidence_count"] * 5.0
            + len(contradictions["warnings"]) * 3.0,
        )
        eq_score = max(0.0, vol_pts + behaviour_pts + indep_pts - penalty)
        if contradictions["critical_contradiction_count"] > 0:
            eq_missing.append(f"{contradictions['critical_contradiction_count']} unresolved critical contradiction(s) penalize quality.")
        if contradictions["contradicting_evidence_count"] >= 2:
            eq_missing.append(f"{contradictions['contradicting_evidence_count']} contradicting evidence record(s) reduce confidence.")
        eq_conf = (
            "low"
            if contradictions["critical_contradiction_count"] > 0 or contradictions["contradicting_evidence_count"] >= 3
            else (
                "high"
                if total_real_items >= 20 and (purchase_count + deposit_count) >= 3 and contradictions["contradicting_evidence_count"] == 0
                else ("medium" if total_real_items >= 8 else "low")
            )
        )
        d_quality = _dim(
            score=eq_score,
            weight=VALIDATION_WEIGHTS["evidence_quality"],
            evidence_used=eq_used,
            missing_information=eq_missing,
            confidence=eq_conf,
            explanation="Reflects independent evidence volume, participant uniqueness, behavioural strength, and unresolved contradiction penalties.",
        )

    dimensions = {
        "problem_evidence": d_problem,
        "demand_evidence": d_demand,
        "solution_interest": d_solution,
        "competitive_differentiation": d_comp,
        "willingness_to_pay": d_wtp,
        "feasibility": d_feas,
        "evidence_quality": d_quality,
    }

    scored_dims = [d for d in dimensions.values() if d["score"] is not None]
    # Total score uses full 1.00 weight denominator so missing dimensions contribute 0 instead of inflating the average!
    if not scored_dims:
        total_score: float | None = None
        overall_conf = "insufficient_data"
    else:
        total_score = round(
            sum((d["score"] or 0.0) * d["weight"] for d in dimensions.values()), 1
        )
        if len(scored_dims) < 3 or total_real_items < 5 or contradictions["critical_contradiction_count"] > 0:
            overall_conf = "low"
        elif (
            len(scored_dims) >= 6
            and (purchase_count + deposit_count) >= 2
            and contradictions["contradicting_evidence_count"] == 0
        ):
            overall_conf = "high"
        else:
            overall_conf = "medium"

    # Recommend status conservatively (NEVER auto-promotes to VALIDATED without threshold verification)
    if total_score is None:
        recommended_status = "UNVALIDATED"
    elif contradictions["critical_contradiction_count"] > 0:
        recommended_status = "NEEDS_MORE_EVIDENCE"
    elif total_score < 30.0:
        recommended_status = "WEAK_EVIDENCE"
    elif total_score >= 72.0 and (purchase_count + deposit_count) >= 2 and len(scored_dims) >= 6:
        recommended_status = "PROMISING"  # Promotion to VALIDATED always requires explicit threshold & manual approval
    elif total_score >= 48.0:
        recommended_status = "PROMISING"
    else:
        recommended_status = "VALIDATING"

    # Compute transparent delta & change explanation vs prior assessment
    prior_score = prior_assessment.get("total_score") if prior_assessment else None
    if total_score is None:
        score_delta = None
        change_explanation = "Initial assessment: insufficient validation evidence recorded to compute a composite score."
    elif prior_score is None:
        score_delta = None
        change_explanation = f"Initial validation score computed at {total_score}/100 across {len(scored_dims)}/7 scored dimensions."
    else:
        score_delta = round(total_score - float(prior_score), 1)
        prior_dims = prior_assessment.get("dimensions") or {}
        movers = []
        for k, cur in dimensions.items():
            prev_s = (prior_dims.get(k) or {}).get("score")
            if cur["score"] != prev_s:
                movers.append(f"{k.replace('_', ' ')}: {prev_s} -> {cur['score']}")
        if movers:
            change_explanation = f"Score moved by {score_delta:+.1f} ({prior_score} -> {total_score}) driven by: {'; '.join(movers[:4])}."
        else:
            change_explanation = f"Score unchanged at {total_score}/100."

    evidence_counts = {
        "independent_observations": independent_obs_count,
        "unique_interview_participants": len(unique_participants),
        "total_interviews": len(interviews),
        "real_survey_responses": total_survey_resps,
        "real_landing_page_visitors": total_real_visits,
        "real_waitlist_signups": total_real_waitlist,
        "deposits_or_preorders": deposit_count,
        "verified_purchases": purchase_count,
        "completed_experiments": len(completed_exps),
        "scored_dimensions": len(scored_dims),
        "unresolved_critical_contradictions": contradictions["critical_contradiction_count"],
    }

    return {
        "total_score": total_score,
        "confidence_label": overall_conf,
        "recommended_status": recommended_status,
        "dimensions": dimensions,
        "contradictions_summary": contradictions,
        "score_delta": score_delta,
        "change_explanation": change_explanation,
        "evidence_counts": evidence_counts,
    }
