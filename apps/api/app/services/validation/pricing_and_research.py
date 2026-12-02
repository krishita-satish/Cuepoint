"""Pricing/WTP Analytics (Van Westendorp, Gabor-Granger), Survey Analytics, Interview Templates & CSV I/O.

Strictly separates hypothetical survey responses from observed purchasing behaviour
and blocks accidental payment-card numbers from ever being stored.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from statistics import median
from typing import Any

from app.core.security import redact_secrets, sanitize_untrusted_evidence
from app.services.csv_ingestion import decode_csv_bytes

# Leading question heuristics so researchers avoid confirmation bias in interviews
_LEADING_PATTERNS = [
    re.compile(r"\bwould\s+you\s+(love|like|definitely)\s+to\s+(use|buy)\b", re.IGNORECASE),
    re.compile(r"\bdon'?t\s+you\s+(think|agree)\b", re.IGNORECASE),
    re.compile(r"\bwouldn'?t\s+it\s+be\s+(great|amazing|better)\b", re.IGNORECASE),
    re.compile(r"\bhow\s+much\s+better\s+is\s+our\b", re.IGNORECASE),
]

# Detect accidental 13-19 digit card numbers to enforce zero card storage
_CARD_LIKE_RE = re.compile(r"(?<!\d)(?:\d[ -]*?){13,19}(?!\d)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def sanitize_and_mask_text(text: str | None, max_chars: int = 400) -> tuple[str, bool]:
    """Neutralize prompt injections, redact secrets/DSNs, and mask email PII for reports & RAG."""
    cleaned, inj = sanitize_untrusted_evidence(text or "", max_chars=max_chars)
    cleaned = redact_secrets(cleaned)
    cleaned = _EMAIL_RE.sub("[EMAIL_REDACTED]", cleaned)
    return cleaned, inj


def export_survey_responses_csv(survey: dict[str, Any], responses: list[dict[str, Any]]) -> str:
    """Export privacy-minimized survey responses (anonymized hashes, never raw IPs/emails)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    questions = survey.get("questions", [])
    writer.writerow(
        ["submission_id", "respondent_hash", "segment", "completed", "is_demo", "submitted_at"]
        + [q["prompt"] for q in questions]
    )
    for r in responses:
        ans = r.get("answers") or {}
        row = [
            r["id"],
            r["respondent_hash"],
            r.get("segment") or "",
            "true" if r.get("completed", True) else "false",
            "true" if r.get("is_demo") else "false",
            r.get("submitted_at") or "",
        ]
        for q in questions:
            val = ans.get(q["id"], "")
            if isinstance(val, list):
                val = "; ".join(str(x) for x in val)
            safe_val, _ = sanitize_and_mask_text(str(val), max_chars=500)
            row.append(safe_val)
        writer.writerow(row)
    return buf.getvalue()


def contains_payment_card_pattern(text: str | None) -> bool:
    """Return True if input text looks like a raw credit/debit card number (Luhn-checked)."""
    if not text:
        return False
    for match in _CARD_LIKE_RE.finditer(text):
        digits = [int(ch) for ch in match.group(0) if ch.isdigit()]
        if 13 <= len(digits) <= 19:
            # Luhn checksum verification
            total = 0
            parity = len(digits) % 2
            for idx, d in enumerate(digits):
                if idx % 2 == parity:
                    d *= 2
                    if d > 9:
                        d -= 9
                total += d
            if total % 10 == 0:
                return True
    return False


def assert_no_payment_card_data(payload: Any) -> None:
    if isinstance(payload, str):
        if contains_payment_card_pattern(payload):
            raise ValueError(
                "Payment card numbers cannot be submitted or stored in Cuepoint Validation Lab. "
                "Use an external compliant payment provider for real payment processing."
            )
    elif isinstance(payload, dict):
        for v in payload.values():
            assert_no_payment_card_data(v)
    elif isinstance(payload, list):
        for item in payload:
            assert_no_payment_card_data(item)


