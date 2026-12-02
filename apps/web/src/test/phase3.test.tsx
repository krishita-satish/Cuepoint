import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import ForecastLedgerPage from "@/app/forecasts/page";
import ResearchAssistantPage from "@/app/assistant/page";
import ReportsPage from "@/app/reports/page";
import CompetitorIntelligencePage from "@/app/competitors/page";
import ProblemsExplorerPage from "@/app/problems/page";
import { WorkspaceProvider } from "@/lib/workspace-context";

vi.mock("next/navigation", () => ({
  usePathname: () => "/forecasts",
  useRouter: () => ({ push: vi.fn() }),
  useParams: () => ({ id: "fct-1" }),
}));

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Phase 3 Frontend Screens & Real API Integration", () => {
  it("renders Forecast Ledger performance, calibration honesty, and recorded forecasts", async () => {
    vi.spyOn(global, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/forecasts/performance")) {
        return new Response(
          JSON.stringify({
            total_forecasts: 1,
            pending_outcome: 0,
            evaluated_count: 1,
            insufficient_outcome_data: 0,
            mean_mae: 2.4,
            mean_rmse: 2.4,
            mean_mase: 0.48,
            directional_accuracy_pct: 100.0,
            interval_coverage_pct: 100.0,
            calibration_status: "INSUFFICIENT_EVALUATIONS_FOR_CALIBRATION",
            calibration_note: "Model is NOT yet calibrated: 1/5 completed evaluations.",
          }),
          { status: 200 }
        );
      }
      return new Response(
        JSON.stringify([
          {
            id: "fct-1",
            target_type: "observation_volume",
            subject_id: "spf-1",
            subject_title: "Humid-Climate SPF Complaint Volume",
            product_category: "Sunscreens & Daily SPF",
            baseline_value: 30,
            horizon_days: 30,
            prediction_date: "2026-12-01T00:00:00Z",
            target_date: "2026-12-31T00:00:00Z",
            predicted_value: 35.2,
            predicted_lower: 31.0,
            predicted_upper: 39.4,
            predicted_direction: "up",
            historical_window: [],
            model_name: "linear_trend",
            model_version: "cuepoint-forecast-v3.0",
            baseline_model_name: "moving_average_3",
            baseline_predicted_value: 28.0,
            confidence_explanation: "90% residual interval derived from 5 periods.",
            assumptions: [],
            evidence_references: [],
            limitations: "Not calibrated yet.",
            evaluation_status: "EVALUATED",
            snapshot_hash: "abcdef1234567890abcdef1234567890",
            evaluations: [
              {
                id: "ev-1",
                actual_value: 34.0,
                mae: 1.2,
                rmse: 1.2,
                mase: 0.3,
                directional_correct: true,
                within_interval: true,
                coverage_limitation_note: null,
                evaluation_status: "EVALUATED",
                evaluated_at: "2026-12-31T00:00:00Z",
              },
            ],
            created_at: "2026-12-01T00:00:00Z",
          },
        ]),
        { status: 200 }
      );
    });

    render(
      <WorkspaceProvider>
        <ForecastLedgerPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Humid-Climate SPF Complaint Volume")).toBeInTheDocument();
      expect(screen.getByText(/NOT yet calibrated/i)).toBeInTheDocument();
      expect(screen.getByText(/Actual: 34/i)).toBeInTheDocument();
    });
  });

  it("renders Ask Cuepoint conversation, verified citations, and provider status", async () => {
    vi.spyOn(global, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/system/health")) {
        return new Response(
          JSON.stringify({
            database: { provider: "sqlite", status: "LOCAL_FALLBACK", pgvector_available: false, is_production_postgres: false, details: "Local" },
            llm: { provider: "deterministic", model: "cuepoint-rule-engine-v3.0", status: "DETERMINISTIC_LOCAL", external_llm_enabled: false, message: "Local" },
            embeddings: { provider: "local_tfidf", model_name: "cuepoint-local-ngram-v1", model_version: "1.0.0", dimensions: 128 },
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/v1/research/ask") && init?.method === "POST") {
        return new Response(
          JSON.stringify({
            conversation: { id: "conv-1", title: "SPF Question", created_at: "2026-12-01", updated_at: "2026-12-01" },
            message: {
              id: "msg-2",
              conversation_id: "conv-1",
              role: "assistant",
              research_mode: "consumer_problem_discovery",
              content: "Sunscreen pilling is evidenced across 3 observations.",
              structured_answer: {
                direct_answer: "Sunscreen pilling is evidenced across 3 observations.",
                what_evidence_shows: "• [obs-1] Pills under moisturizer.",
                why_it_matters: "Affects daily UV compliance.",
                confidence: "medium",
                confidence_explanation: "3 observations.",
                limitations: "Deterministic local synthesis.",
                recommended_next_action: "Validate formulation.",
              },
              confidence_label: "medium",
              limitations: "Deterministic local synthesis.",
              model_provider: "deterministic",
              model_name: "cuepoint-grounded-rag-v3",
              citations: [
                {
                  id: "cit-1",
                  reference_type: "observation",
                  reference_id: "obs-1",
                  source_name: "Reddit",
                  source_type: "csv_upload",
                  source_date: "2026-11-20",
                  excerpt: "Pills under moisturizer in humidity.",
                  original_url: "https://example.com/1",
                  evidence_status: "IMPORTED",
                },
              ],
              created_at: "2026-12-01",
            },
            injection_sanitized: false,
            rejected_citations: [],
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/messages")) {
        return new Response(
          JSON.stringify([
            {
              id: "msg-2",
              conversation_id: "conv-1",
              role: "assistant",
              research_mode: "consumer_problem_discovery",
              content: "Sunscreen pilling is evidenced across 3 observations.",
              structured_answer: {
                direct_answer: "Sunscreen pilling is evidenced across 3 observations.",
                what_evidence_shows: "• [obs-1] Pills under moisturizer.",
                why_it_matters: "Affects daily UV compliance.",
                confidence: "medium",
                confidence_explanation: "3 observations.",
                limitations: "Deterministic local synthesis.",
                recommended_next_action: "Validate formulation.",
              },
              confidence_label: "medium",
              limitations: "Deterministic local synthesis.",
              model_provider: "deterministic",
              model_name: "cuepoint-grounded-rag-v3",
              citations: [
                {
                  id: "cit-1",
                  reference_type: "observation",
                  reference_id: "obs-1",
                  source_name: "Reddit",
                  source_type: "csv_upload",
                  source_date: "2026-11-20",
                  excerpt: "Pills under moisturizer in humidity.",
                  original_url: "https://example.com/1",
                  evidence_status: "IMPORTED",
                },
              ],
              created_at: "2026-12-01",
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <WorkspaceProvider>
        <ResearchAssistantPage />
      </WorkspaceProvider>
    );

    const input = screen.getByLabelText(/Ask Cuepoint research question/i);
    fireEvent.change(input, { target: { value: "Why do users complain about sunscreen?" } });
    fireEvent.click(screen.getByRole("button", { name: /^Ask$/i }));

    await waitFor(() => {
      expect(screen.getByText(/Sunscreen pilling is evidenced across 3 observations/i)).toBeInTheDocument();
      expect(screen.getByText(/Pills under moisturizer in humidity/i)).toBeInTheDocument();
      expect(screen.getByText(/1 resolvable citation/i)).toBeInTheDocument();
    });
  });

  it("generates a report with immutable snapshot and triggers PDF download", async () => {
    const createUrlSpy = vi.fn(() => "blob:cuepoint-pdf");
    const revokeSpy = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { writable: true, value: createUrlSpy });
    Object.defineProperty(URL, "revokeObjectURL", { writable: true, value: revokeSpy });
    const anchorClick = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});

    vi.spyOn(global, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/reports/generate") && init?.method === "POST") {
        return new Response(
          JSON.stringify({
            id: "rpt-1",
            report_type: "weekly_intelligence",
            title: "Weekly Consumer Intelligence Brief",
            executive_summary: "Synthesizes 7 persisted tenant observations.",
            content: { sections: [], evidence_appendix: [] },
            evidence_count: 7,
            limitations_note: "ANALYZED only.",
            is_demo: false,
            status: "completed",
            snapshot_hash: "1234567890abcdef",
            generated_at: "2026-12-01T12:00:00Z",
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/v1/reports/rpt-1/pdf")) {
        return new Response(new Blob(["%PDF-1.4"], { type: "application/pdf" }), { status: 200 });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    render(
      <WorkspaceProvider>
        <ReportsPage />
      </WorkspaceProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /Generate Report/i }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Weekly Consumer Intelligence Brief" })
      ).toBeInTheDocument();
      expect(screen.getByText(/Synthesizes 7 persisted tenant observations/i)).toBeInTheDocument();
    });

    const downloadBtns = screen.getAllByRole("button", { name: /Download PDF/i });
    fireEvent.click(downloadBtns[0]);

    await waitFor(() => {
      expect(createUrlSpy).toHaveBeenCalled();
      expect(anchorClick).toHaveBeenCalled();
      expect(revokeSpy).toHaveBeenCalled();
    });
  });

  it("renders Competitor Gaps and live Problem Classification review actions cleanly", async () => {
    vi.spyOn(global, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/market-gaps")) {
        return new Response(
          JSON.stringify([
            {
              id: "gap-1",
              problem_classification_id: "cls-1",
              problem_title: "Sunscreen Eye-Sting Friction",
              consumer_problem: "Sunscreens sting eyes.",
              product_category: "Sunscreens & Daily SPF",
              gap_label: "POTENTIAL_GAP",
              composite_gap_score: 79.4,
              dimension_scores: { consumer_pain_strength: 85 },
              dimension_weights: { consumer_pain_strength: 0.2 },
              adequately_served_needs: [],
              partially_served_needs: [],
              underserved_needs: ["No-sting humid SPF"],
              underserved_segments: ["Commuters"],
              compared_competitor_ids: ["cmp-1"],
              explanation: "Low feature overlap against tracked offering.",
              limitations: "Based on 1 tracked offering.",
              confidence_label: "low",
              assessed_at: "2026-12-01",
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/v1/classifications")) {
        return new Response(
          JSON.stringify([
            {
              id: "cls-1",
              tenant_id: "demo-org-01",
              cluster_id: null,
              classification_label: "Post-Wash Collar Warping",
              industry_category: "Fashion & Streetwear",
              product_category: "Heavyweight Essentials",
              consumer_problem: "Heavyweight tees warp at the neck rib.",
              consumer_need: "High-recovery collar rib.",
              severity: "high",
              frequency_count: 4,
              recurrence_summary: "Observed 4 times across 2 sources.",
              emotional_intensity: "moderate",
              existing_workaround: "Air-drying flat.",
              unmet_need: "Sanforized pre-shrunk jersey.",
              explicit_purchase_intent: true,
              purchase_intent_evidence: "Would happily pay more",
              customer_segment: "Streetwear Buyers",
              geography: "India",
              commercial_relevance: 82.0,
              explanation: "Grouped 4 observations.",
              supporting_observation_ids: ["obs-1"],
              evidence_excerpts: [],
              confidence_score: 0.72,
              confidence_label: "medium",
              model_provider: "deterministic",
              model_name: "cuepoint-problem-classifier",
              model_version: "3.0.0",
              limitations: "ANALYZED only.",
              review_status: "pending_review",
              record_status: "ANALYZED",
              processed_at: "2026-12-01",
            },
          ]),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });

    const { unmount } = render(
      <WorkspaceProvider>
        <CompetitorIntelligencePage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Sunscreen Eye-Sting Friction")).toBeInTheDocument();
      expect(screen.getByText(/POTENTIAL GAP/i)).toBeInTheDocument();
    });
    unmount();

    render(
      <WorkspaceProvider>
        <ProblemsExplorerPage />
      </WorkspaceProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Post-Wash Collar Warping")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Accept/i })).toBeInTheDocument();
    });
  });
});
