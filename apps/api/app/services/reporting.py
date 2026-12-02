"""Evidence-Backed Research Reports & Professional Server-Side PDF Export (Section 11)."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from fpdf import FPDF

from app.services.forecasting import compute_forecast_performance_summary
from app.services.opportunity_engine import build_integrated_opportunities
from app.services.repositories.base import Phase3Repository
from app.services.storage import SignalStore, utc_now_iso

ReportType = Literal[
    "weekly_intelligence",
    "trend_intelligence",
    "consumer_problem",
    "competitor_gap",
    "product_opportunity",
    "forecast_review",
    "custom_research",
    "opportunity_validation",
    "customer_research",
    "experiment_results",
    "willingness_to_pay",
    "market_validation_summary",
]

REPORT_TYPE_TITLES: dict[str, str] = {
    "weekly_intelligence": "Weekly Consumer Intelligence Brief",
    "trend_intelligence": "Trend & Demand-Stage Intelligence Report",
    "consumer_problem": "Consumer Problem & Friction Dossier",
    "competitor_gap": "Competitor Landscape & Market-Gap Report",
    "product_opportunity": "Product Opportunity Assessment Report",
    "forecast_review": "Forecast Ledger & Calibration Review",
    "custom_research": "Custom Evidence-Backed Research Report",
    "opportunity_validation": "Opportunity Validation Report",
    "customer_research": "Customer Research & Interview Report",
    "experiment_results": "Validation Experiment Results Report",
    "willingness_to_pay": "Willingness-to-Pay & Pricing Validation Report",
    "market_validation_summary": "Market Validation Executive Summary",
}


def _safe_latin1(text: str) -> str:
    """Convert Unicode punctuation cleanly for core Helvetica/Times PDF fonts without broken glyphs."""
    replacements = {
        "\u2014": " - ",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u20b9": "INR ",
        "\u00a0": " ",
    }
    out = str(text or "")
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out.encode("latin-1", errors="replace").decode("latin-1")


class CuepointPDF(FPDF):
    """Editorial research-publication PDF layout matching Cuepoint's design identity."""

    def __init__(self, report_title: str, report_date: str, is_demo: bool) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.report_title = _safe_latin1(report_title)
        self.report_date = _safe_latin1(report_date)
        self.is_demo = is_demo
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(18, 18, 18)

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(92, 100, 112)
        self.cell(100, 6, "CUEPOINT  |  EVIDENCE FOR WHAT'S NEXT", align="L")
        badge = "DEMONSTRATION DATA" if self.is_demo else "TENANT INTELLIGENCE REPORT"
        self.set_text_color(180, 83, 9) if self.is_demo else self.set_text_color(29, 78, 216)
        self.cell(0, 6, badge, align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(226, 223, 215)
        self.line(18, 24, 192, 24)
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_draw_color(226, 223, 215)
        self.line(18, self.get_y(), 192, self.get_y())
        self.set_font("Helvetica", "", 8)
        self.set_text_color(107, 114, 128)
        self.cell(110, 7, f"{self.report_title[:68]}  |  {self.report_date}", align="L")
        self.cell(0, 7, f"Page {self.page_no()} of {{nb}}", align="R")

    def section_heading(self, num: str, title: str) -> None:
        self.set_x(self.l_margin)
        self.ln(4)
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(29, 78, 216)
        self.cell(0, 5, f"{num}  //  {_safe_latin1(title).upper()}", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(226, 223, 215)
        self.line(18, self.get_y(), 192, self.get_y())
        self.ln(3)

    def body_para(self, text: str) -> None:
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(17, 20, 23)
        self.multi_cell(self.epw, 5.2, _safe_latin1(text), new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def draw_score_bar_chart(self, title: str, items: list[tuple[str, float]]) -> None:
        """Render a crisp vector bar chart directly on the PDF page (never broken/clipped)."""
        if not items:
            return
        needed_h = 14 + len(items) * 10
        if self.get_y() + needed_h > 272:
            self.add_page()
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(17, 20, 23)
        self.cell(0, 6, _safe_latin1(title), new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

        label_w = 78
        bar_max_w = 76
        for label, score in items[:6]:
            self.set_x(self.l_margin)
            y = self.get_y()
            self.set_font("Helvetica", "", 8.5)
            self.set_text_color(92, 100, 112)
            self.cell(label_w, 6, _safe_latin1(label[:40]), align="L")
            # Track background
            self.set_fill_color(243, 241, 236)
            self.rect(self.l_margin + label_w, y + 1, bar_max_w, 4, style="F")
            # Score bar (teal for >= 70, blue otherwise)
            bar_w = max(1.0, min(bar_max_w, (score / 100.0) * bar_max_w))
            if score >= 70:
                self.set_fill_color(15, 118, 110)
            else:
                self.set_fill_color(29, 78, 216)
            self.rect(self.l_margin + label_w, y + 1, bar_w, 4, style="F")
            self.set_x(self.l_margin + label_w + bar_max_w + 2)
            self.set_font("Helvetica", "B", 8.5)
            self.set_text_color(17, 20, 23)
            self.cell(0, 6, f"{score:.1f}/100", new_x="LMARGIN", new_y="NEXT")
            self.ln(1.5)
        self.ln(2)


def generate_intelligence_report(
    *,
    store: SignalStore,
    repo: Phase3Repository,
    tenant_id: str,
    user_id: str,
    report_type: ReportType = "weekly_intelligence",
    custom_title: str | None = None,
) -> dict[str, Any]:
    """Assemble an immutable evidence-backed report snapshot from actual tenant records."""
    observations = store.list_observations(tenant_id, limit=250)
    classifications = repo.list_classifications(tenant_id)
    demand_history = repo.list_demand_history(tenant_id)
    competitors = repo.list_competitor_offerings(tenant_id)
    market_gaps = repo.list_market_gaps(tenant_id)
    forecasts = repo.list_forecasts(tenant_id)
    forecast_perf = compute_forecast_performance_summary(repo, tenant_id)
    opportunities = build_integrated_opportunities(repo=repo, tenant_id=tenant_id)

    has_live_tenant_data = len(observations) > 0 or len(classifications) > 0
    is_demo = not has_live_tenant_data

    title = custom_title.strip() if custom_title and custom_title.strip() else REPORT_TYPE_TITLES[report_type]
    generated_at = utc_now_iso()
    distinct_sources = sorted({o["source_name"] for o in observations})

    if has_live_tenant_data:
        exec_summary = (
            f"This report synthesizes {len(observations)} persisted tenant observation(s) across "
            f"{len(distinct_sources)} source(s), {len(classifications)} classified consumer problem(s), "
            f"{len(market_gaps)} market-gap assessment(s), {len(opportunities)} opportunity brief(s), "
            f"and {len(forecasts)} recorded forecast(s)."
        )
        limitations = (
            "All derived insights are ANALYZED (not VALIDATED) until confirmed through primary customer validation. "
            f"Coverage is bounded by {len(observations)} stored observation(s) from {len(distinct_sources)} source(s)."
        )
    else:
        exec_summary = (
            "No persisted tenant observations exist yet for this workspace. This report transparently records "
            "the empty tenant baseline rather than inventing consumer quotes or market statistics."
        )
        limitations = (
            "DEMONSTRATION / EMPTY BASELINE: Upload a CSV dataset (/ingest) or sync a permitted RSS feed (/operations) "
            "and run Problem Classification to populate live tenant sections."
        )

    sections: list[dict[str, Any]] = []
    if classifications:
        sections.append(
            {
                "key": "consumer_problems",
                "title": "Consumer Problems & Classifications",
                "items": [
                    {
                        "id": c["id"],
                        "label": c["classification_label"],
                        "category": c["product_category"],
                        "problem": c["consumer_problem"],
                        "severity": c["severity"],
                        "frequency": c["frequency_count"],
                        "confidence": c["confidence_label"],
                        "commercial_relevance": c["commercial_relevance"],
                        "review_status": c["review_status"],
                    }
                    for c in classifications[:8]
                ],
            }
        )

    if demand_history:
        sections.append(
            {
                "key": "demand_stage_analysis",
                "title": "Longitudinal Demand-Stage Analysis",
                "items": [
                    {
                        "subject": d["subject_title"],
                        "current_stage": d["current_stage"],
                        "previous_stage": d["previous_stage"],
                        "volume": d["observation_volume"],
                        "explanation": d["explanation"],
                    }
                    for d in demand_history[:6]
                ],
            }
        )

    if competitors or market_gaps:
        sections.append(
            {
                "key": "competitor_and_gaps",
                "title": "Competitor Landscape & Market Gaps",
                "competitor_count": len(competitors),
                "items": [
                    {
                        "problem": g["problem_title"],
                        "gap_label": g["gap_label"],
                        "score": g["composite_gap_score"],
                        "explanation": g["explanation"],
                    }
                    for g in market_gaps[:6]
                ],
            }
        )

    if opportunities:
        sections.append(
            {
                "key": "product_opportunities",
                "title": "Product Opportunities & Recommended Actions",
                "items": [
                    {
                        "title": o["title"],
                        "score": o["score"]["total_score"],
                        "observed": o["observed"]["summary"],
                        "hypothesis": o["hypothesis"]["proposed_concept"],
                        "next_step": o["next_step"]["recommended_investigation"],
                    }
                    for o in opportunities[:6]
                ],
            }
        )

    if forecasts:
        sections.append(
            {
                "key": "forecasts",
                "title": "Forecast Ledger & Performance",
                "performance": forecast_perf,
                "items": [
                    {
                        "id": f["id"],
                        "subject": f["subject_title"],
                        "predicted_value": f["predicted_value"],
                        "direction": f["predicted_direction"],
                        "horizon_days": f["horizon_days"],
                        "status": f["evaluation_status"],
                        "model": f["model_name"],
                    }
                    for f in forecasts[:6]
                ],
            }
        )

    evidence_appendix = [
        {
            "id": o["id"],
            "source_name": o["source_name"],
            "source_type": o["source_type"],
            "date": (o.get("published_at") or o["collected_at"])[:10],
            "status": o["record_status"],
            "url": o.get("canonical_url") or o.get("original_url"),
            "excerpt": (o.get("normalized_content") or o["content"])[:220],
        }
        for o in observations[:15]
    ]

    content_payload = {
        "report_type": report_type,
        "generated_at": generated_at,
        "tenant_id": tenant_id,
        "is_demo": is_demo,
        "data_coverage": {
            "observations": len(observations),
            "distinct_sources": distinct_sources,
            "classifications": len(classifications),
            "competitors": len(competitors),
            "forecasts": len(forecasts),
        },
        "sections": sections,
        "evidence_appendix": evidence_appendix,
        "methodology": (
            "Cuepoint enforces strict separation between OBSERVED/IMPORTED source records, "
            "ANALYZED classifications/clusters, and VALIDATED commercial outcomes. "
            "No synthetic market sizes or fabricated quotes are generated."
        ),
    }

    obs_ids = [o["id"] for o in observations]
    snapshot_hash = hashlib.sha256(
        json.dumps(content_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    saved = repo.save_report(
        {
            "tenant_id": tenant_id,
            "created_by": user_id,
            "report_type": report_type,
            "title": title,
            "executive_summary": exec_summary,
            "content": content_payload,
            "evidence_count": len(observations),
            "limitations_note": limitations,
            "is_demo": is_demo,
            "status": "completed",
        },
        snapshot_payload=content_payload,
        observation_ids=obs_ids,
        snapshot_hash=snapshot_hash,
    )
    repo.write_audit_log(
        tenant_id=tenant_id,
        actor_id=user_id,
        action="generate_report",
        resource_type="research_report",
        resource_id=saved["id"],
        details={"report_type": report_type, "evidence_count": len(observations)},
    )
    return saved


def render_report_pdf(report: dict[str, Any]) -> bytes:
    """Render a persisted Cuepoint report snapshot into a clean, multi-page PDF document."""
    report_date = (report.get("generated_at") or utc_now_iso())[:10]
    is_demo = bool(report.get("is_demo"))
    pdf = CuepointPDF(report["title"], report_date, is_demo=is_demo)
    pdf.alias_nb_pages()
    pdf.add_page()

    # Cover Header Block
    pdf.set_fill_color(250, 248, 244)
    pdf.set_draw_color(226, 223, 215)
    pdf.rect(18, 18, 174, 42, style="DF")

    pdf.set_xy(24, 22)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(29, 78, 216)
    pdf.cell(100, 5, "CUEPOINT  |  CONSUMER & PRODUCT OPPORTUNITY INTELLIGENCE")

    pdf.set_font("Helvetica", "B", 8)
    if is_demo:
        pdf.set_text_color(180, 83, 9)
        pdf.cell(0, 5, "DEMONSTRATION / EMPTY BASELINE", align="R", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.set_text_color(15, 118, 110)
        pdf.cell(0, 5, "EVIDENCE-BACKED TENANT REPORT", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(24)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(17, 20, 23)
    pdf.multi_cell(162, 8, _safe_latin1(report["title"]))

    pdf.set_xy(24, 51)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(92, 100, 112)
    snap_short = (report.get("snapshot_hash") or "")[:12]
    pdf.cell(
        0,
        5,
        _safe_latin1(
            f"Report ID: {report['id']}  |  Generated: {report_date}  |  "
            f"Evidence Records: {report['evidence_count']}  |  Snapshot: {snap_short}"
        ),
    )

    pdf.set_y(66)

    # 01 Executive Summary
    pdf.section_heading("01", "Executive Summary")
    pdf.body_para(report["executive_summary"])

    content = report.get("content") or {}
    cov = content.get("data_coverage") or {}
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(92, 100, 112)
    sources_str = ", ".join(cov.get("distinct_sources") or []) or "None connected"
    pdf.multi_cell(
        pdf.epw,
        5,
        _safe_latin1(
            f"Data Coverage: {cov.get('observations', 0)} observation(s) | "
            f"{cov.get('classifications', 0)} classification(s) | "
            f"{cov.get('competitors', 0)} competitor offering(s) | "
            f"{cov.get('forecasts', 0)} forecast(s). Sources: {sources_str}."
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(2)

    # Render supported analytical sections
    sec_idx = 2
    for sec in content.get("sections") or []:
        pdf.section_heading(f"{sec_idx:02d}", sec["title"])
        sec_idx += 1

        if sec["key"] == "consumer_problems":
            chart_pts = [(it["label"], float(it["commercial_relevance"])) for it in sec["items"]]
            pdf.draw_score_bar_chart("Commercial Relevance by Classified Consumer Problem", chart_pts)
            for it in sec["items"]:
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", "B", 9.5)
                pdf.set_text_color(17, 20, 23)
                pdf.multi_cell(
                    pdf.epw,
                    5,
                    _safe_latin1(
                        f"* {it['label']} [{it['severity'].upper()} | {it['frequency']} obs | {it['confidence']}]"
                    ),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
                pdf.body_para(f"Category: {it['category']}. {it['problem']}")

        elif sec["key"] == "demand_stage_analysis":
            for it in sec["items"]:
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", "B", 9.5)
                pdf.set_text_color(15, 118, 110)
                pdf.multi_cell(
                    pdf.epw,
                    5,
                    _safe_latin1(f"* {it['subject']} -> {it['current_stage']}"),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
                pdf.body_para(it["explanation"])

        elif sec["key"] == "competitor_and_gaps":
            chart_pts = [(it["problem"], float(it["score"])) for it in sec["items"]]
            pdf.draw_score_bar_chart("Explainable Market-Gap Composite Scores", chart_pts)
            for it in sec["items"]:
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", "B", 9.5)
                pdf.set_text_color(17, 20, 23)
                pdf.multi_cell(
                    pdf.epw,
                    5,
                    _safe_latin1(f"* {it['problem']} [{it['gap_label']} | {it['score']}/100]"),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
                pdf.body_para(it["explanation"])

        elif sec["key"] == "product_opportunities":
            chart_pts = [(it["title"].replace("Opportunity: ", ""), float(it["score"])) for it in sec["items"]]
            pdf.draw_score_bar_chart("Integrated Opportunity Scores (7-Dimension Weighted)", chart_pts)
            for it in sec["items"]:
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", "B", 9.5)
                pdf.set_text_color(29, 78, 216)
                pdf.multi_cell(
                    pdf.epw,
                    5,
                    _safe_latin1(f"* {it['title']} (Score: {it['score']}/100)"),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
                pdf.body_para(
                    f"Observed: {it['observed']} | Hypothesis: {it['hypothesis']} | Next step: {it['next_step']}"
                )

        elif sec["key"] == "forecasts":
            perf = sec.get("performance") or {}
            pdf.body_para(
                f"Forecast Calibration Status: {perf.get('calibration_status')} - {perf.get('calibration_note', '')}"
            )
            for it in sec["items"]:
                pdf.body_para(
                    f"* [{it['id']}] {it['subject']} | Model: {it['model']} | Predicted: {it['predicted_value']} "
                    f"({it['direction']}, {it['horizon_days']}d) | Status: {it['status']}"
                )

    # Evidence Appendix
    appendix = content.get("evidence_appendix") or []
    if appendix:
        pdf.section_heading(f"{sec_idx:02d}", "Evidence Appendix & Citations")
        sec_idx += 1
        for ev in appendix[:12]:
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.set_text_color(92, 100, 112)
            pdf.cell(
                0,
                4.5,
                _safe_latin1(f"[{ev['id']}] {ev['source_name']} ({ev['status']})  |  {ev['date']}"),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(17, 20, 23)
            pdf.multi_cell(pdf.epw, 4.6, _safe_latin1(f"\"{ev['excerpt']}\""), new_x="LMARGIN", new_y="NEXT")
            if ev.get("url"):
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", "", 7.5)
                pdf.set_text_color(29, 78, 216)
                pdf.cell(0, 4, _safe_latin1(f"Source: {ev['url']}"), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1.5)

    # Methodology & Limitations
    pdf.section_heading(f"{sec_idx:02d}", "Methodology, Confidence & Limitations")
    pdf.body_para(content.get("methodology") or "")
    pdf.set_x(pdf.l_margin)
    pdf.set_fill_color(254, 243, 199)
    pdf.set_draw_color(180, 83, 9)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(180, 83, 9)
    pdf.multi_cell(pdf.epw, 5, _safe_latin1(f"LIMITATIONS: {report['limitations_note']}"), border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
