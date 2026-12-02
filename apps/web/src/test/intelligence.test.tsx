import React from "react";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import {
  DEMO_COMPETITORS,
  DEMO_OPPORTUNITIES,
  DEMO_PROBLEMS,
  DEMO_REPORTS,
  DEMO_TRENDS,
  filterOpportunities,
  filterProblems,
} from "@/lib/demo-data";
import { computeOpportunityScore, DEFAULT_SCORE_WEIGHTS } from "@/lib/scoring";
import { WorkspaceProvider } from "@/lib/workspace-context";
import { ProvenanceBanner } from "@/components/provenance-banner";
import { ScoreBreakdown } from "@/components/score-breakdown";

describe("Meridian Phase 1 Data Provenance & Honesty Rules", () => {
  it("labels every seeded demo record explicitly as demonstration data (never live verified)", () => {
    for (const p of DEMO_PROBLEMS) {
      expect(p.isDemo).toBe(true);
      expect(p.dataOrigin).toBe("demo_seed");
      expect(p.verificationStatus).toBe("demonstration");
      expect(p.rawMentionCount).toBeGreaterThanOrEqual(p.independentObservationCount);
      for (const obs of p.supportingObservations) {
        expect(obs.isDemo).toBe(true);
        expect(obs.verificationStatus).toBe("demonstration");
      }
    }

    for (const o of DEMO_OPPORTUNITIES) {
      expect(o.isDemo).toBe(true);
      expect(o.verificationStatus).toBe("demonstration");
      expect(o.explicitAssumptions.length).toBeGreaterThan(0);
    }

    for (const t of DEMO_TRENDS) {
      expect(t.isDemo).toBe(true);
      expect(t.verificationStatus).toBe("demonstration");
    }

    for (const c of DEMO_COMPETITORS) {
      expect(c.isDemo).toBe(true);
      expect(c.verificationStatus).toBe("demonstration");
    }

    for (const r of DEMO_REPORTS) {
      expect(r.isDemo).toBe(true);
      expect(r.verificationStatus).toBe("demonstration");
    }
  });

  it("renders an unmistakable DEMONSTRATION DATASET banner when Supabase is not configured", () => {
    render(
      <WorkspaceProvider>
        <ProvenanceBanner />
      </WorkspaceProvider>
    );
    const banner = screen.getByTestId("provenance-banner");
    expect(banner).toHaveTextContent(/DEMONSTRATION DATASET/i);
    expect(banner).toHaveTextContent(/never live verified/i);
  });
});

describe("Explainable 7-Dimension Opportunity Scoring", () => {
  it("computes deterministic weighted composite score and validates bounds", () => {
    const dims = {
      problemRecurrence: 90,
      evidenceQuality: 85,
      demandMomentum: 80,
      competitiveWhitespace: 75,
      commercialRelevance: 88,
      feasibility: 70,
      dataCoverage: 65,
    };
    const res = computeOpportunityScore(dims, {
      problemRecurrence: "r1",
      evidenceQuality: "r2",
      demandMomentum: "r3",
      competitiveWhitespace: "r4",
      commercialRelevance: "r5",
      feasibility: "r6",
      dataCoverage: "r7",
    });

    const expected = Number(
      (
        90 * DEFAULT_SCORE_WEIGHTS.problemRecurrence +
        85 * DEFAULT_SCORE_WEIGHTS.evidenceQuality +
        80 * DEFAULT_SCORE_WEIGHTS.demandMomentum +
        75 * DEFAULT_SCORE_WEIGHTS.competitiveWhitespace +
        88 * DEFAULT_SCORE_WEIGHTS.commercialRelevance +
        70 * DEFAULT_SCORE_WEIGHTS.feasibility +
        65 * DEFAULT_SCORE_WEIGHTS.dataCoverage
      ).toFixed(1)
    );

    expect(res.totalScore).toBe(expected);

    expect(() =>
      computeOpportunityScore(
        { ...dims, problemRecurrence: 120 },
        {
          problemRecurrence: "",
          evidenceQuality: "",
          demandMomentum: "",
          competitiveWhitespace: "",
          commercialRelevance: "",
          feasibility: "",
          dataCoverage: "",
        }
      )
    ).toThrow();
  });

  it("displays all 7 dimensions transparently in ScoreBreakdown", () => {
    render(<ScoreBreakdown score={DEMO_OPPORTUNITIES[0].score} />);
    expect(screen.getByText("Problem Recurrence")).toBeInTheDocument();
    expect(screen.getByText("Evidence Quality")).toBeInTheDocument();
    expect(screen.getByText("Demand Momentum")).toBeInTheDocument();
    expect(screen.getByText("Competitive Whitespace")).toBeInTheDocument();
    expect(screen.getByText("Commercial Relevance")).toBeInTheDocument();
    expect(screen.getByText("Feasibility")).toBeInTheDocument();
    expect(screen.getByText("Data Coverage")).toBeInTheDocument();
  });
});

describe("Multi-Facet Intelligence Filters", () => {
  it("filters consumer problems by industry, geography, and search query", () => {
    const beautyIndia = filterProblems(DEMO_PROBLEMS, {
      industry: "beauty-skincare",
      geography: "India",
    });
    expect(beautyIndia.length).toBeGreaterThanOrEqual(2);
    expect(beautyIndia.every((p) => p.industrySlug === "beauty-skincare")).toBe(true);

    const teeSearch = filterProblems(DEMO_PROBLEMS, { search: "sanforized" });
    expect(teeSearch.length).toBe(1);
    expect(teeSearch[0].id).toBe("prob-fash-01");

    const collarSearch = filterProblems(DEMO_PROBLEMS, { search: "collar" });
    expect(collarSearch.some((p) => p.id === "prob-fash-01")).toBe(true);
  });

  it("filters opportunities by industry and sorts descending by totalScore", () => {
    const fashionOpps = filterOpportunities(DEMO_OPPORTUNITIES, {
      industry: "fashion-streetwear",
    });
    expect(fashionOpps.length).toBeGreaterThanOrEqual(2);
    for (let i = 1; i < fashionOpps.length; i += 1) {
      expect(fashionOpps[i - 1].score.totalScore).toBeGreaterThanOrEqual(
        fashionOpps[i].score.totalScore
      );
    }
  });
});
