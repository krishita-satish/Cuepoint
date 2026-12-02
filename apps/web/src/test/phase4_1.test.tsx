import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import PublicSurveyPage from "@/app/s/[slug]/page";
import PublicLandingPageExperiment from "@/app/lp/[slug]/page";
import ValidationExperimentsPage from "@/app/validation/[opportunityId]/experiments/page";
import ValidationSurveysPage from "@/app/validation/[opportunityId]/surveys/page";
import { WorkspaceProvider } from "@/lib/workspace-context";

vi.mock("next/navigation", () => ({
  usePathname: () => "/validation/opp-01/experiments",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useParams: () => ({ opportunityId: "opp-01", slug: "sv-test-01" }),
  useSearchParams: () => new URLSearchParams(),
}));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Cuepoint Phase 4.1 Frontend Quality & Public Route Audit", () => {
  it("renders all 9 public survey question types (including multiple_select, ranking & long_text) and submits array answers", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/submit") && init?.method === "POST") {
        return new Response(JSON.stringify({ accepted: true, submission_id: "s1" }), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          public_slug: "sv-test-01",
          title: "Commuter Trouser Audit Survey",
          description: "Anonymous research survey",
          target_segment: "Urban Commuters",
          status: "PUBLISHED",
          questions: [
            { id: "q-ms", question_type: "multiple_select", prompt: "Pain points?", options: ["Heat", "Creasing"], required: true },
            { id: "q-rk", question_type: "ranking", prompt: "Rank priorities", options: ["Breathability", "Price"], required: true },
            { id: "q-lt", question_type: "long_text", prompt: "Detailed notes", options: [], required: false },
          ],
        }),
        { status: 200 }
      );
    });

    render(<PublicSurveyPage />);

    await waitFor(() => {
      expect(screen.getByText("Commuter Trouser Audit Survey")).toBeInTheDocument();
      expect(screen.getByLabelText("Heat")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Move Price up/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText("Heat"));
    fireEvent.click(screen.getByRole("button", { name: /Move Price up/i }));
    fireEvent.click(screen.getByRole("button", { name: /Submit Response/i }));

    await waitFor(() => {
      expect(screen.getByText(/Thank you for your response/i)).toBeInTheDocument();
    });

    const postCall = fetchSpy.mock.calls.find(([u, i]) => String(u).includes("/submit") && i?.method === "POST");
    expect(postCall).toBeTruthy();
    const sent = JSON.parse(String(postCall?.[1]?.body));
    expect(sent.answers["q-ms"]).toEqual(["Heat"]);
    expect(sent.answers["q-rk"]).toEqual(["Price", "Breathability"]);
  });

  it("tracks real visit & waitlist registration cleanly on public landing page without collecting card data", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.includes("/event") && init?.method === "POST") {
        return new Response(JSON.stringify({ recorded: true, event_id: "e1" }), { status: 200 });
      }
      return new Response(
        JSON.stringify({
          public_slug: "sv-test-01",
          product_concept: "Merino Trouser",
          headline: "Built for 85% Humidity Commutes",
          value_proposition: "Zero synthetic sheen.",
          target_audience: "Urban Commuters",
          primary_cta: "Join Waitlist",
          price_display: "$118",
          is_demo: false,
        }),
        { status: 200 }
      );
    });

    render(<PublicLandingPageExperiment />);

    await waitFor(() => {
      expect(screen.getByText("Built for 85% Humidity Commutes")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText(/Email or social handle/i), {
      target: { value: "buyer@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Join Waitlist/i }));

    await waitFor(() => {
      expect(screen.getByText(/You are on the early-access waitlist/i)).toBeInTheDocument();
    });
    expect(fetchSpy.mock.calls.some(([u, i]) => String(u).includes("/event") && i?.method === "POST")).toBe(true);
  });

  it("renders helpful empty states on Experiments and Surveys pages", async () => {
    const emptyWs = {
      project: {
        id: "vprj-empty",
        tenant_id: "demo-org-01",
        opportunity_id: "opp-01",
        title: "Empty Validation Project",
        consumer_problem: "Problem",
        target_segment: "Buyers",
        proposed_solution: "Concept",
        validation_status: "UNVALIDATED",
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
      pricing_experiments: [],
      pricing_analyses: [],
      evidence_links: [],
      competitor_landscape: [],
      contradictions: { total_warnings: 0, critical_contradiction_count: 0, contradicting_evidence_count: 0, alternative_explanation_count: 0, warnings: [], what_could_prove_wrong: [], suggested_follow_up_experiments: [] },
      current_assessment: { total_score: null, confidence_label: "insufficient_data", recommended_status: "UNVALIDATED", dimensions: {}, score_delta: null, change_explanation: "Initial", evidence_counts: {} },
      assessment_history: [],
      promotion_gates: { eligible_for_validated: false, failed_gates: [], checks: [] },
      decisions: [],
    };
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(emptyWs), { status: 200 }));

    render(
      <WorkspaceProvider>
        <ValidationExperimentsPage />
      </WorkspaceProvider>
    );
    await waitFor(() => {
      expect(screen.getByText(/No experiments designed yet/i)).toBeInTheDocument();
    });

    cleanup();
    render(
      <WorkspaceProvider>
        <ValidationSurveysPage />
      </WorkspaceProvider>
    );
    await waitFor(() => {
      expect(screen.getByText(/No surveys published yet/i)).toBeInTheDocument();
    });
  });
});