def hash_privacy_identifier(raw_value: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{raw_value.strip().lower()}".encode("utf-8")).hexdigest()[:24]


def check_leading_question(question_text: str) -> bool:
    return any(p.search(question_text or "") for p in _LEADING_PATTERNS)


def build_interview_templates(consumer_problem: str, product_category: str | None = None) -> list[dict[str, Any]]:
    cat = product_category or "this category"
    prob = (consumer_problem or "this problem").strip().rstrip(".")
    return [
        {
            "template_id": "problem_discovery_neutral",
            "title": "Neutral Problem & Workaround Discovery",
            "description": "Past-behaviour questions focused on actual lived friction rather than hypothetical enthusiasm.",
            "questions": [
                f"Tell me about the last time you experienced: {prob}.",
                "What did you do right after it happened to deal with it?",
                f"Which existing {cat} products have you tried, and what specifically frustrated you about them?",
                "How frequently does this happen in a typical month?",
                "Have you already spent money trying to fix or work around this? How much and on what?",
                "What would have to be true for you to switch away from what you currently use?",
                "What would prevent you from trying or purchasing a new solution?",
            ],
        },
        {
            "template_id": "switching_and_wtp",
            "title": "Switching Friction & Willingness-to-Pay Probe",
            "description": "Tests concrete switching costs, proof points, and real budget behaviour without leading prompts.",
            "questions": [
                "Walk me through the last purchase you made in this category—what made you choose that brand?",
                "Where did your current alternative fall short within the first 30 days?",
                "If a new brand claimed to solve this, what proof would you require before spending money?",
                "At what price would you hesitate or feel the product is too expensive for the benefit?",
                "At what price would a product in this category feel suspiciously cheap or low-quality?",
                "What other priorities are currently competing for this same budget?",
            ],
        },
    ]


def export_interviews_csv(interviews: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "participant_code", "participant_alias", "segment", "geography", "interview_date",
        "objective", "pain_points", "existing_solutions", "unmet_needs",
        "purchase_behaviour", "explicit_wtp_statement", "wtp_amount", "wtp_currency",
        "contradicts_hypothesis", "notes",
    ])
    for iv in interviews:
        writer.writerow([
            iv.get("participant_code", ""),
            iv.get("participant_alias", ""),
            iv.get("participant_segment", ""),
            iv.get("participant_geography", ""),
            iv.get("interview_date", ""),
            iv.get("objective", ""),
            "; ".join(iv.get("pain_points", [])),
            "; ".join(iv.get("existing_solutions", [])),
            "; ".join(iv.get("unmet_needs", [])),
            iv.get("purchase_behaviour") or "",
            iv.get("explicit_wtp_statement") or "",
            "" if iv.get("wtp_amount") is None else iv["wtp_amount"],
            iv.get("wtp_currency") or "USD",
            "true" if iv.get("contradicts_hypothesis") else "false",
            iv.get("notes", ""),
        ])
    return buf.getvalue()


def parse_interviews_csv(raw_bytes: bytes, max_rows: int = 5000) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not raw_bytes or not raw_bytes.strip():
        raise ValueError("Uploaded CSV file is empty.")
    text, _enc = decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")
    valid: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for idx, row in enumerate(reader, start=2):
        if idx - 1 > max_rows:
            raise ValueError(f"CSV exceeds maximum allowed row limit ({max_rows}).")
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
        code = norm.get("participant_code") or norm.get("participant") or f"P-{idx}"
        segment = norm.get("segment") or norm.get("participant_segment") or "Unspecified"
        objective = norm.get("objective") or "Customer problem discovery"
        notes = norm.get("notes") or norm.get("summary") or ""
        if not notes and not norm.get("pain_points"):
            errors.append({"row": idx, "error": "Row must include either notes or pain_points."})
            continue
        try:
            assert_no_payment_card_data(norm)
        except ValueError as exc:
            errors.append({"row": idx, "error": str(exc)})
            continue
        wtp_raw = norm.get("wtp_amount", "")
        wtp_val: float | None = None
        if wtp_raw:
            try:
                wtp_val = float(wtp_raw)
            except ValueError:
                errors.append({"row": idx, "error": f"Invalid numeric wtp_amount '{wtp_raw}'."})
                continue
        valid.append({
            "participant_code": code[:64],
            "display_alias": norm.get("participant_alias") or code[:64],
            "segment": segment[:100],
            "geography": norm.get("geography") or "Unspecified",
            "interview_date": norm.get("interview_date") or None,
            "objective": objective[:240],
            "notes": notes[:3000],
            "pain_points": [s.strip() for s in norm.get("pain_points", "").split(";") if s.strip()],
            "existing_solutions": [s.strip() for s in norm.get("existing_solutions", "").split(";") if s.strip()],
            "unmet_needs": [s.strip() for s in norm.get("unmet_needs", "").split(";") if s.strip()],
            "purchase_behaviour": norm.get("purchase_behaviour") or None,
            "explicit_wtp_statement": norm.get("explicit_wtp_statement") or None,
            "wtp_amount": wtp_val,
            "wtp_currency": norm.get("wtp_currency") or "USD",
            "contradicts_hypothesis": norm.get("contradicts_hypothesis", "").lower() in ("1", "true", "yes"),
        })
    return valid, errors


