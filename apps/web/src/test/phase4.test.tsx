import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { WorkspaceProvider } from "@/lib/workspace-context";
import ValidationLabPage from "@/app/validation/page";
import OpportunityValidationWorkspacePage from "@/app/validation/[opportunityId]/page";
import ValidationPricingPage from "@/app/validation/[opportunityId]/pricing/page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/validation/opp-01",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useParams: () => ({ opportunityId: "opp-01" }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const MOCK_WORKSPACE = {
  project: {
    id: "vprj-1",
    tenant_id: "demo-org-01",
    opportunity_id: "opp-01",
    classification_id: null,
    title: "Humid-Lock Serum SPF 50",
    consumer_problem: "Sunscreen pills over serums in humid weather.",
    target_segment: "Daily SPF Users",
    proposed_solution: "Polymer-free clear gel SPF 50",
    product_category: "Sunscreens & Daily SPF",
    industry_category: "Beauty & Skincare",
    opportunity_score: 82.4,
    demand_stage: "ACCELERATING",
    validation_status: "VALIDATING",
    problem_validation: {},
    demand_validation: {},
    competitive_validation: {},
    feasibility_validation: {},
    validation_thresholds: {},
    is_demo: false,
    created_by: "u1",
    created_at: "2026-12-01T00:00:00Z",
    updated_at: "2026-12-01T00:00:00Z",
  },
  hypotheses: [],
  experiments: [],
  interviews: [],
  participants: [],
  interview_templates: [],
  surveys: [],
  surveys_analytics: [],
  landing_pages: [],
  pricing_experiments: [
    {
      id: "vprc-1",
      name: "SPF Van Westendorp Test",
      method: "van_westendorp",
      proposed_price: 28,
      currency: "USD",
      pricing_model: "one_time",
      target_segment: "Daily SPF Users",
      test_price_points: [],
      status: "ACTIVE",
    },
  ],
  pricing_analyses: [
    {
      pricing_experiment_id: "vprc-1",
      method: "van_westendorp",
      proposed_price: 28,
      currency: "USD",
      total_responses: 4,
      evidence_breakdown: {
        hypothetical_stated_count: 4,
        landing_page_price_clicks: 0,
        deposits_or_preorders: 0,
        verified_purchases: 0,
        verified_revenue_recorded: 0,
      },
      stated_would_buy_rate_pct: 75,
      van_westendorp: {
        sample_size: 4,
        point_of_marginal_cheapness: 12,
        point_of_marginal_expensiveness: 46,
        optimal_price_point: 29,
        indifference_price_point: 28,
        acceptable_price_range: [12, 46],
        proposed_price_within_range: true,
        warning: "Small sample (n=4). Van Westendorp responses are hypothetical survey statements.",
      },
      gabor_granger_curve: [],
      has_actual_purchase_behaviour: false,
      limitations: ["Only hypothetical stated willingness-to-pay exists."],
    },
  ],
  evidence_links: [],
  competitor_landscape: [],
  contradictions: {
    total_warnings: 1,
    critical_contradiction_count: 0,
    contradicting_evidence_count: 0,
    alternative_explanation_count: 0,
    warnings: [
      {
        code: "HYPOTHETICAL_WTP_ONLY",
        severity: "medium",
        title: "WTP evidence is purely hypothetical (no deposits, preorders, or purchases)",
        explanation: "Survey claims overstate checkout conversion.",
        evidence_ids: [],
      },
    ],
    what_could_prove_wrong: ["WTP evidence is purely hypothetical"],
    suggested_follow_up_experiments: ["Run a refundable deposit test"],
  },
  current_assessment: {
    total_score: 38.5,
    confidence_label: "low",
    recommended_status: "VALIDATING",
    dimensions: {
      problem_evidence: {
        score: 55,
        status: "SCORED",
        weight: 0.2,
        evidence_used: ["4 observations"],
        missing_information: [],
        confidence: "medium",
        explanation: "Scored from observations.",
      },
      willingness_to_pay: {
        score: 25,
        status: "SCORED",
        weight: 0.2,
        evidence_used: ["4 hypothetical responses"],
        missing_information: ["No real purchases recorded."],
        confidence: "low",
        explanation: "Hypothetical WTP capped at 45/100.",
      },
    },
    score_delta: null,
    change_explanation: "Initial validation score computed at 38.5/100.",
    evidence_counts: {},
  },
  assessment_history: [],
  promotion_gates: {
    eligible_for_validated: false,
    failed_gates: ["willingness_to_pay", "unique_interviews"],
    checks: [
      { gate: "problem_validation", passed: true, actual: 55, required: 55 },
      { gate: "willingness_to_pay", passed: false, actual: 25, required: 50 },
    ],
  },
  decisions: [],
};

describe("Cuepoint Phase 4 Validation Lab UI", () => {
  it("renders Validation Lab overview KPIs, workspaces, and decision trail", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/validation/overview")) {
        return new Response(
          JSON.stringify({
            counts: {
              total_projects: 1,
              active_experiments: 2,
              completed_experiments: 1,
              promising_opportunities: 1,
              validated_opportunities: 0,
              needs_more_evidence: 0,
              rejected_opportunities: 0,
            },
            projects: [MOCK_WORKSPACE.project],
            recent_decisions: [
              {
                id: "vdec-1",
                project_id: "vprj-1",
                project_title: "Humid-Lock Serum SPF 50",
                previous_status: "UNVALIDATED",
                new_status: "VALIDATING",
                actor_id: "founder-1",
                actor_type: "user",
                reason: "Starting customer interviews.",
                decided_at: "2026-12-01T10:00:00Z",
              },
            ],
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <WorkspaceProvider>
        <ValidationLabPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Product Validation Lab/i })).toBeInTheDocument();
      expect(screen.getByText("Active Validation Workspaces (1)")).toBeInTheDocument();
      expect(screen.getByText(/UNVALIDATED → VALIDATING/i)).toBeInTheDocument();
    });
  });

  it("renders 7-dimension Validation Score, contradiction warnings, and gated promotion checks", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(MOCK_WORKSPACE), { status: 200 })
    );

    render(
      <WorkspaceProvider>
        <OpportunityValidationWorkspacePage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/7-Dimension Explainable Validation Score/i)).toBeInTheDocument();
      expect(screen.getByText(/What Could Prove This Opportunity Wrong\?/i)).toBeInTheDocument();
      expect(screen.getByText(/WTP evidence is purely hypothetical/i)).toBeInTheDocument();
      expect(screen.getByText(/Validation Decision & Promotion Gates/i)).toBeInTheDocument();
    });
  });

  it("renders Van Westendorp analytics and zero-card-storage policy on Pricing & WTP page", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(MOCK_WORKSPACE), { status: 200 })
    );

    render(
      <WorkspaceProvider>
        <ValidationPricingPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Van Westendorp \(n=4\)/i)).toBeInTheDocument();
      expect(screen.getByText(/WTP Honesty & Security Policy/i)).toBeInTheDocument();
    });
  });
});
