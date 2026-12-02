"""Contradictory Evidence & Confirmation-Bias Detection Engine ('What could prove this wrong?')."""
from __future__ import annotations

from collections import Counter
from typing import Any


def detect_contradictions_and_bias(
    *,
    project: dict[str, Any],
    experiments: list[dict[str, Any]],
    interviews: list[dict[str, Any]],
    surveys_analytics: list[dict[str, Any]],
    landing_pages: list[dict[str, Any]],
    pricing_analyses: list[dict[str, Any]],
    evidence_links: list[dict[str, Any]],
) -> dict[str, Any]:
    """Identify disconfirming evidence, sample biases, and weak-signal traps."""
    warnings: list[dict[str, Any]] = []
    suggested_followups: list[str] = []

    # 1. Explicit contradicting evidence & unresolved critical contradictions
    contradicting_links = [e for e in evidence_links if e["stance"] == "contradicting"]
    unresolved_critical = [
        e for e in contradicting_links if e.get("is_critical_contradiction") and not e.get("resolved")
    ]
    alt_explanations = [e for e in evidence_links if e["stance"] == "alternative_explanation"]

    if unresolved_critical:
        warnings.append({
            "code": "UNRESOLVED_CRITICAL_CONTRADICTION",
            "severity": "critical",
            "title": f"{len(unresolved_critical)} unresolved critical contradiction(s) block validation",
            "explanation": "Direct disconfirming evidence contradicts a core problem, demand, or WTP assumption and has not been resolved.",
            "evidence_ids": [e["id"] for e in unresolved_critical],
        })
        suggested_followups.append(
            "Run a targeted disconfirming experiment or follow-up interview specifically investigating each unresolved critical contradiction."
        )

    # 2. Failed experiments
    failed_exps = [
        ex for ex in experiments
        if any(r.get("passed_success_criteria") is False for r in ex.get("results", []))
    ]
    if failed_exps:
        warnings.append({
            "code": "FAILED_EXPERIMENT_OUTCOME",
            "severity": "high",
            "title": f"{len(failed_exps)} experiment(s) failed pre-defined success criteria",
            "explanation": "Recorded experimental outcomes did not meet the pre-committed success criteria.",
            "evidence_ids": [ex["id"] for ex in failed_exps],
        })
        suggested_followups.append(
            "Review failed experiment failure criteria before running additional tests; revise the solution hypothesis or reject the opportunity."
        )

    # 3. Duplicate / repeat interview participants & small interview sample
    unique_participants = {iv["participant_id"] for iv in interviews}
    repeat_interviews = [iv for iv in interviews if iv.get("is_repeat_participant")]
    contradicting_interviews = [iv for iv in interviews if iv.get("contradicts_hypothesis")]
    if repeat_interviews:
        warnings.append({
            "code": "DUPLICATE_PARTICIPANT_BIAS",
            "severity": "medium",
            "title": "Repeat participant interviews detected — deduplicated in scoring",
            "explanation": f"{len(interviews)} interviews represent {len(unique_participants)} unique participant(s). Repeated statements from one person cannot be counted as independent validation.",
            "evidence_ids": [iv["id"] for iv in repeat_interviews],
        })
    if 0 < len(unique_participants) < 5:
        warnings.append({
            "code": "SMALL_INTERVIEW_SAMPLE",
            "severity": "medium",
            "title": f"Small interview sample ({len(unique_participants)} unique participants)",
            "explanation": "Fewer than 5 independent customer interviews cannot confirm broad segment pain.",
            "evidence_ids": [],
        })
        suggested_followups.append(
            f"Conduct at least {5 - len(unique_participants)} additional neutral interviews with independent participants."
        )
    if contradicting_interviews:
        warnings.append({
            "code": "INTERVIEW_HYPOTHESIS_CONTRADICTION",
            "severity": "high",
            "title": f"{len(contradicting_interviews)} interview(s) contradicted the opportunity hypothesis",
            "explanation": "Participants reported low pain, satisfaction with existing workarounds, or unwillingness to switch.",
            "evidence_ids": [iv["id"] for iv in contradicting_interviews],
        })

    # 4. Leading interview questions flagged
    leading_qas = [
        qa["id"]
        for iv in interviews
        for qa in iv.get("responses", [])
        if qa.get("is_leading_flagged")
    ]
    if leading_qas:
        warnings.append({
            "code": "LEADING_INTERVIEW_QUESTIONS",
            "severity": "medium",
            "title": f"{len(leading_qas)} leading interview question(s) detected",
            "explanation": "Leading phrasing ('would you love...', 'don't you agree...') introduces confirmation bias and inflates false positives.",
            "evidence_ids": leading_qas,
        })
        suggested_followups.append("Replace leading prompts with past-behaviour interview templates.")

    # 5. Segment overrepresentation bias
    seg_counts = Counter(iv.get("participant_segment") or "Unspecified" for iv in interviews)
    if len(interviews) >= 4 and seg_counts:
        top_seg, top_cnt = seg_counts.most_common(1)[0]
        if top_cnt / len(interviews) >= 0.85:
            warnings.append({
                "code": "SEGMENT_OVERREPRESENTATION",
                "severity": "medium",
                "title": f"Audience overrepresentation ({round(top_cnt / len(interviews) * 100)}% in '{top_seg}')",
                "explanation": "Interview evidence is heavily concentrated in one sub-segment; results may not generalize to adjacent buyers.",
                "evidence_ids": [],
            })

    # 6. Repeated non-independent source links
    non_independent = [e for e in evidence_links if not e.get("is_independent", True)]
    if non_independent:
        warnings.append({
            "code": "NON_INDEPENDENT_SOURCES",
            "severity": "medium",
            "title": f"{len(non_independent)} non-independent or duplicate source item(s) excluded from independent counts",
            "explanation": "Reposts or repeated entries from a single source do not strengthen validation confidence.",
            "evidence_ids": [e["id"] for e in non_independent],
        })

    # 7. High landing-page interest but low conversion
    for lp in landing_pages:
        stats = lp.get("stats") or {}
        uv = int(stats.get("unique_visitors", 0))
        wl = int(stats.get("waitlist_registrations", 0))
        conv = float(stats.get("conversion_rate_pct", 0.0))
        if uv >= 20 and conv < 3.0:
            warnings.append({
                "code": "HIGH_INTEREST_LOW_CONVERSION",
                "severity": "high",
                "title": f"Low landing-page conversion ({conv}% across {uv} unique visitors)",
                "explanation": f"Landing page '{lp['headline']}' attracted {uv} visitors but only {wl} waitlist signup(s), suggesting weak value-proposition pull.",
                "evidence_ids": [lp["id"]],
            })
            suggested_followups.append(
                "A/B test a revised value proposition or run follow-up interviews to identify why visitors did not join the waitlist."
            )

    # 8. High problem frequency / positive sentiment without WTP or low WTP
    total_pricing_responses = sum(p.get("total_responses", 0) for p in pricing_analyses)
    has_real_purchase = any(p.get("has_actual_purchase_behaviour") for p in pricing_analyses)
    low_wtp_tests = [
        p for p in pricing_analyses
        if p.get("stated_would_buy_rate_pct") is not None and p["stated_would_buy_rate_pct"] < 35.0
    ]
    if low_wtp_tests:
        warnings.append({
            "code": "HIGH_PROBLEM_LOW_WTP",
            "severity": "high",
            "title": "Low willingness to pay at proposed price point",
            "explanation": "Fewer than 35% of respondents indicated they would buy at the tested price, even where the underlying problem exists.",
            "evidence_ids": [p["pricing_experiment_id"] for p in low_wtp_tests],
        })
        suggested_followups.append(
            "Test lower price tiers (Gabor-Granger) or strengthen tangible differentiation before committing capital."
        )
    elif (len(interviews) >= 3 or len(evidence_links) >= 3) and total_pricing_responses == 0:
        warnings.append({
            "code": "POSITIVE_SENTIMENT_WITHOUT_WTP",
            "severity": "medium",
            "title": "Problem interest recorded without willingness-to-pay evidence",
            "explanation": "Consumer complaints or positive sentiment never prove willingness to pay. No pricing or deposit test has been recorded yet.",
            "evidence_ids": [],
        })
        suggested_followups.append(
            "Create a Van Westendorp, Gabor-Granger, or refundable deposit test to verify real price tolerance."
        )
    elif total_pricing_responses > 0 and not has_real_purchase:
        warnings.append({
            "code": "HYPOTHETICAL_WTP_ONLY",
            "severity": "medium",
            "title": "WTP evidence is purely hypothetical (no deposits, preorders, or purchases)",
            "explanation": "Stated survey/interview willingness-to-pay consistently overstates actual checkout conversion.",
            "evidence_ids": [p["pricing_experiment_id"] for p in pricing_analyses],
        })
        suggested_followups.append(
            "Run a real landing-page price test or refundable preorder/deposit test to move beyond hypothetical survey claims."
        )

    # 9. Survey small sample / contradictions
    for sa in surveys_analytics:
        if 0 < sa.get("total_responses", 0) < 15:
            warnings.append({
                "code": "SMALL_SURVEY_SAMPLE",
                "severity": "low",
                "title": f"Survey '{sa['title']}' has a small sample (n={sa['total_responses']})",
                "explanation": "Small convenience samples are directional and cannot represent an entire market.",
                "evidence_ids": [sa["survey_id"]],
            })
        if sa.get("contradictory_text_signals", 0) > 0:
            warnings.append({
                "code": "CONTRADICTORY_SURVEY_RESPONSES",
                "severity": "medium",
                "title": f"{sa['contradictory_text_signals']} contradictory open-text response(s) in '{sa['title']}'",
                "explanation": "Respondents expressed disbelief, price resistance, or satisfaction with existing solutions.",
                "evidence_ids": [sa["survey_id"]],
            })

    # 10. Competitive blind spot check
    comp = project.get("competitive_validation") or {}
    if not comp.get("direct_competitors") and not comp.get("indirect_alternatives"):
        warnings.append({
            "code": "COMPETITIVE_BLIND_SPOT",
            "severity": "medium",
            "title": "No verified competitors or workarounds logged yet",
            "explanation": "Never treat a market as uncontested simply because competitors have not been catalogued yet.",
            "evidence_ids": [],
        })
        suggested_followups.append("Log at least 2 direct competitors or current customer workarounds with observed pricing.")

    if not suggested_followups:
        suggested_followups.append(
            "Continue testing edge-case objections and verify repeat conversion across an independent customer cohort."
        )

    return {
        "total_warnings": len(warnings),
        "critical_contradiction_count": len(unresolved_critical),
        "contradicting_evidence_count": len(contradicting_links) + len(contradicting_interviews),
        "alternative_explanation_count": len(alt_explanations),
        "warnings": warnings,
        "what_could_prove_wrong": [w["title"] for w in warnings[:6]],
        "suggested_follow_up_experiments": list(dict.fromkeys(suggested_followups)),
    }