def parse_campaign_analytics_csv(raw_bytes: bytes, max_rows: int = 2000) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Import external landing-page campaign analytics (visits, clicks, signups by traffic_source)."""
    if not raw_bytes or not raw_bytes.strip():
        raise ValueError("Uploaded campaign CSV file is empty.")
    text, _enc = decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("Campaign CSV file has no header row.")
    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for idx, row in enumerate(reader, start=2):
        if idx - 1 > max_rows:
            raise ValueError(f"Campaign CSV exceeds maximum allowed row limit ({max_rows}).")
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
        src = norm.get("traffic_source") or norm.get("source") or "external_campaign"
        try:
            visits = max(0, int(norm.get("visits") or norm.get("page_visits") or 0))
            clicks = max(0, int(norm.get("cta_clicks") or norm.get("clicks") or 0))
            signups = max(0, int(norm.get("waitlist_signups") or norm.get("signups") or 0))
        except ValueError as exc:
            errors.append({"row": idx, "error": f"Non-integer count: {exc}"})
            continue
        if visits == 0 and clicks == 0 and signups == 0:
            errors.append({"row": idx, "error": "Row has zero visits, clicks, and signups."})
            continue
        records.append({"traffic_source": src[:80], "visits": visits, "cta_clicks": clicks, "signups": signups})
    return records, errors


# ----------------------------------------------------------------------
# Pricing & Willingness-to-Pay Analytics (Van Westendorp + Gabor-Granger)
# ----------------------------------------------------------------------
def analyze_pricing_experiment(
    experiment: dict[str, Any], responses: list[dict[str, Any]]
) -> dict[str, Any]:
    total = len(responses)
    hypothetical = [r for r in responses if r["behaviour_type"] in ("hypothetical_survey", "stated_interview_wtp")]
    behavioural_clicks = [r for r in responses if r["behaviour_type"] == "landing_page_click"]
    deposits = [r for r in responses if r["behaviour_type"] == "deposit_or_preorder"]
    purchases = [r for r in responses if r["behaviour_type"] == "verified_purchase"]

    proposed = float(experiment["proposed_price"])
    currency = experiment.get("currency", "USD")

    # Van Westendorp analysis when 4 price-sensitivity points are present
    vw_rows = [
        r for r in responses
        if r.get("vw_too_cheap") is not None
        and r.get("vw_bargain") is not None
        and r.get("vw_expensive") is not None
        and r.get("vw_too_expensive") is not None
    ]
    van_westendorp: dict[str, Any] | None = None
    if vw_rows:
        too_cheap = [float(r["vw_too_cheap"]) for r in vw_rows]
        bargain = [float(r["vw_bargain"]) for r in vw_rows]
        expensive = [float(r["vw_expensive"]) for r in vw_rows]
        too_expensive = [float(r["vw_too_expensive"]) for r in vw_rows]
        pmc = round(median(too_cheap), 2)
        pme = round(median(too_expensive), 2)
        opp = round(median([(tc + te) / 2.0 for tc, te in zip(too_cheap, too_expensive)]), 2)
        idp = round(median([(b + e) / 2.0 for b, e in zip(bargain, expensive)]), 2)
        van_westendorp = {
            "sample_size": len(vw_rows),
            "point_of_marginal_cheapness": pmc,
            "point_of_marginal_expensiveness": pme,
            "optimal_price_point": opp,
            "indifference_price_point": idp,
            "acceptable_price_range": [min(pmc, pme), max(pmc, pme)],
            "proposed_price_within_range": min(pmc, pme) <= proposed <= max(pmc, pme),
            "warning": (
                f"Small sample (n={len(vw_rows)}). Van Westendorp responses are hypothetical survey statements, not verified purchases."
                if len(vw_rows) < 20
                else "Van Westendorp estimates reflect stated price perceptions; corroborate with deposit or checkout tests."
            ),
        }

    # Gabor-Granger demand & revenue-index curve across tested price points
    gg_by_price: dict[float, dict[str, int]] = defaultdict(lambda: {"tested": 0, "would_buy": 0})
    for r in responses:
        if r.get("tested_price") is not None and r.get("would_buy") is not None:
            p = round(float(r["tested_price"]), 2)
            gg_by_price[p]["tested"] += 1
            if r["would_buy"]:
                gg_by_price[p]["would_buy"] += 1
    gabor_granger: list[dict[str, Any]] = []
    for price in sorted(gg_by_price.keys()):
        st = gg_by_price[price]
        pct = round((st["would_buy"] / st["tested"]) * 100.0, 1) if st["tested"] else 0.0
        gabor_granger.append({
            "price": price,
            "sample_size": st["tested"],
            "would_buy_count": st["would_buy"],
            "demand_pct": pct,
            "expected_revenue_index": round(price * (pct / 100.0), 2),
        })

    # Overall stated acceptance rate at or above proposed price
    tested_buy_rows = [r for r in responses if r.get("would_buy") is not None]
    stated_buy_rate = (
        round((sum(1 for r in tested_buy_rows if r["would_buy"]) / len(tested_buy_rows)) * 100.0, 1)
        if tested_buy_rows
        else None
    )

    real_revenue_total = round(
        sum(float(r.get("actual_amount_paid") or 0.0) for r in deposits + purchases), 2
    )

    limitations: list[str] = []
    if total == 0:
        limitations.append("No pricing responses recorded yet (INSUFFICIENT_DATA).")
    elif len(deposits) == 0 and len(purchases) == 0:
        limitations.append(
            "Only hypothetical stated willingness-to-pay or click evidence exists. "
            "Survey interest does NOT prove actual willingness to pay."
        )
    if 0 < total < 15:
        limitations.append(f"Small pricing sample (n={total}); treat price elasticity estimates as directional only.")

    return {
        "pricing_experiment_id": experiment["id"],
        "method": experiment["method"],
        "proposed_price": proposed,
        "currency": currency,
        "total_responses": total,
        "evidence_breakdown": {
            "hypothetical_stated_count": len(hypothetical),
            "landing_page_price_clicks": len(behavioural_clicks),
            "deposits_or_preorders": len(deposits),
            "verified_purchases": len(purchases),
            "verified_revenue_recorded": real_revenue_total,
        },
        "stated_would_buy_rate_pct": stated_buy_rate,
        "van_westendorp": van_westendorp,
        "gabor_granger_curve": gabor_granger,
        "has_actual_purchase_behaviour": (len(deposits) + len(purchases)) > 0,
        "limitations": limitations,
    }


# ----------------------------------------------------------------------
# Survey Analytics Engine (Honest Sample Size & Contradiction Tracking)
# ----------------------------------------------------------------------
def analyze_survey(survey: dict[str, Any], responses: list[dict[str, Any]]) -> dict[str, Any]:
    real_responses = [r for r in responses if not r.get("is_demo")]
    demo_responses = [r for r in responses if r.get("is_demo")]
    total = len(real_responses)
    completed = sum(1 for r in real_responses if r.get("completed", True))
    completion_rate = round((completed / total) * 100.0, 1) if total > 0 else 0.0

    # Segment breakdown
    seg_counts = Counter((r.get("segment") or "Unspecified") for r in real_responses)
    unique_respondents = len({r["respondent_hash"] for r in real_responses})

    question_analytics: list[dict[str, Any]] = []
    price_values: list[float] = []
    text_snippets: list[str] = []
    contradictory_count = 0

    for q in survey.get("questions", []):
        qid = q["id"]
        qtype = q["question_type"]
        vals = [r["answers"].get(qid) for r in real_responses if qid in (r.get("answers") or {}) and r["answers"].get(qid) not in (None, "", [])]
        summary: dict[str, Any] = {
            "question_id": qid,
            "prompt": q["prompt"],
            "question_type": qtype,
            "response_count": len(vals),
            "distribution": {},
        }
        if qtype in ("single_choice", "multiple_choice"):
            summary["distribution"] = dict(Counter(str(v) for v in vals))
        elif qtype == "multiple_select":
            flat = [str(item) for v in vals for item in (v if isinstance(v, list) else [v])]
            summary["distribution"] = dict(Counter(flat))
        elif qtype in ("rating_scale", "numeric", "price_selection"):
            nums = []
            for v in vals:
                try:
                    nums.append(float(v))
                except (TypeError, ValueError):
                    pass
            if nums:
                summary["mean"] = round(sum(nums) / len(nums), 2)
                summary["median"] = round(median(nums), 2)
                summary["min"] = min(nums)
                summary["max"] = max(nums)
                if qtype == "price_selection":
                    price_values.extend(nums)
        elif qtype == "ranking":
            rank_totals: dict[str, list[int]] = defaultdict(list)
            for v in vals:
                if isinstance(v, list):
                    for pos, opt in enumerate(v, start=1):
                        rank_totals[str(opt)].append(pos)
            summary["distribution"] = {
                opt: round(sum(ps) / len(ps), 2) for opt, ps in rank_totals.items()
            }
        else:
            for v in vals:
                s = str(v).strip()
                if s:
                    text_snippets.append(s)
                    if any(w in s.lower() for w in ("would not buy", "wouldn't pay", "not a problem", "already happy", "too expensive", "don't need")):
                        contradictory_count += 1
            summary["sample_excerpts"] = [str(v)[:200] for v in vals[:8]]
        question_analytics.append(summary)

    limitations: list[str] = []
    if total == 0:
        limitations.append("Zero real responses collected yet. Do not extrapolate from an empty survey.")
    elif total < 15:
        limitations.append(
            f"Small sample size (n={total}, target={survey.get('target_responses', 30)}). "
            "Never treat a small or convenience sample as representative of the full market."
        )
    if unique_respondents < total:
        limitations.append(
            f"Duplicate respondent hashes detected ({total} submissions from {unique_respondents} unique hashes)."
        )
    if total >= 3 and seg_counts:
        top_seg, top_cnt = seg_counts.most_common(1)[0]
        if (top_cnt / total) >= 0.8:
            limitations.append(
                f"Segment concentration warning: {round((top_cnt / total) * 100)}% of responses come from '{top_seg}'."
            )

    return {
        "survey_id": survey["id"],
        "title": survey["title"],
        "status": survey["status"],
        "total_responses": total,
        "unique_respondents": unique_respondents,
        "demo_responses_excluded": len(demo_responses),
        "target_responses": survey.get("target_responses", 30),
        "completion_rate_pct": completion_rate,
        "segment_breakdown": dict(seg_counts),
        "price_sensitivity_summary": (
            {
                "sample_size": len(price_values),
                "median_selected_price": round(median(price_values), 2),
                "min_price": min(price_values),
                "max_price": max(price_values),
                "note": "Stated survey price selection is hypothetical — validate with deposit or purchase behaviour.",
            }
            if price_values
            else None
        ),
        "contradictory_text_signals": contradictory_count,
        "question_analytics": question_analytics,
        "limitations": limitations,
    }
